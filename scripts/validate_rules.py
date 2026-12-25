#!/usr/bin/env python3
"""Automated 4-client validator and audit report generator for ming-box.

Checks:
  1. SSOT schema, duplicates, required metadata, forbidden patterns/keywords.
  2. Generator determinism (calls scripts/generate_ai_rules.py --check).
  3. Per-client syntax, policy references, rule-providers, bm7 AI retirement, MITM guard.
  4. Duplicate rules, cross-policy conflicts, and suffix shadowing detection.
  5. Cross-client effective AI rule parity, TikTok 22-domain parity, and baseline non-regression
     (exchange rules + strategy group names vs --baseline-ref, default 0c323cd).
  6. Rule priority ordering (AI before Google/Microsoft/GitHub/China/GEOIP/FINAL;
     domestic AI before category-ai-!cn / China.list / GEOIP,CN).
  7. Mihomo ValidAndSplitDomain static check & Clash nameserver-policy priority order
     (explicit AI DNS entries strictly ahead of rule-set:*).
  8. Four-client routing positive/negative/boundary test engine (including Vertex AI
     regional endpoints, cdn.openaimerge.com minimal scope, keyword boundary disclosure).
  9. Clash DNS effective coverage & 3-state layering (explicit / remote-inherited / unknown),
     with optional --check-remote-mrs against MetaCubeX upstream .list files.
  10. Secret / subscription credential leakage hygiene check.
  11. Encoding & line-ending hygiene (UTF-8 without BOM, pure LF).
  12. Optional Markdown audit report (--report docs/ai-rules-audit-report.md).

Exit code: 0 on PASS, 1 on any error.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BASELINE_REF = "0c323cd"
SSOT_PATH = ROOT / "rules" / "ai-ssot.json"

VALID_TYPES = {"DOMAIN-SUFFIX", "DOMAIN", "DOMAIN-KEYWORD", "IP-CIDR", "IP-CIDR6"}
QX_TYPE_TO_STD = {
    "host-suffix": "DOMAIN-SUFFIX",
    "host": "DOMAIN",
    "host-keyword": "DOMAIN-KEYWORD",
    "ip-cidr": "IP-CIDR",
    "ip6-cidr": "IP-CIDR6",
}
STD_TYPES = {"DOMAIN-SUFFIX", "DOMAIN", "DOMAIN-KEYWORD", "IP-CIDR", "IP-CIDR6"}
QX_BUILTIN_POLICIES = {"DIRECT", "PROXY", "REJECT"}
STD_BUILTIN_POLICIES = {"DIRECT", "PROXY", "REJECT"}

EXPECTED_AI_SLUGS = ["ai-claude", "ai-openai", "ai-gemini", "ai-copilot", "ai-other", "ai-cn"]
GROUP_ORDER = [
    "claude",
    "gemini",
    "antigravity",
    "google_creative",
    "google_colab",
    "openai",
    "copilot",
    "other_ai",
]

METACUBEX_MRS_SOURCES = {
    "google": "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geosite/google.list",
    "openai": "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geosite/openai.list",
    "category-ai-!cn": "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geosite/category-ai-!cn.list",
    "cn-domains": "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geosite/cn.list",
    "geolocation-cn": "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geosite/geolocation-cn.list",
    "tiktok": "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geosite/tiktok.list",
}

VERTEX_REGIONAL_SAMPLES = [
    "us-central1-aiplatform.googleapis.com",
    "asia-northeast1-aiplatform.googleapis.com",
    "europe-west4-aiplatform.googleapis.com",
    "global-aiplatform.googleapis.com",
]


class Reporter:
    def __init__(self) -> None:
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.notes: List[str] = []

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def note(self, msg: str) -> None:
        self.notes.append(msg)


def git_show(rel_path: str, baseline_ref: str) -> str:
    res = subprocess.run(
        ["git", "show", f"{baseline_ref}:{rel_path}"],
        cwd=ROOT,
        capture_output=True,
        check=True,
    )
    return res.stdout.decode("utf-8").replace("\r\n", "\n")


def parse_ini_sections(text: str, comment_chars: Tuple[str, ...]) -> Dict[str, List[Tuple[int, str]]]:
    sections: Dict[str, List[Tuple[int, str]]] = {}
    current = None
    for idx, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(comment_chars):
            continue
        m = re.match(r"^\[([^\]]+)\]$", line)
        if m:
            current = m.group(1).strip()
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections[current].append((idx, line))
    return sections


def parse_qx_rule_line(line: str) -> Tuple[str, str, str, bool] | None:
    parts = [p.strip() for p in line.split(",")]
    if len(parts) < 3:
        return None
    rt = parts[0].lower()
    if rt not in QX_TYPE_TO_STD:
        return None
    no_resolve = any(p.lower() == "no-resolve" for p in parts[3:])
    return QX_TYPE_TO_STD[rt], parts[1].lower(), parts[2], no_resolve


def parse_std_rule_line(line: str, has_policy: bool = True) -> Tuple[str, str, str, bool] | None:
    parts = [p.strip() for p in line.split(",")]
    if len(parts) < 2:
        return None
    rt = parts[0].upper()
    if rt not in STD_TYPES:
        return None
    if has_policy:
        if len(parts) < 3:
            return None
        no_resolve = any(p.lower() == "no-resolve" for p in parts[3:])
        return rt, parts[1].lower(), parts[2], no_resolve
    no_resolve = any(p.lower() == "no-resolve" for p in parts[2:])
    return rt, parts[1].lower(), "", no_resolve


def domain_matches_rule(domain: str, rtype: str, rval: str) -> bool:
    d = domain.lower()
    v = rval.lower()
    if rtype == "DOMAIN":
        return d == v
    if rtype == "DOMAIN-SUFFIX":
        return d == v or d.endswith("." + v)
    if rtype == "DOMAIN-KEYWORD":
        return v in d
    return False


def match_rule_list(domain: str, ordered_rules: List[Tuple[str, str, str]]) -> Optional[Tuple[str, str, str]]:
    for rt, val, pol in ordered_rules:
        if domain_matches_rule(domain, rt, val):
            return (rt, val, pol)
    return None


def mihomo_valid_and_split_domain(domain: str) -> Tuple[bool, str]:
    """Mirror of MetaCubeX/mihomo component/trie/domain.go ValidAndSplitDomain."""
    if domain == "":
        return False, "domain is empty"
    if domain.endswith("."):
        return False, "trailing dot is not allowed"
    if domain[0].isspace():
        return False, "leading whitespace is not allowed"
    if domain[-1].isspace():
        return False, "trailing whitespace is not allowed"
    parts = domain.lower().split(".")
    if len(parts) == 1:
        if parts[0] == "":
            return False, "domain is empty"
    else:
        for i, part in enumerate(parts[1:], start=2):
            if part == "":
                return False, f"label {i} is empty"
    for i, part in enumerate(parts):
        if "+" in part:
            if not (i == 0 and part == "+" and len(parts) > 1):
                return False, "complex wildcard '+' is only valid as full first label in '+.example.com'"
        if "*" in part:
            if part != "*":
                return False, f"partial wildcard '{part}' is rejected by Mihomo ValidAndSplitDomain"
    return True, "ok"


def domain_matches_mihomo_key(domain: str, key: str) -> bool:
    d = domain.lower()
    k = key.lower().strip()
    if k.startswith("+."):
        suf = k[2:]
        return d == suf or d.endswith("." + suf)
    if k.startswith("."):
        suf = k[1:]
        return d.endswith("." + suf)
    if "*" in k:
        dparts = d.split(".")
        kparts = k.split(".")
        if len(dparts) != len(kparts):
            return False
        return all(kp == "*" or kp == dp for dp, kp in zip(dparts, kparts))
    return d == k


def check_ssot(ssot: dict, rep: Reporter) -> Dict[Tuple[str, str], str]:
    required_fields = {"type", "value", "no_resolve", "dns_mode", "status", "product", "source", "purpose", "confidence"}
    forbidden_patterns = [p.lower() for p in ssot.get("forbidden_patterns", [])]
    forbidden_keywords = [k.lower() for k in ssot.get("forbidden_keyword_values", [])]
    seen: Dict[Tuple[str, str], str] = {}
    for cat, items in ssot["categories"].items():
        if cat not in ssot["policies"]:
            rep.err(f"SSOT category '{cat}' missing from policies map")
        for i, item in enumerate(items):
            missing = required_fields - set(item.keys())
            if missing:
                rep.err(f"SSOT {cat}[{i}] missing fields: {sorted(missing)}")
            for f in ("product", "source", "purpose", "confidence", "value"):
                if not str(item.get(f, "")).strip():
                    rep.err(f"SSOT {cat}[{i}] has empty field '{f}'")
            rt = item.get("type", "")
            val = str(item.get("value", "")).lower()
            if rt not in VALID_TYPES:
                rep.err(f"SSOT {cat}[{i}] invalid type '{rt}'")
            if rt == "DOMAIN-KEYWORD" and val in forbidden_keywords:
                rep.err(f"SSOT {cat}[{i}] uses forbidden keyword '{val}'")
            for fp in forbidden_patterns:
                if val == fp:
                    rep.err(f"SSOT {cat}[{i}] matches forbidden pattern '{fp}': {val}")
                elif rt == "DOMAIN-SUFFIX" and val.endswith("." + fp):
                    rep.err(f"SSOT {cat}[{i}] suffix matches forbidden pattern '{fp}': {val}")
                elif rt == "DOMAIN" and val.endswith("." + fp) and val != "anthropic.auth0.com":
                    rep.err(f"SSOT {cat}[{i}] domain matches forbidden pattern '{fp}': {val}")
            if rt == "IP-CIDR" and "20473" in val:
                rep.err(f"SSOT {cat}[{i}] contains forbidden ASN 20473")
            key = (rt, val)
            if key in seen:
                rep.err(f"SSOT duplicate rule {rt},{val} in '{seen[key]}' and '{cat}'")
            else:
                seen[key] = cat
            if item.get("dns_mode") not in {"overseas", "domestic", "none"}:
                rep.err(f"SSOT {cat}[{i}] invalid dns_mode '{item.get('dns_mode')}'")
            if rt in {"DOMAIN-SUFFIX", "DOMAIN"} and item.get("dns_mode") == "none":
                rep.err(f"SSOT {cat}[{i}] domain rule should declare overseas/domestic dns_mode: {val}")
    rep.note(f"SSOT valid: {len(ssot['categories'])} categories, {len(seen)} unique rules.")
    return seen


def check_generator_determinism(rep: Reporter) -> None:
    res = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "generate_ai_rules.py"), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if res.returncode != 0:
        rep.err(f"Generator determinism check failed:\n{res.stdout}{res.stderr}")
    else:
        rep.note(res.stdout.strip())


def check_shadowing(rules: List[Tuple[str, str, str]], label: str, rep: Reporter) -> None:
    suffixes: Dict[str, str] = {}
    for rt, val, cat in rules:
        if rt == "DOMAIN-SUFFIX":
            suffixes[val] = cat
    for rt, val, cat in rules:
        if rt not in {"DOMAIN", "DOMAIN-SUFFIX"}:
            continue
        parts = val.split(".")
        for i in range(1, len(parts) - 1):
            parent = ".".join(parts[i:])
            if parent in suffixes and parent != val:
                rep.err(f"[{label}] shadowing detected: {rt},{val} ({cat}) is shadowed by DOMAIN-SUFFIX,{parent} ({suffixes[parent]})")


def check_qx_files(ssot: dict, baseline_ref: str, rep: Reporter) -> Tuple[Set[Tuple[str, str, str]], Set[str], List[Tuple[str, str, str]]]:
    qx_path = ROOT / "quantumultx-ai.conf"
    text = qx_path.read_text(encoding="utf-8")
    sections = parse_ini_sections(text, (";", "#"))

    policies = set(QX_BUILTIN_POLICIES)
    policy_names_only: List[str] = []
    for _, line in sections.get("policy", []):
        if "=" in line:
            rhs = line.split("=", 1)[1]
            pname = rhs.split(",", 1)[0].strip()
            policies.add(pname)
            policy_names_only.append(pname)

    remote_urls = [l.split(",", 1)[0].strip() for _, l in sections.get("filter_remote", [])]
    for slug in EXPECTED_AI_SLUGS:
        expected_url = f"{ssot['repo_raw_base']}/rules/qx/{slug}.list"
        if expected_url not in remote_urls:
            rep.err(f"QX [filter_remote] missing self-hosted AI list: {expected_url}")
    for u in remote_urls:
        if "blackmatrix7" in u and any(x in u for x in ("/OpenAI/", "/Claude/", "/BardAI/")):
            rep.err(f"QX [filter_remote] still has active blackmatrix7 AI list: {u}")

    def first_idx(pred) -> int:
        for i, u in enumerate(remote_urls):
            if pred(u):
                return i
        return -1

    idx_ai_max = max(first_idx(lambda u, s=s: u.endswith(f"/rules/qx/{s}.list")) for s in EXPECTED_AI_SLUGS)
    idx_cn_ai = first_idx(lambda u: u.endswith("/rules/qx/ai-cn.list"))
    for guard_name in ("/Google/", "/Microsoft/", "/GitHub/", "/China/", "/ChinaIPs/"):
        g_idx = first_idx(lambda u, g=guard_name: g in u)
        if g_idx != -1 and idx_ai_max > g_idx:
            rep.err(f"QX [filter_remote] AI rule placed after {guard_name}")
        if g_idx != -1 and guard_name in ("/China/", "/ChinaIPs/") and idx_cn_ai > g_idx:
            rep.err(f"QX [filter_remote] ai-cn.list placed after {guard_name}")

    for slug in EXPECTED_AI_SLUGS:
        p = ROOT / "rules" / "qx" / f"{slug}.list"
        seen_local = set()
        for ln, raw in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            parsed = parse_qx_rule_line(s)
            if not parsed:
                rep.err(f"{p.relative_to(ROOT)}:{ln} invalid QX syntax: {s}")
                continue
            rt, val, pol, _ = parsed
            if pol not in policies:
                rep.err(f"{p.relative_to(ROOT)}:{ln} undefined policy '{pol}'")
            if (rt, val) in seen_local:
                rep.err(f"{p.relative_to(ROOT)}:{ln} duplicate rule {rt},{val}")
            seen_local.add((rt, val))

    local_rules = sections.get("filter_local", [])
    seen_local_all: Dict[Tuple[str, str], str] = {}
    ai_set: Set[Tuple[str, str, str]] = set()
    tiktok_set: Set[str] = set()
    ordered_local: List[Tuple[str, str, str]] = []
    ai_policies = {ssot["policies"][c]["qx"] for c in GROUP_ORDER}
    cn_ai_values = {it["value"].lower() for it in ssot["categories"]["domestic_ai"]}
    geoip_idx = -1
    final_idx = -1
    ai_last_idx = -1

    for pos, (ln, line) in enumerate(local_rules):
        low = line.lower()
        if low.startswith("geoip,"):
            geoip_idx = pos
            continue
        if low.startswith("final,"):
            final_idx = pos
            continue
        if low.startswith("domain-"):
            rep.err(f"quantumultx-ai.conf:{ln} uses non-QX DOMAIN-* syntax: {line}")
            continue
        if low.startswith("ip-cidr6,"):
            rep.err(f"quantumultx-ai.conf:{ln} uses non-QX IP-CIDR6 syntax: {line}")
            continue
        parsed = parse_qx_rule_line(line)
        if not parsed:
            rep.err(f"quantumultx-ai.conf:{ln} unparsed filter_local rule: {line}")
            continue
        rt, val, pol, _ = parsed
        if pol not in policies:
            rep.err(f"quantumultx-ai.conf:{ln} undefined policy '{pol}'")
        if (rt, val) in seen_local_all:
            rep.err(f"quantumultx-ai.conf:{ln} duplicate rule {rt},{val}")
        seen_local_all[(rt, val)] = pol
        ordered_local.append((rt, val, pol))
        if pol in ai_policies or (pol == "DIRECT" and val in cn_ai_values):
            ai_set.add((rt, val, pol))
            ai_last_idx = pos
        if pol == "🎵 TikTok":
            tiktok_set.add(val)

    if geoip_idx != -1 and ai_last_idx > geoip_idx:
        rep.err("quantumultx-ai.conf [filter_local] AI rule placed after geoip,cn")
    if final_idx != -1 and ai_last_idx > final_idx:
        rep.err("quantumultx-ai.conf [filter_local] AI rule placed after FINAL")

    base_qx = parse_ini_sections(git_show("quantumultx-ai.conf", baseline_ref), (";", "#"))
    if [l for _, l in sections.get("mitm", [])] != [l for _, l in base_qx.get("mitm", [])]:
        rep.err("quantumultx-ai.conf [mitm] section changed from baseline!")
    base_pols = [l.split("=", 1)[1].split(",", 1)[0].strip() for _, l in base_qx.get("policy", []) if "=" in l]
    if policy_names_only != base_pols:
        rep.err(f"quantumultx-ai.conf policy groups changed: {base_pols} -> {policy_names_only}")

    return ai_set, tiktok_set, ordered_local


def check_loon_files(ssot: dict, baseline_ref: str, rep: Reporter) -> Tuple[Set[Tuple[str, str, str]], Set[str], List[Tuple[str, str, str]]]:
    loon_path = ROOT / "loon-ai.conf"
    text = loon_path.read_text(encoding="utf-8")
    sections = parse_ini_sections(text, ("#", ";"))

    policies = set(STD_BUILTIN_POLICIES)
    policy_names_only: List[str] = []
    for _, line in sections.get("Proxy Group", []):
        if "=" in line:
            pname = line.split("=", 1)[0].strip()
            policies.add(pname)
            policy_names_only.append(pname)

    remote_urls = [l.split(",", 1)[0].strip() for _, l in sections.get("Remote Rule", [])]
    for slug in EXPECTED_AI_SLUGS:
        expected_url = f"{ssot['repo_raw_base']}/rules/list/{slug}.list"
        if expected_url not in remote_urls:
            rep.err(f"Loon [Remote Rule] missing self-hosted AI list: {expected_url}")
    for u in remote_urls:
        if "blackmatrix7" in u and any(x in u for x in ("/OpenAI/", "/Claude/", "/BardAI/")):
            rep.err(f"Loon [Remote Rule] still has active blackmatrix7 AI list: {u}")

    for slug in EXPECTED_AI_SLUGS:
        p = ROOT / "rules" / "list" / f"{slug}.list"
        seen_l = set()
        for ln, raw in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            parsed = parse_std_rule_line(s, has_policy=False)
            if not parsed:
                rep.err(f"{p.relative_to(ROOT)}:{ln} invalid standard list syntax: {s}")
                continue
            rt, val, _, _ = parsed
            if (rt, val) in seen_l:
                rep.err(f"{p.relative_to(ROOT)}:{ln} duplicate rule {rt},{val}")
            seen_l.add((rt, val))

    def first_idx(pred) -> int:
        for i, u in enumerate(remote_urls):
            if pred(u):
                return i
        return -1

    idx_ai_max = max(first_idx(lambda u, s=s: u.endswith(f"/rules/list/{s}.list")) for s in EXPECTED_AI_SLUGS)
    for guard_name in ("/Google/", "/Microsoft/", "/GitHub/", "/China/", "/ChinaIPs/"):
        g_idx = first_idx(lambda u, g=guard_name: g in u)
        if g_idx != -1 and idx_ai_max > g_idx:
            rep.err(f"Loon [Remote Rule] AI rule placed after {guard_name}")

    local_rules = sections.get("Rule", [])
    seen_all: Dict[Tuple[str, str], str] = {}
    ai_set: Set[Tuple[str, str, str]] = set()
    tiktok_set: Set[str] = set()
    ordered_local: List[Tuple[str, str, str]] = []
    ai_policies = {ssot["policies"][c]["loon"] for c in GROUP_ORDER}
    cn_ai_values = {it["value"].lower() for it in ssot["categories"]["domestic_ai"]}
    geoip_idx = -1
    final_idx = -1
    ai_last_idx = -1

    for pos, (ln, line) in enumerate(local_rules):
        up = line.upper()
        if up.startswith("GEOIP,"):
            geoip_idx = pos
            continue
        if up.startswith("FINAL,"):
            final_idx = pos
            continue
        if up.startswith("IP6-CIDR,"):
            rep.err(f"loon-ai.conf:{ln} uses QX-only IP6-CIDR syntax: {line}")
            continue
        parsed = parse_std_rule_line(line, has_policy=True)
        if not parsed:
            rep.err(f"loon-ai.conf:{ln} unparsed rule: {line}")
            continue
        rt, val, pol, _ = parsed
        if pol not in policies:
            rep.err(f"loon-ai.conf:{ln} undefined policy '{pol}'")
        if (rt, val) in seen_all:
            rep.err(f"loon-ai.conf:{ln} duplicate rule {rt},{val}")
        seen_all[(rt, val)] = pol
        ordered_local.append((rt, val, pol))
        if pol in ai_policies or (pol == "DIRECT" and val in cn_ai_values):
            ai_set.add((rt, val, pol))
            ai_last_idx = pos
        if pol == "🎵 TikTok":
            tiktok_set.add(val)

    if geoip_idx != -1 and ai_last_idx > geoip_idx:
        rep.err("loon-ai.conf [Rule] AI rule placed after GEOIP,CN")
    if final_idx != -1 and ai_last_idx > final_idx:
        rep.err("loon-ai.conf [Rule] AI rule placed after FINAL")

    mitm_lines = [l for _, l in sections.get("MITM", [])]
    if "hostname =" not in mitm_lines and not any(re.match(r"^hostname\s*=\s*$", l) for l in mitm_lines):
        rep.err(f"loon-ai.conf [MITM] hostname is not empty: {mitm_lines}")
    base_loon = parse_ini_sections(git_show("loon-ai.conf", baseline_ref), ("#", ";"))
    if [l for _, l in sections.get("MITM", [])] != [l for _, l in base_loon.get("MITM", [])]:
        rep.err("loon-ai.conf [MITM] section changed from baseline!")

    base_pols = [l.split("=", 1)[0].strip() for _, l in base_loon.get("Proxy Group", []) if "=" in l]
    if policy_names_only != base_pols:
        rep.err(f"loon-ai.conf policy groups changed: {base_pols} -> {policy_names_only}")

    return ai_set, tiktok_set, ordered_local


def check_sr_files(ssot: dict, baseline_ref: str, rep: Reporter) -> Tuple[Set[Tuple[str, str, str]], Set[str], List[Tuple[str, str, str]]]:
    sr_path = ROOT / "shadowrocket-ai.conf"
    text = sr_path.read_text(encoding="utf-8")
    sections = parse_ini_sections(text, ("#", ";"))

    policies = set(STD_BUILTIN_POLICIES)
    policy_names_only: List[str] = []
    for _, line in sections.get("Proxy Group", []):
        if "=" in line:
            pname = line.split("=", 1)[0].strip()
            policies.add(pname)
            policy_names_only.append(pname)

    rules = sections.get("Rule", [])
    seen_all: Dict[Tuple[str, str], str] = {}
    ai_set: Set[Tuple[str, str, str]] = set()
    tiktok_set: Set[str] = set()
    ordered_local: List[Tuple[str, str, str]] = []
    ai_policies = {ssot["policies"][c]["sr"] for c in GROUP_ORDER}
    cn_ai_values = {it["value"].lower() for it in ssot["categories"]["domestic_ai"]}
    first_guard = len(rules)
    ai_last_idx = -1
    cn_ai_last_idx = -1

    for pos, (ln, line) in enumerate(rules):
        up = line.upper()
        if up.startswith("RULE-SET,"):
            if any(x in line for x in ("/Google/", "/Microsoft/", "/GitHub/", "/China/", "/Lan/")):
                first_guard = min(first_guard, pos)
            continue
        if up.startswith("GEOIP,") or up.startswith("FINAL,"):
            first_guard = min(first_guard, pos)
            continue
        if up.startswith("IP6-CIDR,"):
            rep.err(f"shadowrocket-ai.conf:{ln} uses QX-only IP6-CIDR syntax: {line}")
            continue
        parsed = parse_std_rule_line(line, has_policy=True)
        if not parsed:
            rep.err(f"shadowrocket-ai.conf:{ln} unparsed rule: {line}")
            continue
        rt, val, pol, _ = parsed
        if pol not in policies:
            rep.err(f"shadowrocket-ai.conf:{ln} undefined policy '{pol}'")
        if (rt, val) in seen_all:
            rep.err(f"shadowrocket-ai.conf:{ln} duplicate rule {rt},{val}")
        seen_all[(rt, val)] = pol
        ordered_local.append((rt, val, pol))
        if pol in ai_policies:
            ai_set.add((rt, val, pol))
            ai_last_idx = pos
        elif pol == "DIRECT" and val in cn_ai_values:
            ai_set.add((rt, val, pol))
            cn_ai_last_idx = pos
        if pol == "TikTok":
            tiktok_set.add(val)

    if ai_last_idx > first_guard:
        rep.err("shadowrocket-ai.conf overseas AI rule placed after Google/Microsoft/GitHub/China/GEOIP/FINAL")
    if cn_ai_last_idx > first_guard:
        rep.err("shadowrocket-ai.conf domestic AI rule placed after China/GEOIP/FINAL")

    base_sr = parse_ini_sections(git_show("shadowrocket-ai.conf", baseline_ref), ("#", ";"))
    if [l for _, l in sections.get("MITM", [])] != [l for _, l in base_sr.get("MITM", [])]:
        rep.err("shadowrocket-ai.conf [MITM] section changed from baseline!")
    base_pols = [l.split("=", 1)[0].strip() for _, l in base_sr.get("Proxy Group", []) if "=" in l]
    if policy_names_only != base_pols:
        rep.err(f"shadowrocket-ai.conf policy groups changed: {base_pols} -> {policy_names_only}")

    return ai_set, tiktok_set, ordered_local


def _load_yaml_dup_check(text: str, path_label: str, rep: Reporter) -> dict:
    class UniqueKeyLoader(yaml.SafeLoader):
        pass

    def construct_mapping(loader, node, deep=False):
        mapping = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=deep)
            if key in mapping:
                rep.err(f"{path_label} duplicate YAML key: {key}")
            mapping[key] = loader.construct_object(value_node, deep=deep)
        return mapping

    UniqueKeyLoader.add_constructor(
        yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
        construct_mapping,
    )
    return yaml.load(text, Loader=UniqueKeyLoader)


def check_clash_files(ssot: dict, baseline_ref: str, rep: Reporter) -> Tuple[Set[Tuple[str, str, str]], Set[str], List[Tuple[str, str, str]], dict]:
    clash_path = ROOT / "clash-ai.yaml"
    data = _load_yaml_dup_check(clash_path.read_text(encoding="utf-8"), "clash-ai.yaml", rep)
    base_data = yaml.safe_load(git_show("clash-ai.yaml", baseline_ref))

    for fname in ("ai-overseas.yaml", "ai-cn.yaml"):
        p = ROOT / "rules" / "clash" / fname
        d = _load_yaml_dup_check(p.read_text(encoding="utf-8"), str(p.relative_to(ROOT)), rep)
        if not isinstance(d, dict) or not isinstance(d.get("payload"), list):
            rep.err(f"{p.relative_to(ROOT)} missing payload list")

    cur_groups = [g["name"] for g in data.get("proxy-groups", [])]
    base_groups = [g["name"] for g in base_data.get("proxy-groups", [])]
    if cur_groups != base_groups:
        rep.err(f"clash-ai.yaml proxy-groups changed: {base_groups} -> {cur_groups}")

    policies = set(STD_BUILTIN_POLICIES) | set(cur_groups)
    rule_providers = set(data.get("rule-providers", {}).keys())

    rules = data.get("rules", [])
    seen_all: Dict[Tuple[str, str], str] = {}
    ai_set: Set[Tuple[str, str, str]] = set()
    tiktok_set: Set[str] = set()
    ordered_local: List[Tuple[str, str, str]] = []
    ai_policies = {ssot["policies"][c]["clash"] for c in GROUP_ORDER}
    cn_ai_values = {it["value"].lower() for it in ssot["categories"]["domestic_ai"]}
    pos_ai_cat_rs = -1
    pos_google_rs = -1
    pos_cn_rs = -1
    pos_match = -1
    ai_last_pos = -1
    cn_ai_last_pos = -1

    for pos, line in enumerate(rules):
        if line.upper().startswith("IP6-CIDR,"):
            rep.err(f"clash-ai.yaml rule[{pos}] uses illegal IP6-CIDR: {line}")
            continue
        if line.upper().startswith("MATCH,"):
            pos_match = pos
            pol = line.split(",", 1)[1].strip()
            if pol not in policies:
                rep.err(f"clash-ai.yaml MATCH undefined policy: {pol}")
            continue
        parts = [p.strip() for p in line.split(",")]
        rt = parts[0].upper()
        if rt == "RULE-SET":
            prov = parts[1]
            pol = parts[2]
            if prov not in rule_providers:
                rep.err(f"clash-ai.yaml undefined rule-provider: {prov}")
            if pol not in policies:
                rep.err(f"clash-ai.yaml RULE-SET undefined policy: {pol}")
            if prov == "category-ai-!cn":
                pos_ai_cat_rs = pos
            if prov == "google":
                pos_google_rs = pos
            if prov in ("geolocation-cn", "cn-domains"):
                pos_cn_rs = pos if pos_cn_rs == -1 else min(pos_cn_rs, pos)
            continue
        if rt == "PROCESS-NAME":
            if parts[2] not in policies:
                rep.err(f"clash-ai.yaml PROCESS-NAME undefined policy: {parts[2]}")
            continue
        parsed = parse_std_rule_line(line, has_policy=True)
        if not parsed:
            rep.err(f"clash-ai.yaml rule[{pos}] unparsed: {line}")
            continue
        rt, val, pol, _ = parsed
        if pol not in policies:
            rep.err(f"clash-ai.yaml rule[{pos}] undefined policy: {pol}")
        if (rt, val) in seen_all:
            rep.err(f"clash-ai.yaml rule[{pos}] duplicate rule {rt},{val}")
        seen_all[(rt, val)] = pol
        ordered_local.append((rt, val, pol))
        if pol in ai_policies:
            ai_set.add((rt, val, pol))
            ai_last_pos = pos
        elif pol == "🔒 国内服务" and val in cn_ai_values:
            ai_set.add((rt, val, pol))
            cn_ai_last_pos = pos
        if pol == "🎵 TikTok":
            tiktok_set.add(val)

    for name, idx in (("category-ai-!cn", pos_ai_cat_rs), ("google", pos_google_rs), ("cn", pos_cn_rs), ("MATCH", pos_match)):
        if idx != -1 and ai_last_pos > idx:
            rep.err(f"clash-ai.yaml local AI rule placed after {name}")
        if idx != -1 and cn_ai_last_pos > idx:
            rep.err(f"clash-ai.yaml domestic AI rule placed after {name}")

    # Verify Mihomo ValidAndSplitDomain & policy ordering in nameserver-policy
    nsp = data.get("dns", {}).get("nameserver-policy", {})
    nsp_keys = list(nsp.keys())
    first_ruleset_idx = next((i for i, k in enumerate(nsp_keys) if k.startswith("rule-set:")), len(nsp_keys))
    cn_dns_values = {it["value"].lower() for it in ssot["categories"]["domestic_ai"]}
    for idx, key_str in enumerate(nsp_keys):
        if key_str.startswith("rule-set:") or key_str.startswith("geosite:"):
            continue
        for token in key_str.split(","):
            ok, reason = mihomo_valid_and_split_domain(token)
            if not ok:
                rep.err(f"clash-ai.yaml nameserver-policy[{idx}] invalid Mihomo domain key '{token}': {reason}")
            bare = token.strip().lower().lstrip("+.")
            if bare in cn_dns_values and idx > first_ruleset_idx:
                rep.err(f"clash-ai.yaml nameserver-policy domestic AI '{bare}' must appear before rule-set:* entries")
            for cat in GROUP_ORDER:
                for it in ssot["categories"][cat]:
                    if it["type"] in ("DOMAIN", "DOMAIN-SUFFIX") and it["value"].lower() == bare and idx > first_ruleset_idx:
                        rep.err(f"clash-ai.yaml nameserver-policy overseas AI '{bare}' must appear before rule-set:* entries")

    # Sanity self-test: reject partial wildcard *-aiplatform.googleapis.com
    ok_bad, _ = mihomo_valid_and_split_domain("*-aiplatform.googleapis.com")
    if ok_bad:
        rep.err("Internal error: mihomo_valid_and_split_domain failed to reject '*-aiplatform.googleapis.com'")

    return ai_set, tiktok_set, ordered_local, data


def _fetch_text_with_retry(url: str, timeout: int = 20, max_attempts: int = 4) -> str:
    retryable_http = {429, 500, 502, 503, 504}
    last_exc: Optional[Exception] = None
    for attempt in range(1, max_attempts + 1):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                return resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code not in retryable_http or attempt == max_attempts:
                raise
        except (urllib.error.URLError, TimeoutError) as exc:
            last_exc = exc
            if attempt == max_attempts:
                raise
        time.sleep(1.5 * attempt)
    assert last_exc is not None
    raise last_exc


def fetch_metacubex_sets(rep: Reporter) -> Dict[str, Tuple[Set[str], Set[str]]]:
    loaded: Dict[str, Tuple[Set[str], Set[str]]] = {}
    for name, url in METACUBEX_MRS_SOURCES.items():
        try:
            txt = _fetch_text_with_retry(url, timeout=20, max_attempts=4)
        except Exception as exc:
            rep.err(f"Failed to fetch MetaCubeX source '{name}' ({url}): {exc}")
            continue
        exact: Set[str] = set()
        suf: Set[str] = set()
        for raw in txt.splitlines():
            s = raw.strip().lower()
            if not s or s.startswith("#"):
                continue
            if s.startswith("+."):
                suf.add(s[2:])
            elif s.startswith("."):
                suf.add(s[1:])
            else:
                exact.add(s)
        loaded[name] = (exact, suf)
    if loaded:
        rep.note(f"Fetched {len(loaded)} MetaCubeX upstream geosite .list files for combined DNS/rule audit.")
    return loaded


def domain_in_geosite(domain: str, exact: Set[str], suf: Set[str]) -> bool:
    d = domain.lower()
    if d in exact or d in suf:
        return True
    parts = d.split(".")
    for i in range(1, len(parts) - 1):
        if ".".join(parts[i:]) in suf:
            return True
    return False


def evaluate_clash_dns(domain: str, nsp: dict, remote_sets: Optional[Dict[str, Tuple[Set[str], Set[str]]]]) -> Tuple[str, str, str]:
    """Return (state, matched_rule, upstream_kind).

    state: 'explicit' | 'remote_inherited' | 'remote_unverified' | 'unknown'
    upstream_kind: 'overseas' | 'domestic' | 'none'
    """
    for key_str, servers in nsp.items():
        is_overseas = any("1.1.1.1" in s or "8.8.8.8" in s for s in servers)
        is_domestic = any("120.53.53.53" in s or "223.5.5.5" in s for s in servers)
        kind = "overseas" if is_overseas else ("domestic" if is_domestic else "other")
        if key_str.startswith("rule-set:"):
            rs_names = [x.strip() for x in key_str[9:].split(",")]
            if remote_sets is None:
                continue
            for rs in rs_names:
                if rs in remote_sets and domain_in_geosite(domain, *remote_sets[rs]):
                    return ("remote_inherited", f"rule-set:{rs}", kind)
            continue
        for token in key_str.split(","):
            if domain_matches_mihomo_key(domain, token):
                return ("explicit", token.strip(), kind)
    if remote_sets is None:
        return ("remote_unverified", "未启用 --check-remote-mrs（离线模式未核实远程 rule-set）", "none")
    return ("unknown", "none", "none")


def check_clash_dns_coverage(
    ssot: dict,
    clash_data: dict,
    remote_sets: Optional[Dict[str, Tuple[Set[str], Set[str]]]],
    rep: Reporter,
) -> dict:
    nsp = clash_data.get("dns", {}).get("nameserver-policy", {})
    summary = {
        "overseas_explicit": 0,
        "domestic_explicit": 0,
        "vertex_results": [],
        "openaimerge_neg_results": [],
        "remote_only_gap_in_inline": [],
        "inline_only_overseas": [],
        "dual_covered_overseas": [],
        "domestic_mrs_overlap": [],
    }

    for cat, items in ssot["categories"].items():
        for it in items:
            if it["type"] not in {"DOMAIN-SUFFIX", "DOMAIN"}:
                continue
            val = it["value"].lower()
            state, matched, kind = evaluate_clash_dns(val, nsp, remote_sets)
            if it["dns_mode"] == "overseas":
                if state != "explicit" or kind != "overseas":
                    rep.err(f"clash-ai.yaml nameserver-policy missing explicit overseas DoH for {val} (got {state}, {kind}, {matched})")
                else:
                    summary["overseas_explicit"] += 1
            elif it["dns_mode"] == "domestic":
                if state != "explicit" or kind != "domestic":
                    rep.err(f"clash-ai.yaml nameserver-policy missing explicit domestic DoH for {val} (got {state}, {kind}, {matched})")
                else:
                    summary["domestic_explicit"] += 1

            if remote_sets is not None:
                if cat == "domestic_ai":
                    hits = [k for k in ("cn-domains", "geolocation-cn", "category-ai-!cn", "google") if k in remote_sets and domain_in_geosite(val, *remote_sets[k])]
                    summary["domestic_mrs_overlap"].append((val, hits))
                else:
                    hits = [k for k in ("category-ai-!cn", "openai", "google") if k in remote_sets and domain_in_geosite(val, *remote_sets[k])]
                    if hits:
                        summary["dual_covered_overseas"].append((cat, val, hits))
                    else:
                        summary["inline_only_overseas"].append((cat, val))

    # Vertex AI regional endpoints effective DNS check
    for dom in VERTEX_REGIONAL_SAMPLES:
        state, matched, kind = evaluate_clash_dns(dom, nsp, remote_sets)
        if remote_sets is not None:
            if state != "remote_inherited" or kind != "overseas":
                rep.err(f"Vertex regional endpoint {dom} expected remote_inherited overseas DNS, got ({state}, {matched}, {kind})")
        summary["vertex_results"].append((dom, state, matched, kind))

    # Negative check for narrowed openaimerge.com
    for dom in ("openaimerge.com", "other.openaimerge.com"):
        state, matched, kind = evaluate_clash_dns(dom, nsp, remote_sets)
        if state == "explicit":
            rep.err(f"Narrowed domain {dom} must NOT have explicit DNS policy (got {matched})")
        summary["openaimerge_neg_results"].append((dom, state, matched, kind))

    # TikTok extra domains must exist explicitly in nameserver-policy AND resolve to overseas DoH
    explicit_keys = set()
    for key_str in nsp:
        if not key_str.startswith(("rule-set:", "geosite:")):
            for tok in key_str.split(","):
                explicit_keys.add(tok.strip().lower().removeprefix("+."))
    for x in ssot.get("tiktok_extra_domains", []):
        tv = x["value"].lower()
        if tv not in explicit_keys:
            rep.err(f"clash-ai.yaml nameserver-policy missing explicit entry for TikTok extra {x['value']}")
        if remote_sets is not None:
            state, matched, kind = evaluate_clash_dns(tv, nsp, remote_sets)
            if state not in {"explicit", "remote_inherited"} or kind != "overseas":
                rep.err(f"clash-ai.yaml nameserver-policy TikTok extra {x['value']} did not resolve to overseas DoH (got {state}, {matched}, {kind})")

    rep.note(
        f"Clash DNS check passed: overseas_explicit={summary['overseas_explicit']}, "
        f"domestic_explicit={summary['domestic_explicit']}, "
        f"mode={'online(--check-remote-mrs)' if remote_sets is not None else 'offline'}."
    )
    return summary


def check_routing_test_cases(
    ssot: dict,
    client_rules: Dict[str, List[Tuple[str, str, str]]],
    rep: Reporter,
) -> List[Tuple[str, str, str, str]]:
    """Run positive, negative, and documented keyword-boundary tests across 6 surfaces (4 inline + QX/Loon remote)."""
    surfaces = ("qx", "sr", "loon", "clash", "qx_remote", "loon_remote")
    surface_cli = {"qx": "qx", "sr": "sr", "loon": "loon", "clash": "clash", "qx_remote": "qx", "loon_remote": "loon"}
    ai_policies_by_cli = {
        cli: {ssot["policies"][c][cli] for c in GROUP_ORDER}
        for cli in ("qx", "loon", "sr", "clash")
    }
    cn_policy_by_cli = {
        cli: ssot["policies"]["domestic_ai"][cli]
        for cli in ("qx", "loon", "sr", "clash")
    }

    # (domain, expected_cat_or_kind, description)
    # expected_cat_or_kind: logical category key in ssot['policies'], OR 'tiktok', OR 'none_ai', OR 'boundary_keyword_hit'
    cases: List[Tuple[str, str, str]] = [
        # Vertex AI regional & global
        ("us-central1-aiplatform.googleapis.com", "gemini", "Vertex AI 美中区域端点（经 -aiplatform.googleapis.com 关键词命中）"),
        ("asia-northeast1-aiplatform.googleapis.com", "gemini", "Vertex AI 东京区域端点（关键词命中）"),
        ("europe-west4-aiplatform.googleapis.com", "gemini", "Vertex AI 欧洲区域端点（关键词命中）"),
        ("global-aiplatform.googleapis.com", "gemini", "Vertex AI global 前缀端点（关键词命中）"),
        ("aiplatform.googleapis.com", "gemini", "Vertex AI 全局端点（DOMAIN-SUFFIX 命中）"),
        # OpenAI minimal scope for openaimerge.com
        ("cdn.openaimerge.com", "openai", "OpenAI 官方 CDN 子域（精确 DOMAIN）"),
        ("openaimerge.com", "none_ai", "收窄反例：openaimerge.com 根域不应命中 AI"),
        ("other.openaimerge.com", "none_ai", "收窄反例：未核实子域不应命中 AI"),
        # Core AI toolchain positives
        ("api.openai.com", "openai", "OpenAI API / Codex CLI"),
        ("chatgpt.livekit.cloud", "openai", "ChatGPT LiveKit 语音"),
        ("w1.claudemcpcontent.com", "claude", "Claude Code MCP Apps 动态沙箱"),
        ("claude.app", "claude", "Claude 应用域名"),
        ("antigravity.google", "antigravity", "Google Antigravity 官网/OAuth"),
        ("daily-cloudcode-pa.googleapis.com", "antigravity", "Antigravity / Cloud Code 官方生产端点"),
        ("flow.google.com", "google_creative", "Google Flow（Veo / Nano Banana）"),
        ("aisandbox-pa.googleapis.com", "google_creative", "Flow / Veo 媒体生成后端"),
        ("colaboratory.googleapis.com", "google_colab", "Colab 托管 MCP / CLI API"),
        ("s1.colab.googleusercontent.com", "google_colab", "Colab 沙箱子域"),
        ("copilot.cloud.microsoft", "copilot", "Microsoft 365 Copilot"),
        ("default.exp-tas.com", "copilot", "VS Code / Copilot 实验服务"),
        ("openrouter.ai", "other_ai", "OpenRouter API 网关"),
        ("api.elevenlabs.io", "other_ai", "ElevenLabs API"),
        ("api.dev.runwayml.com", "other_ai", "Runway API"),
        ("x.replicate.delivery", "other_ai", "Replicate 输出 CDN"),
        ("ai.com", "other_ai", "ai.com 已从 OpenAI 迁至 OtherAI"),
        # Domestic AI direct positives vs international negatives
        ("deepseek.com", "domestic_ai", "DeepSeek 直连"),
        ("api.deepseek.com", "domestic_ai", "DeepSeek API 直连"),
        ("kimi.com", "domestic_ai", "Kimi 国内版直连"),
        ("moonshot.cn", "domestic_ai", "Moonshot 国内平台直连"),
        ("minimaxi.com", "domestic_ai", "MiniMax 国内版直连"),
        ("tongyi.com", "domestic_ai", "通义国内版直连"),
        ("qianwen.com", "domestic_ai", "千问国内版直连"),
        ("doubao.com", "domestic_ai", "豆包国内版直连"),
        ("bigmodel.cn", "domestic_ai", "智谱开放平台直连"),
        ("kimi.ai", "not_domestic_ai", "反例：Kimi 国际版不命中本地国产直连"),
        ("moonshot.ai", "not_domestic_ai", "反例：Moonshot 国际版不命中本地国产直连"),
        ("minimax.io", "not_domestic_ai", "反例：MiniMax 国际版不命中本地国产直连"),
        ("qwen.ai", "not_domestic_ai", "反例：Qwen 国际版不命中本地国产直连"),
        # Anti-overmatch negatives
        ("www.googleapis.com", "none_ai", "反例：普通 Google API 不应命中 AI"),
        ("accounts.google.com", "none_ai", "反例：Google 账号域不应命中 AI"),
        ("storage.googleapis.com", "none_ai", "反例：通用 GCS 不应命中 AI"),
        ("lh3.googleusercontent.com", "none_ai", "反例：Google 头像域不应命中 AI"),
        ("not-colab.googleusercontent.com", "none_ai", "反例：非 Colab 沙箱子域不应命中 AI"),
        ("daily-cloudcode-pa.sandbox.googleapis.com", "none_ai", "反例：sandbox 测试域已排除"),
        ("autopush-cloudcode-pa.sandbox.googleapis.com", "none_ai", "反例：autopush 测试域已排除"),
        ("my-aiplatform.example.com", "none_ai", "反例：无关域名不应命中 AI"),
        ("aiplatform.example.com", "none_ai", "反例：无关域名不应命中 AI"),
        ("sentry.io", "none_ai", "反例：通用监控 SDK 已剔除"),
        ("stripe.com", "none_ai", "反例：通用支付网关已剔除"),
        ("auth0.com", "none_ai", "反例：通用认证 SaaS 已剔除"),
        ("intercom.io", "none_ai", "反例：通用客服 SDK 已剔除"),
        ("sora.com", "none_ai", "反例：已停运域名已移除"),
        # Known keyword substring boundary (transparently asserted & documented)
        ("x-aiplatform.googleapis.com.evil.com", "boundary_keyword_hit", "已知子串边界：确认 -aiplatform.googleapis.com 为关键词匹配"),
        # TikTok extra positives
        ("shop.tiktokshop.com", "tiktok", "TikTok Shop 主域"),
        ("tiktokglobalshop.com", "tiktok", "TikTok Global Shop"),
        ("a.byteicdn.com", "tiktok", "TikTok Akamai CDN"),
        ("tik-tok.com", "tiktok", "TikTok 备用域"),
    ]

    report_rows: List[Tuple[str, str, str, str]] = []
    for dom, exp, desc in cases:
        matched_summary = []
        for surf in surfaces:
            cli = surface_cli[surf]
            hit = match_rule_list(dom, client_rules[surf])
            hit_pol = hit[2] if hit else None
            hit_rule = f"{hit[0]},{hit[1]}" if hit else "NONE"
            all_ai_pols = ai_policies_by_cli[cli] | {cn_policy_by_cli[cli]}
            ok = False
            if exp == "none_ai":
                ok = hit_pol is None or hit_pol not in all_ai_pols
            elif exp == "not_domestic_ai":
                ok = hit_pol != cn_policy_by_cli[cli]
            elif exp == "tiktok":
                ok = hit_pol is not None and "TikTok" in hit_pol
            elif exp == "boundary_keyword_hit":
                ok = hit is not None and hit[0] == "DOMAIN-KEYWORD" and hit[1] == "-aiplatform.googleapis.com"
            else:
                expected_pol = ssot["policies"][exp][cli]
                ok = hit_pol == expected_pol
            if not ok:
                rep.err(f"Routing test FAILED [{surf}] {dom} ({desc}): expected={exp}, got=({hit_rule} -> {hit_pol})")
            matched_summary.append(hit_rule)
        # Keep representative rule (identical across all 6 surfaces)
        report_rows.append((dom, exp, matched_summary[0], desc))

    rep.note(f"Routing test engine passed: {len(cases)} cases × {len(surfaces)} surfaces = {len(cases) * len(surfaces)} assertions.")
    return report_rows


def load_remote_ordered_rules(ssot: dict, rep: Reporter) -> Tuple[List[Tuple[str, str, str]], List[Tuple[str, str, str]]]:
    """Load generated standalone QX and Loon remote rule files in their active config order."""
    expected_base = "https://raw.githubusercontent.com/wsuming97/ming.box/main"
    if ssot.get("repo_raw_base") != expected_base:
        rep.err(f"SSOT repo_raw_base drifted from original repo: {ssot.get('repo_raw_base')}")

    # Check active self-hosted remote URLs stay on original wsuming97/ming.box/main
    for conf_name in ("quantumultx-ai.conf", "loon-ai.conf", "shadowrocket-ai.conf"):
        text = (ROOT / conf_name).read_text(encoding="utf-8")
        for ln, raw in enumerate(text.splitlines(), 1):
            s = raw.strip()
            if not s or s.startswith(("#", ";")):
                continue
            if "raw.githubusercontent.com/wsuming97/" in s and f"{expected_base}/" not in s:
                rep.err(f"{conf_name}:{ln} self-hosted URL drifted from {expected_base}/: {s}")

    qx_remote: List[Tuple[str, str, str]] = []
    for slug in EXPECTED_AI_SLUGS:
        p = ROOT / "rules" / "qx" / f"{slug}.list"
        for raw in p.read_text(encoding="utf-8").splitlines():
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            parsed = parse_qx_rule_line(s)
            if parsed:
                qx_remote.append((parsed[0], parsed[1], parsed[2]))
    for raw in (ROOT / "tiktok-qx.list").read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        parsed = parse_qx_rule_line(s)
        if parsed:
            qx_remote.append((parsed[0], parsed[1], parsed[2]))

    loon_slug_policies = {
        "ai-claude": "🧠 Claude",
        "ai-openai": "🤖 OpenAI",
        "ai-gemini": "💎 Gemini",
        "ai-copilot": "🛠 Copilot",
        "ai-other": "🔮 OtherAI",
        "ai-cn": "DIRECT",
    }
    loon_remote: List[Tuple[str, str, str]] = []
    for slug in EXPECTED_AI_SLUGS:
        p = ROOT / "rules" / "list" / f"{slug}.list"
        pol = loon_slug_policies[slug]
        for raw in p.read_text(encoding="utf-8").splitlines():
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            parsed = parse_std_rule_line(s, has_policy=False)
            if parsed:
                loon_remote.append((parsed[0], parsed[1], pol))
    for raw in (ROOT / "tiktok.list").read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        parsed = parse_std_rule_line(s, has_policy=False)
        if parsed:
            loon_remote.append((parsed[0], parsed[1], "🎵 TikTok"))

    return qx_remote, loon_remote


def check_exchange_unchanged(baseline_ref: str, rep: Reporter) -> None:
    for fname in ("exchange.list", "exchange-qx.list"):
        cur = (ROOT / fname).read_text(encoding="utf-8").replace("\r\n", "\n")
        base = git_show(fname, baseline_ref)
        if cur != base:
            rep.err(f"Exchange list unexpectedly modified: {fname}")

    def extract_exchange_lines(text: str, pol: str = "交易所") -> List[str]:
        out = []
        for raw in text.splitlines():
            s = raw.strip()
            if not s or s.startswith(("#", ";")):
                continue
            if f",{pol}" in s or f", {pol}" in s:
                out.append(s)
        return out

    for fname in ("quantumultx-ai.conf", "loon-ai.conf", "shadowrocket-ai.conf", "clash-ai.yaml"):
        cur_lines = extract_exchange_lines((ROOT / fname).read_text(encoding="utf-8"))
        base_lines = extract_exchange_lines(git_show(fname, baseline_ref))
        if cur_lines != base_lines:
            rep.err(f"{fname} inline exchange rules changed vs baseline {baseline_ref}!")


def check_secret_hygiene(rep: Reporter) -> None:
    scan_targets = [
        ROOT / "quantumultx-ai.conf",
        ROOT / "loon-ai.conf",
        ROOT / "shadowrocket-ai.conf",
        ROOT / "clash-ai.yaml",
        ROOT / "tiktok.list",
        ROOT / "tiktok-qx.list",
        ROOT / "exchange.list",
        ROOT / "exchange-qx.list",
        SSOT_PATH,
        ROOT / "scripts" / "generate_ai_rules.py",
        ROOT / "scripts" / "validate_rules.py",
    ]
    for slug in EXPECTED_AI_SLUGS:
        scan_targets.append(ROOT / "rules" / "qx" / f"{slug}.list")
        scan_targets.append(ROOT / "rules" / "list" / f"{slug}.list")
    scan_targets.extend([ROOT / "rules" / "clash" / "ai-overseas.yaml", ROOT / "rules" / "clash" / "ai-cn.yaml"])

    secret_patterns = [
        ("proxy-uri", re.compile(r"(?i)(vmess|vless|trojan|hysteria2?|tuic)://[A-Za-z0-9@._:-]{8,}")),
        ("ss-uri", re.compile(r"(?i)\bss://[A-Za-z0-9+/=_-]{12,}")),
        ("openai-key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
        ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}")),
        ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}")),
        ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ]
    for p in scan_targets:
        text = p.read_text(encoding="utf-8")
        for label, pat in secret_patterns:
            if pat.search(text):
                rep.err(f"Secret/credential leakage detected ({label}) in {p.relative_to(ROOT)}")

    clash_text = (ROOT / "clash-ai.yaml").read_text(encoding="utf-8")
    if "在此粘贴你的订阅链接1" not in clash_text:
        rep.err("clash-ai.yaml subscription placeholder unexpectedly altered!")

    # Guard public docs & CI workflow against local Windows paths or continue-on-error
    doc_ci_targets = [ROOT / "README.md", ROOT / ".github" / "workflows" / "ci.yml"]
    report_candidate = ROOT / "docs" / "ai-rules-audit-report.md"
    if report_candidate.is_file():
        doc_ci_targets.append(report_candidate)
    win_user_pat = re.compile(r"[Cc]:[/\\][Uu]sers[/\\]")
    for p in doc_ci_targets:
        t = p.read_text(encoding="utf-8")
        if win_user_pat.search(t):
            rep.err(f"Local Windows user path found in {p.relative_to(ROOT)}")
        if p.name == "ci.yml" and "continue-on-error" in t:
            rep.err("Forbidden continue-on-error detected in .github/workflows/ci.yml")

    rep.note(f"Secret/subscription hygiene passed ({len(scan_targets) + len(doc_ci_targets)} files scanned).")


def check_encoding_and_eol(rep: Reporter) -> None:
    paths = [
        SSOT_PATH,
        ROOT / "scripts" / "generate_ai_rules.py",
        ROOT / "scripts" / "validate_rules.py",
        ROOT / "quantumultx-ai.conf",
        ROOT / "loon-ai.conf",
        ROOT / "shadowrocket-ai.conf",
        ROOT / "clash-ai.yaml",
        ROOT / "tiktok.list",
        ROOT / "tiktok-qx.list",
        ROOT / "rules" / "clash" / "ai-overseas.yaml",
        ROOT / "rules" / "clash" / "ai-cn.yaml",
    ]
    ci_path = ROOT / ".github" / "workflows" / "ci.yml"
    if ci_path.exists():
        paths.append(ci_path)
    readme_path = ROOT / "README.md"
    if readme_path.exists():
        paths.append(readme_path)
    for slug in EXPECTED_AI_SLUGS:
        paths.append(ROOT / "rules" / "qx" / f"{slug}.list")
        paths.append(ROOT / "rules" / "list" / f"{slug}.list")
    for p in paths:
        b = p.read_bytes()
        if b.startswith(b"\xef\xbb\xbf"):
            rep.err(f"{p.relative_to(ROOT)} has UTF-8 BOM")
        if b"\r" in b:
            rep.err(f"{p.relative_to(ROOT)} contains CR (non-LF line endings)")


def check_parity_and_conflicts(
    ssot: dict,
    qx_ai: Set[Tuple[str, str, str]],
    loon_ai: Set[Tuple[str, str, str]],
    sr_ai: Set[Tuple[str, str, str]],
    clash_ai: Set[Tuple[str, str, str]],
    tiktok_sets: Dict[str, Set[str]],
    rep: Reporter,
) -> None:
    expected_by_client: Dict[str, Set[Tuple[str, str, str]]] = {k: set() for k in ("qx", "loon", "sr", "clash")}
    for cat, items in ssot["categories"].items():
        for it in items:
            for cli in ("qx", "loon", "sr", "clash"):
                expected_by_client[cli].add((it["type"], it["value"].lower(), ssot["policies"][cat][cli]))

    for cli, actual, expected in (
        ("QX", qx_ai, expected_by_client["qx"]),
        ("Loon", loon_ai, expected_by_client["loon"]),
        ("Shadowrocket", sr_ai, expected_by_client["sr"]),
        ("Clash", clash_ai, expected_by_client["clash"]),
    ):
        missing = expected - actual
        extra = actual - expected
        if missing:
            rep.err(f"{cli} missing expected AI rules: {sorted(missing)[:5]}")
        if extra:
            rep.err(f"{cli} has unexpected AI rules: {sorted(extra)[:5]}")

    def dom_set(s: Set[Tuple[str, str, str]]) -> Set[Tuple[str, str]]:
        return {(rt, val) for rt, val, _ in s}

    base_ds = dom_set(qx_ai)
    for cli, s in (("Loon", loon_ai), ("Shadowrocket", sr_ai), ("Clash", clash_ai)):
        if dom_set(s) != base_ds:
            rep.err(f"Cross-client AI rule set mismatch between QX and {cli}")

    tk_list = {
        line.split(",", 1)[1].strip().lower()
        for line in (ROOT / "tiktok.list").read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("DOMAIN-SUFFIX,")
    }
    tk_qx_list = {
        line.split(",")[1].strip().lower()
        for line in (ROOT / "tiktok-qx.list").read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("host-suffix,")
    }
    if tk_list != tk_qx_list:
        rep.err("tiktok.list and tiktok-qx.list mismatch")
    for cli, s in tiktok_sets.items():
        if s != tk_list:
            rep.err(f"{cli} inline TikTok rules mismatch tiktok.list (diff={s ^ tk_list})")
    if len(tk_list) != 22:
        rep.err(f"Expected 22 TikTok supplement domains, got {len(tk_list)}")

    ex_vals = {
        line.split(",")[1].strip().lower()
        for line in (ROOT / "exchange.list").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#") and "," in line
    }
    ai_vals = {val for _, val in base_ds}
    for inter in sorted(ai_vals & tk_list):
        rep.err(f"Conflict between AI and TikTok domains: {inter}")
    for inter in sorted(ai_vals & ex_vals):
        rep.err(f"Conflict between AI and Exchange domains: {inter}")
    for inter in sorted(tk_list & ex_vals):
        rep.err(f"Conflict between TikTok and Exchange domains: {inter}")


def count_baseline_ai_rules(baseline_ref: str) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    qx_base = parse_ini_sections(git_show("quantumultx-ai.conf", baseline_ref), (";", "#"))
    counts["qx"] = sum(
        1 for _, l in qx_base.get("filter_local", [])
        if any(p in l for p in ("🧠 Claude", "💎 Gemini", "🤖 OpenAI", "🛠 Copilot", "🔮 OtherAI"))
    )
    loon_base = parse_ini_sections(git_show("loon-ai.conf", baseline_ref), ("#", ";"))
    counts["loon"] = sum(
        1 for _, l in loon_base.get("Rule", [])
        if any(p in l for p in ("🧠 Claude", "💎 Gemini", "🤖 OpenAI", "🛠 Copilot", "🔮 OtherAI"))
    )
    sr_base = parse_ini_sections(git_show("shadowrocket-ai.conf", baseline_ref), ("#", ";"))
    counts["sr"] = sum(
        1 for _, l in sr_base.get("Rule", [])
        if any(l.endswith(f",{p}") or f",{p}," in l for p in ("Claude", "Gemini", "OpenAI", "Copilot", "OtherAI"))
    )
    clash_base = yaml.safe_load(git_show("clash-ai.yaml", baseline_ref))
    counts["clash"] = sum(
        1 for l in clash_base.get("rules", [])
        if ",🤖 AI 服务" in l and not l.startswith("RULE-SET,")
    )
    return counts


def generate_report(
    ssot: dict,
    baseline_ref: str,
    report_path: Path,
    dns_summary: dict,
    test_rows: List[Tuple[str, str, str, str]],
    remote_checked: bool,
    rep: Reporter,
) -> None:
    base_counts = count_baseline_ai_rules(baseline_ref)
    total_ssot = sum(len(v) for v in ssot["categories"].values())
    overseas_total = sum(len(ssot["categories"][c]) for c in GROUP_ORDER)
    domestic_total = len(ssot["categories"]["domestic_ai"])

    lines = [
        "# ming-box 统一 AI 规则源（SSOT）实施与验收审计报告",
        "",
        f"- **基线提交**：`{baseline_ref}`（本地保护分支 `backup/pre-ai-ssot` 与 `main` 均保留在 `{baseline_ref}`）",
        "- **单一规则源**：[rules/ai-ssot.json](../rules/ai-ssot.json)",
        "- **确定性生成器**：[scripts/generate_ai_rules.py](../scripts/generate_ai_rules.py)",
        "- **自动化校验脚本**：[scripts/validate_rules.py](../scripts/validate_rules.py)",
        f"- **远程 `.mrs` 核查模式**：{'已在线拉取 MetaCubeX `.list` 源实证' if remote_checked else '离线模式（未拉取远程 `.list`）'}",
        f"- **静态验收结果**：{'✅ 全部通过（0 错误）' if not rep.errors else f'❌ 存在 {len(rep.errors)} 个错误'}",
        "",
        "## 一、四端改动统计",
        "",
        "| 客户端配置 | 基线本地 AI 规则 | 新本地 AI 规则 | 海外 AI | 国产 AI 直连 | 远程 AI 列表变更 | TikTok 补充 | MITM / 交易所 / 策略组 |",
        "| :--- | ---: | ---: | ---: | ---: | :--- | ---: | :--- |",
        f"| `quantumultx-ai.conf` | {base_counts['qx']} | {total_ssot} | {overseas_total} | {domestic_total} | 停用 bm7 旧 3 条；启用自托管 6 条 | 18 → 22 | 零变更 |",
        f"| `loon-ai.conf` | {base_counts['loon']} | {total_ssot} | {overseas_total} | {domestic_total} | 停用 bm7 旧 3 条；启用自托管 6 条 | 18 → 22 | 零变更（hostname 为空） |",
        f"| `shadowrocket-ai.conf` | {base_counts['sr']} | {total_ssot} | {overseas_total} | {domestic_total} | 原无 bm7 远程 AI；保持纯本地轻量 | 18 → 22 | 零变更 |",
        f"| `clash-ai.yaml` | {base_counts['clash']} | {total_ssot} | {overseas_total} | {domestic_total} | 保留 MetaCubeX `.mrs`；显式 AI DNS 已前置最高优先级 | 18 → 22 | 零变更 |",
        "",
        "### 逻辑分组分布（共 9 组，复用现有前端策略组）",
        "",
        "| 逻辑分组 | 条数 | QX 策略组 | SR 策略组 | Loon 策略组 | Clash 策略组 |",
        "| :--- | ---: | :--- | :--- | :--- | :--- |",
    ]
    for cat in GROUP_ORDER + ["domestic_ai"]:
        m = ssot["policies"][cat]
        lines.append(f"| `{cat}`（{m['label']}） | {len(ssot['categories'][cat])} | `{m['qx']}` | `{m['sr']}` | `{m['loon']}` | `{m['clash']}` |")

    lines.extend([
        "",
        "## 二、新增 / 迁移域名完整清单",
        "",
        "| 分组 | 类型 | 规则值 | 状态 | 产品/工具 | 来源 | 用途 | 四端覆盖 | 可信度 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for cat in GROUP_ORDER + ["domestic_ai"]:
        for it in ssot["categories"][cat]:
            if it["status"] == "existing":
                continue
            lines.append(
                f"| `{cat}` | `{it['type']}` | `{it['value']}` | `{it['status']}` | {it['product']} | {it['source']} | {it['purpose']} | QX/SR/Loon/Clash | {it['confidence']} |"
            )

    lines.extend([
        "",
        "### TikTok 共享清单新增（18 → 22 条）",
        "",
        "| 类型 | 域名 | 来源 | 用途 | 四端覆盖 |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ])
    for x in ssot.get("tiktok_extra_domains", []):
        lines.append(f"| `DOMAIN-SUFFIX` | `{x['value']}` | {x['source']} | {x['purpose']} | tiktok.list / tiktok-qx.list / 四端 + Clash DNS |")

    lines.extend([
        "",
        "## 三、边界规则来源与保留依据",
        "",
        "| 规则 | 所属分组 | 决策 | 来源 | 保留/收窄依据与已知边界 |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ])
    for note in ssot.get("borderline_retention_notes", []):
        lines.append(f"| `{note['rule']}` | `{note['category']}` | {note['decision']} | {note['source']} | {note['rationale']} |")

    lines.extend([
        "",
        "## 四、四端规则匹配正反例与边界测试结果",
        "",
        f"共执行 **{len(test_rows)} 组用例 × 6 执行面（4 端内联 + QX/Loon 远程清单） = {len(test_rows) * 6} 次断言**（模拟各端真实规则顺序与语法映射）。",
        "",
        "| 测试域名 | 预期 | 命中规则 | 说明 |",
        "| :--- | :--- | :--- | :--- |",
    ])
    for dom, exp, rule_hit, desc in test_rows:
        lines.append(f"| `{dom}` | `{exp}` | `{rule_hit}` | {desc} |")

    lines.extend([
        "",
        "## 五、Clash 内联规则 / 远程 `.mrs` / DNS 策略最终组合效果",
        "",
        "> 经核查 Mihomo 源码（`config/config.go`、`dns/resolver.go`、`component/trie/domain.go`）：",
        "> 1. `dns.nameserver-policy` 为有序 Map，严格自上而下**首个命中即终止**；本轮已将显式国产 AI 与显式海外 AI DNS 区块前置到所有 `rule-set:*` **之前**。",
        "> 2. Mihomo `ValidAndSplitDomain` 严格拒绝段内部分通配符（例如 `*-aiplatform.googleapis.com`），因此区域端点 DNS 不写入显式关键词，而是由 `rule-set:google` 远程继承覆盖。",
        "",
        "### DNS 覆盖三态分层",
        "",
        f"- **显式覆盖（Explicit）**：海外 AI **{dns_summary['overseas_explicit']}** 条（走 `1.1.1.1`/`8.8.8.8` DoH）、国产 AI **{dns_summary['domestic_explicit']}** 条（走 `120.53.53.53`/`223.5.5.5` DoH），均排在 `rule-set:*` 之前。",
        "- **远程继承覆盖（Remote-Inherited）**：Vertex AI 区域端点样本结果如下：",
        "",
        "| 域名 | DNS 覆盖状态 | 命中条目 | 上游方向 |",
        "| :--- | :--- | :--- | :--- |",
    ])
    for dom, state, matched, kind in dns_summary["vertex_results"]:
        lines.append(f"| `{dom}` | `{state}` | `{matched}` | `{kind}` |")

    lines.append("")
    lines.append("### `openaimerge.com` 收窄后 DNS 状态")
    lines.append("")
    lines.append("| 域名 | DNS 覆盖状态 | 命中条目 | 上游方向 |")
    lines.append("| :--- | :--- | :--- | :--- |")
    for dom, state, matched, kind in dns_summary["openaimerge_neg_results"]:
        lines.append(f"| `{dom}` | `{state}` | `{matched}` | `{kind}` |")

    if remote_checked:
        lines.extend([
            "",
            f"### 内联规则 vs MetaCubeX `.mrs` 远程规则集重叠（在线实证）",
            "",
            f"- **双层覆盖（内联 + 远程 `.mrs`）**：**{len(dns_summary['dual_covered_overseas'])}** 条海外 AI 域名。",
            f"- **仅靠内联显式覆盖（远程 `.mrs` 未收录，不可移除内联）**：**{len(dns_summary['inline_only_overseas'])}** 条：",
            "",
            "| 分组 | 域名 |",
            "| :--- | :--- |",
        ])
        for cat, val in dns_summary["inline_only_overseas"]:
            lines.append(f"| `{cat}` | `{val}` |")
        lines.extend([
            "",
            "- **国产 AI 域名与远程 `.mrs` 关系（均确认未被 `category-ai-!cn` 误收）**：",
            "",
            "| 域名 | 命中的远程 `.mrs` |",
            "| :--- | :--- |",
        ])
        for val, hits in dns_summary["domestic_mrs_overlap"]:
            lines.append(f"| `{val}` | `{', '.join(hits) if hits else 'NONE'}` |")
    else:
        lines.extend([
            "",
            "> 本次报告生成未开启 `--check-remote-mrs`，远程 `.mrs` 继承关系标注为 `remote_unverified`；CI 中会自动启用 `--check-remote-mrs` 核实。",
        ])

    lines.extend([
        "",
        "## 六、Quantumult X 与 Loon 本地内联 / 远程规则共存专项核查",
        "",
        "| 核查维度 | Quantumult X（`[filter_remote]` + `[filter_local]`） | Loon（`[Rule]` + `[Remote Rule]`） |",
        "| :--- | :--- | :--- |",
        "| **实际优先级** | 官方文档及社区资料多描述 `[filter_local] > [filter_remote] > FINAL`；**但仓库既有真机维护经验曾标注按 `[filter_remote] > [filter_local]` 排查（待真机抓包确认）** | 官方文档明确：`[Rule]`（本地）> `[Remote Rule]`（远程）> `FINAL`；域名规则先于 `GEOIP` |",
        "| **更新覆盖** | 远程 `update-interval=86400` 自动刷新；修改 SSOT 后若只刷新远程、不重导主配置，**本地内联块会保持旧版** | 仅刷新远程订阅时，**无法覆盖已有本地 `[Rule]` 同名条目**；必须同步更新主配置 |",
        "| **删除后残留** | 若从 SSOT 删除域名且仅更新远程，本地内联块中旧规则仍会残留，直至重导主配置 | 若从 SSOT 删除域名且仅更新远程，**本地 `[Rule]` 旧规则会继续命中生效（高优先级残留）** |",
        "| **远程失效/404** | 若客户端实际按 `[filter_remote] > [filter_local]` 或首载无缓存，远程 AI 404 时 **`Google.list`/`Microsoft.list`/`GitHub.list`/`China.list` 会提前拦截对应子域，不能假设本地内联必然完整兜底** | 有本地 `[Rule]` 同源规则时可继续匹配本地；但需注意**若两者版本不一致，仍以本地为准** |",
        "| **首次加载行为** | 首次导入配置时若远程 URL 尚未合入 `main`（返回 404），对应远程列表为空，依赖本地内联块；待合入 `main` 并手动「更新远程资源」后方能完成双端同步 | 首次导入配置时即使远程 404，本地 `[Rule]` 会立即生效；待合入 `main` 后更新远程资源即可保持一致 |",
        "",
        "**运维结论**：保留当前“同源本地 + 远程”结构期间，每次修改 `rules/ai-ssot.json` 并重新生成后，**不要仅依赖远程刷新**，应在合入 `main` 后同步重新导入主配置（或在 App 内同时更新主配置与远程资源），避免新旧规则残留冲突。",
        "",
        "## 七、本地原有规则移除 / 清理清单",
        "",
        "| 原规则 | 原分组 | 处置理由 |",
        "| :--- | :--- | :--- |",
    ])
    for rm in ssot.get("local_removed_items", []):
        lines.append(f"| `{rm['rule']}` | `{rm['old_group']}` | {rm['reason']} |")

    lines.extend([
        "",
        "## 八、`blackmatrix7` 旧 AI 远程列表完整展开与差异（共 48 条）",
        "",
        "> QX 与 Loon 原引用的 `blackmatrix7/ios_rule_script` AI 列表均停更于 `2025-06-06`。完成自有 SSOT 全覆盖后已注释停用，避免通用 SDK/支付/整段 Vultr ASN 误分流。",
        "",
    ])
    for list_name, entries in ssot.get("retired_bm7_diff", {}).items():
        lines.extend([
            f"### `{list_name}`（{len(entries)} 条）",
            "",
            "| 规则 | 处置 | 理由 |",
            "| :--- | :--- | :--- |",
        ])
        for e in entries:
            lines.append(f"| `{e['rule']}` | {e['action']} | {e['reason']} |")
        lines.append("")

    lines.extend([
        "## 九、三层验收状态（明确区分）",
        "",
        "| 验收层级 | 状态 | 说明 |",
        "| :--- | :--- | :--- |",
        f"| 1. 静态语法、正反例与 DNS 一致性校验 | {'✅ 已通过' if not rep.errors else '❌ 失败'} | 由 `generate_ai_rules.py --check` 与 `validate_rules.py` 实跑验证 |",
        "| 2. Mihomo 官方内核加载与分支远程 HTTP 校验 | ⏳ 待推送测试分支触发 CI（或本机安装 Mihomo 复跑） | 已写入 `.github/workflows/ci.yml`（使用脱敏占位节点，无真实订阅） |",
        "| 3. 客户端真机加载与真实业务访问验证 | ⏳ 待真机验证 | 尚未在 QX / Shadowrocket / Loon / Clash Mi / Clash Verge 实机导入或登录真实账号 |",
        "",
        "### 待真机逐项验收清单",
        "",
        "1. ChatGPT Web / Desktop / Codex CLI / OpenAI API 登录、对话、图片上传、实时语音（LiveKit）。",
        "2. Claude Web / Claude Code / Anthropic API / MCP Apps 动态 iframe 渲染（`*.claudemcpcontent.com`）。",
        "3. Gemini Web / Google AI Studio / Gemini API / Vertex AI 区域端点。",
        "4. Google Antigravity IDE / AGY CLI / Agent 通信（含 `daily-cloudcode-pa.googleapis.com`）。",
        "5. Google Flow / Veo / Nano Banana / Labs 创作与媒体生成。",
        "6. Google Colab 网页端、Colab MCP、Colab CLI 运行时创建与输出预览。",
        "7. GitHub Copilot 代码补全、Chat 及附件上传。",
        "8. OpenRouter / Perplexity / ElevenLabs（含 WSS）/ Runway / Replicate（含媒体输出）。",
        "9. DeepSeek / Kimi / 通义千问 / MiniMax / 豆包 / 智谱 国内直连速度与 DNS 解析。",
        "10. TikTok 浏览、直播与 TikTok Shop 链接加载；交易所与微信直连无回归。",
        "11. 实机验证 QX 中 `[filter_remote]` 与 `[filter_local]` 的实际命中顺序（可在本地临时放一条测试规则验证）。",
        "12. 推送 `main` 后在 QX 与 Loon 中同步重新导入主配置并更新远程订阅，确认 6 个 `rules/*/ai-*.list` 拉取正常。",
        "",
    ])
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_bytes(("\n".join(lines)).encode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate ming-box AI & TikTok rules across 4 clients")
    parser.add_argument("--report", type=Path, help="Write Markdown audit report to path")
    parser.add_argument("--baseline-ref", default=DEFAULT_BASELINE_REF, help="Git ref for non-regression diff")
    parser.add_argument("--check-remote-mrs", action="store_true", help="Fetch MetaCubeX geosite .list files to verify remote-inherited DNS & overlap")
    args = parser.parse_args()

    rep = Reporter()
    ssot = json.loads(SSOT_PATH.read_text(encoding="utf-8"))

    ssot_seen = check_ssot(ssot, rep)
    check_shadowing([(rt, val, cat) for (rt, val), cat in ssot_seen.items()], "SSOT", rep)
    check_generator_determinism(rep)
    check_encoding_and_eol(rep)
    check_secret_hygiene(rep)
    check_exchange_unchanged(args.baseline_ref, rep)

    qx_ai, qx_tk, qx_ordered = check_qx_files(ssot, args.baseline_ref, rep)
    loon_ai, loon_tk, loon_ordered = check_loon_files(ssot, args.baseline_ref, rep)
    sr_ai, sr_tk, sr_ordered = check_sr_files(ssot, args.baseline_ref, rep)
    clash_ai, clash_tk, clash_ordered, clash_data = check_clash_files(ssot, args.baseline_ref, rep)

    check_parity_and_conflicts(
        ssot,
        qx_ai,
        loon_ai,
        sr_ai,
        clash_ai,
        {"QX": qx_tk, "Loon": loon_tk, "Shadowrocket": sr_tk, "Clash": clash_tk},
        rep,
    )

    qx_remote, loon_remote = load_remote_ordered_rules(ssot, rep)
    test_rows = check_routing_test_cases(
        ssot,
        {
            "qx": qx_ordered,
            "loon": loon_ordered,
            "sr": sr_ordered,
            "clash": clash_ordered,
            "qx_remote": qx_remote,
            "loon_remote": loon_remote,
        },
        rep,
    )

    remote_sets = fetch_metacubex_sets(rep) if args.check_remote_mrs else None
    dns_summary = check_clash_dns_coverage(ssot, clash_data, remote_sets, rep)

    if args.report:
        generate_report(ssot, args.baseline_ref, args.report, dns_summary, test_rows, remote_sets is not None, rep)
        rep.note(f"Report written to {args.report}")

    for n in rep.notes:
        print(f"[INFO] {n}")
    for w in rep.warnings:
        print(f"[WARN] {w}")
    for e in rep.errors:
        print(f"[ERROR] {e}")

    if rep.errors:
        print(f"\nValidation FAILED with {len(rep.errors)} error(s).")
        return 1
    print("\nValidation PASSED (0 errors).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
