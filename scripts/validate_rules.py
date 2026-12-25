#!/usr/bin/env python3
"""Automated 4-client validator and audit report generator for ming-box.

Checks:
  1. SSOT schema, duplicates, required metadata, forbidden patterns/keywords.
  2. Generator determinism (calls scripts/generate_ai_rules.py --check).
  3. Per-client syntax, policy references, rule-providers, bm7 AI retirement, MITM guard.
  4. Duplicate rules, cross-policy conflicts, and suffix shadowing detection.
  5. Cross-client effective AI rule parity & TikTok 22-domain parity & baseline non-regression
     (exchange rules + strategy group names vs 0c323cd).
  6. Rule priority ordering (AI before Google/Microsoft/GitHub/China/GEOIP/FINAL;
     domestic AI before category-ai-!cn / China.list / GEOIP,CN).
  7. Clash dns.nameserver-policy coverage vs SSOT dns_mode (overseas & domestic).
  8. Encoding & line-ending hygiene (UTF-8 without BOM, pure LF).
  9. Optional Markdown audit report (--report docs/ai-rules-audit-report.md).

Exit code: 0 on PASS, 1 on any error.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
BASELINE_REF = "0c323cd"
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


def git_show(rel_path: str) -> str:
    res = subprocess.run(
        ["git", "show", f"{BASELINE_REF}:{rel_path}"],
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
    if len(parts) < 2:
        return None
    rt = parts[0].lower()
    if rt not in QX_TYPE_TO_STD:
        return None
    if len(parts) < 3:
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


def check_qx_files(ssot: dict, rep: Reporter) -> Tuple[Set[Tuple[str, str, str]], Set[str], List[str]]:
    qx_path = ROOT / "quantumultx-ai.conf"
    text = qx_path.read_text(encoding="utf-8")
    sections = parse_ini_sections(text, (";", "#"))

    # Policy names
    policies = set(QX_BUILTIN_POLICIES)
    policy_names_only: List[str] = []
    for _, line in sections.get("policy", []):
        if "=" in line:
            rhs = line.split("=", 1)[1]
            pname = rhs.split(",", 1)[0].strip()
            policies.add(pname)
            policy_names_only.append(pname)

    # Check [filter_remote]
    remote_lines = sections.get("filter_remote", [])
    remote_urls = [l.split(",", 1)[0].strip() for _, l in remote_lines]
    for slug in EXPECTED_AI_SLUGS:
        expected_url = f"{ssot['repo_raw_base']}/rules/qx/{slug}.list"
        if expected_url not in remote_urls:
            rep.err(f"QX [filter_remote] missing self-hosted AI list: {expected_url}")
    for u in remote_urls:
        if "blackmatrix7" in u and any(x in u for x in ("/OpenAI/", "/Claude/", "/BardAI/")):
            rep.err(f"QX [filter_remote] still has active blackmatrix7 AI list: {u}")

    # Remote priority check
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

    # Check standalone rules/qx/*.list syntax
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

    # Check [filter_local]
    local_rules = sections.get("filter_local", [])
    seen_local_all: Dict[Tuple[str, str], str] = {}
    ai_set: Set[Tuple[str, str, str]] = set()
    tiktok_set: Set[str] = set()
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
        key = (rt, val)
        if key in seen_local_all:
            rep.err(f"quantumultx-ai.conf:{ln} duplicate rule {rt},{val}")
        seen_local_all[key] = pol
        if pol in ai_policies or (pol == "DIRECT" and val in cn_ai_values):
            ai_set.add((rt, val, pol))
            ai_last_idx = pos
        if pol == "🎵 TikTok":
            tiktok_set.add(val)

    if geoip_idx != -1 and ai_last_idx > geoip_idx:
        rep.err("quantumultx-ai.conf [filter_local] AI rule placed after geoip,cn")
    if final_idx != -1 and ai_last_idx > final_idx:
        rep.err("quantumultx-ai.conf [filter_local] AI rule placed after FINAL")

    # MITM unchanged vs baseline (compare rule content, not line numbers)
    base_qx = parse_ini_sections(git_show("quantumultx-ai.conf"), (";", "#"))
    if [l for _, l in sections.get("mitm", [])] != [l for _, l in base_qx.get("mitm", [])]:
        rep.err("quantumultx-ai.conf [mitm] section changed from baseline!")

    # Policy names unchanged vs baseline
    base_pols = [l.split("=", 1)[1].split(",", 1)[0].strip() for _, l in base_qx.get("policy", []) if "=" in l]
    if policy_names_only != base_pols:
        rep.err(f"quantumultx-ai.conf policy groups changed: {base_pols} -> {policy_names_only}")

    return ai_set, tiktok_set, policy_names_only


def check_loon_files(ssot: dict, rep: Reporter) -> Tuple[Set[Tuple[str, str, str]], Set[str]]:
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

    # Check [Remote Rule]
    remote_urls = [l.split(",", 1)[0].strip() for _, l in sections.get("Remote Rule", [])]
    for slug in EXPECTED_AI_SLUGS:
        expected_url = f"{ssot['repo_raw_base']}/rules/list/{slug}.list"
        if expected_url not in remote_urls:
            rep.err(f"Loon [Remote Rule] missing self-hosted AI list: {expected_url}")
    for u in remote_urls:
        if "blackmatrix7" in u and any(x in u for x in ("/OpenAI/", "/Claude/", "/BardAI/")):
            rep.err(f"Loon [Remote Rule] still has active blackmatrix7 AI list: {u}")

    # Check standalone rules/list/*.list syntax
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

    # Remote priority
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

    # Check local [Rule]
    local_rules = sections.get("Rule", [])
    seen_all: Dict[Tuple[str, str], str] = {}
    ai_set: Set[Tuple[str, str, str]] = set()
    tiktok_set: Set[str] = set()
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
        if pol in ai_policies or (pol == "DIRECT" and val in cn_ai_values):
            ai_set.add((rt, val, pol))
            ai_last_idx = pos
        if pol == "🎵 TikTok":
            tiktok_set.add(val)

    if geoip_idx != -1 and ai_last_idx > geoip_idx:
        rep.err("loon-ai.conf [Rule] AI rule placed after GEOIP,CN")
    if final_idx != -1 and ai_last_idx > final_idx:
        rep.err("loon-ai.conf [Rule] AI rule placed after FINAL")

    # MITM hostname must remain empty
    mitm_lines = [l for _, l in sections.get("MITM", [])]
    if "hostname =" not in mitm_lines and not any(re.match(r"^hostname\s*=\s*$", l) for l in mitm_lines):
        rep.err(f"loon-ai.conf [MITM] hostname is not empty: {mitm_lines}")
    base_loon = parse_ini_sections(git_show("loon-ai.conf"), ("#", ";"))
    if [l for _, l in sections.get("MITM", [])] != [l for _, l in base_loon.get("MITM", [])]:
        rep.err("loon-ai.conf [MITM] section changed from baseline!")

    base_pols = [l.split("=", 1)[0].strip() for _, l in base_loon.get("Proxy Group", []) if "=" in l]
    if policy_names_only != base_pols:
        rep.err(f"loon-ai.conf policy groups changed: {base_pols} -> {policy_names_only}")

    return ai_set, tiktok_set


def check_sr_files(ssot: dict, rep: Reporter) -> Tuple[Set[Tuple[str, str, str]], Set[str]]:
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

    base_sr = parse_ini_sections(git_show("shadowrocket-ai.conf"), ("#", ";"))
    if [l for _, l in sections.get("MITM", [])] != [l for _, l in base_sr.get("MITM", [])]:
        rep.err("shadowrocket-ai.conf [MITM] section changed from baseline!")
    base_pols = [l.split("=", 1)[0].strip() for _, l in base_sr.get("Proxy Group", []) if "=" in l]
    if policy_names_only != base_pols:
        rep.err(f"shadowrocket-ai.conf policy groups changed: {base_pols} -> {policy_names_only}")

    return ai_set, tiktok_set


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


def check_clash_files(ssot: dict, rep: Reporter) -> Tuple[Set[Tuple[str, str, str]], Set[str]]:
    clash_path = ROOT / "clash-ai.yaml"
    data = _load_yaml_dup_check(clash_path.read_text(encoding="utf-8"), "clash-ai.yaml", rep)
    base_data = yaml.safe_load(git_show("clash-ai.yaml"))

    # Standalone clash yaml files
    for fname in ("ai-overseas.yaml", "ai-cn.yaml"):
        p = ROOT / "rules" / "clash" / fname
        d = _load_yaml_dup_check(p.read_text(encoding="utf-8"), str(p.relative_to(ROOT)), rep)
        if not isinstance(d, dict) or not isinstance(d.get("payload"), list):
            rep.err(f"{p.relative_to(ROOT)} missing payload list")

    # Strategy groups unchanged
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

    # DNS nameserver-policy coverage check
    nsp = data.get("dns", {}).get("nameserver-policy", {})
    overseas_dns_domains: Set[str] = set()
    domestic_dns_domains: Set[str] = set()
    for key_str, servers in nsp.items():
        if key_str.startswith("rule-set:"):
            continue
        is_overseas = any("1.1.1.1" in s or "8.8.8.8" in s for s in servers)
        is_domestic = any("120.53.53.53" in s or "223.5.5.5" in s for s in servers)
        for token in key_str.split(","):
            t = token.strip().lower()
            if t.startswith("+."):
                t = t[2:]
            if is_overseas:
                overseas_dns_domains.add(t)
            if is_domestic:
                domestic_dns_domains.add(t)

    for cat, items in ssot["categories"].items():
        for it in items:
            if it["type"] not in {"DOMAIN-SUFFIX", "DOMAIN"}:
                continue
            val = it["value"].lower()
            if it["dns_mode"] == "overseas" and val not in overseas_dns_domains:
                rep.err(f"clash-ai.yaml nameserver-policy missing overseas DoH for {val}")
            if it["dns_mode"] == "domestic":
                if val not in domestic_dns_domains:
                    rep.err(f"clash-ai.yaml nameserver-policy missing domestic DoH for {val}")
                if val in overseas_dns_domains:
                    rep.err(f"clash-ai.yaml nameserver-policy wrongly routes domestic AI {val} to overseas DoH")

    # Check TikTok extra domains in DNS policy
    for x in ssot.get("tiktok_extra_domains", []):
        if x["value"].lower() not in overseas_dns_domains:
            rep.err(f"clash-ai.yaml nameserver-policy missing overseas DoH for TikTok extra {x['value']}")

    return ai_set, tiktok_set


def check_exchange_unchanged(rep: Reporter) -> None:
    for fname in ("exchange.list", "exchange-qx.list"):
        cur = (ROOT / fname).read_text(encoding="utf-8").replace("\r\n", "\n")
        base = git_show(fname)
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
        base_lines = extract_exchange_lines(git_show(fname))
        if cur_lines != base_lines:
            rep.err(f"{fname} inline exchange rules changed vs baseline {BASELINE_REF}!")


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
    # Build expected normalized (type, value, logical_cat)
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

    # Cross-client domain-set parity ignoring policy name
    def dom_set(s: Set[Tuple[str, str, str]]) -> Set[Tuple[str, str]]:
        return {(rt, val) for rt, val, _ in s}

    base_ds = dom_set(qx_ai)
    for cli, s in (("Loon", loon_ai), ("Shadowrocket", sr_ai), ("Clash", clash_ai)):
        if dom_set(s) != base_ds:
            rep.err(f"Cross-client AI rule set mismatch between QX and {cli}")

    # TikTok parity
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

    # Check cross-policy conflict between AI and TikTok / Exchange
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


def count_baseline_ai_rules() -> Dict[str, int]:
    counts: Dict[str, int] = {}
    qx_base = parse_ini_sections(git_show("quantumultx-ai.conf"), (";", "#"))
    counts["qx"] = sum(
        1 for _, l in qx_base.get("filter_local", [])
        if any(p in l for p in ("🧠 Claude", "💎 Gemini", "🤖 OpenAI", "🛠 Copilot", "🔮 OtherAI"))
    )
    loon_base = parse_ini_sections(git_show("loon-ai.conf"), ("#", ";"))
    counts["loon"] = sum(
        1 for _, l in loon_base.get("Rule", [])
        if any(p in l for p in ("🧠 Claude", "💎 Gemini", "🤖 OpenAI", "🛠 Copilot", "🔮 OtherAI"))
    )
    sr_base = parse_ini_sections(git_show("shadowrocket-ai.conf"), ("#", ";"))
    counts["sr"] = sum(
        1 for _, l in sr_base.get("Rule", [])
        if any(l.endswith(f",{p}") or f",{p}," in l for p in ("Claude", "Gemini", "OpenAI", "Copilot", "OtherAI"))
    )
    clash_base = yaml.safe_load(git_show("clash-ai.yaml"))
    counts["clash"] = sum(
        1 for l in clash_base.get("rules", [])
        if ",🤖 AI 服务" in l and not l.startswith("RULE-SET,")
    )
    return counts


def generate_report(ssot: dict, report_path: Path, rep: Reporter) -> None:
    base_counts = count_baseline_ai_rules()
    total_ssot = sum(len(v) for v in ssot["categories"].values())
    overseas_total = sum(len(ssot["categories"][c]) for c in GROUP_ORDER)
    domestic_total = len(ssot["categories"]["domestic_ai"])

    lines = [
        "# ming-box 统一 AI 规则源（SSOT）实施与验收审计报告",
        "",
        f"- **基线提交**：`{BASELINE_REF}`（本地保护分支 `backup/pre-ai-ssot` 与 `main` 均保留在 `{BASELINE_REF}`）",
        "- **单一规则源**：[ai-ssot.json](file:///C:/Users/suming/.newmax/workspace/xiangfa/ming-box/rules/ai-ssot.json)",
        "- **确定性生成器**：[generate_ai_rules.py](file:///C:/Users/suming/.newmax/workspace/xiangfa/ming-box/scripts/generate_ai_rules.py)",
        "- **自动化校验脚本**：[validate_rules.py](file:///C:/Users/suming/.newmax/workspace/xiangfa/ming-box/scripts/validate_rules.py)",
        f"- **静态验收结果**：{'✅ 全部通过（0 错误）' if not rep.errors else f'❌ 存在 {len(rep.errors)} 个错误'}",
        "",
        "## 一、四端改动统计",
        "",
        "| 客户端配置 | 基线本地 AI 规则 | 新本地 AI 规则 | 海外 AI | 国产 AI 直连 | 远程 AI 列表变更 | TikTok 补充 | MITM / 交易所 / 策略组 |",
        "| :--- | ---: | ---: | ---: | ---: | :--- | ---: | :--- |",
        f"| `quantumultx-ai.conf` | {base_counts['qx']} | {total_ssot} | {overseas_total} | {domestic_total} | 停用 bm7 旧 3 条；启用自托管 6 条 | 18 → 22 | 零变更 |",
        f"| `loon-ai.conf` | {base_counts['loon']} | {total_ssot} | {overseas_total} | {domestic_total} | 停用 bm7 旧 3 条；启用自托管 6 条 | 18 → 22 | 零变更（hostname 为空） |",
        f"| `shadowrocket-ai.conf` | {base_counts['sr']} | {total_ssot} | {overseas_total} | {domestic_total} | 原无 bm7 远程 AI；保持纯本地轻量 | 18 → 22 | 零变更 |",
        f"| `clash-ai.yaml` | {base_counts['clash']} | {total_ssot} | {overseas_total} | {domestic_total} | 保留 MetaCubeX `.mrs`；同步 DNS 策略 | 18 → 22 | 零变更 |",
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
        "## 三、本地原有规则移除 / 清理清单",
        "",
        "| 原规则 | 原分组 | 处置理由 |",
        "| :--- | :--- | :--- |",
    ])
    for rm in ssot.get("local_removed_items", []):
        lines.append(f"| `{rm['rule']}` | `{rm['old_group']}` | {rm['reason']} |")

    lines.extend([
        "",
        "## 四、`blackmatrix7` 旧 AI 远程列表完整展开与差异（共 48 条）",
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
        "## 五、潜在误伤与防护边界",
        "",
        "- **已规避的高风险项**：未引入 `sentry.io`、`stripe.com`、`auth0.com`、`intercom.io`、`datadoghq.com`、`statsigapi.net`、`featuregates.org`、`segment.io`、`algolia.net`、`launchdarkly.com`、`identrust.com`、`challenges.cloudflare.com`、`hcaptcha.com`、`workos.com`、`cdn.usefathom.com`、`IP-ASN,20473`（Vultr 全段）、`HOST-KEYWORD,openai`、`DOMAIN-KEYWORD,generativelanguage`、`host-keyword,antigravity` 及测试环境 `sandbox`/`autopush`/`copilot-stg`。",
        "- **需关注的低概率边界**：",
        "  1. `host.livekit.cloud` / `turn.livekit.cloud` 为 LiveKit 托管域；若其它海外 App 也使用 LiveKit 语音，会随 OpenAI 节点代理（不影响国内直连主流量，可在发现异常时回退）。",
        "  2. `-aiplatform.googleapis.com` 关键词仅匹配包含 `-aiplatform.googleapis.com` 的 Vertex AI 区域端点，不会匹配普通 Google API。",
        "  3. `default.exp-tas.com`（原基线保留）为 VS Code 实验分流服务；如非 Copilot 强依赖，未来可按真机抓包决定是否下线。",
        "  4. **推送前提醒**：QX 与 Loon `[filter_remote]`/`[Remote Rule]` 引用了 `raw.githubusercontent.com/wsuming97/ming.box/main/rules/...`；在用户确认合并并推送至 `main` 之前，这两个 App 拉取新远程 URL 会返回 404，此时由四端已注入的本地内联块完全兜底。",
        "",
        "## 六、三层验收状态（明确区分）",
        "",
        "| 验收层级 | 状态 | 说明 |",
        "| :--- | :--- | :--- |",
        f"| 1. 静态语法与一致性校验 | {'✅ 已通过' if not rep.errors else '❌ 失败'} | 由 `scripts/generate_ai_rules.py --check` 与 `scripts/validate_rules.py` 实跑验证 |",
        "| 2. 客户端实际加载校验 | ⏳ 待真机验证 | 尚未在 Quantumult X / Shadowrocket / Loon / Clash Mi / Clash Verge 实机导入加载 |",
        "| 3. 真实业务访问验证 | ⏳ 待真机验证 | 尚未登录真实账号执行端到端业务请求（不代用户进行账号授权） |",
        "",
        "### 待真机逐项验收清单",
        "",
        "1. ChatGPT Web / Desktop / Codex CLI / OpenAI API 登录、对话、图片上传、实时语音（LiveKit）。",
        "2. Claude Web / Claude Code / Anthropic API / MCP Apps 动态 iframe 渲染（`*.claudemcpcontent.com`）。",
        "3. Gemini Web / Google AI Studio / Gemini API / Vertex AI 区域端点。",
        "4. Google Antigravity IDE / AGY CLI / Agent 通信。",
        "5. Google Flow / Veo / Nano Banana / Labs 创作与媒体生成。",
        "6. Google Colab 网页端、Colab MCP、Colab CLI 运行时创建与输出预览。",
        "7. GitHub Copilot 代码补全、Chat 及附件上传。",
        "8. OpenRouter / Perplexity / ElevenLabs（含 WSS）/ Runway / Replicate（含媒体输出）。",
        "9. DeepSeek / Kimi / 通义千问 / MiniMax / 豆包 / 智谱 国内直连速度与 DNS 解析。",
        "10. TikTok 浏览、直播与 TikTok Shop 链接加载；交易所与微信直连无回归。",
        "11. 推送 `main` 后在 QX 与 Loon 中更新远程订阅，确认 6 个 `rules/*/ai-*.list` 拉取正常。",
        "",
    ])
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_bytes(("\n".join(lines)).encode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate ming-box AI & TikTok rules across 4 clients")
    parser.add_argument("--report", type=Path, help="Write Markdown audit report to path")
    args = parser.parse_args()

    rep = Reporter()
    ssot = json.loads(SSOT_PATH.read_text(encoding="utf-8"))

    ssot_seen = check_ssot(ssot, rep)
    check_shadowing([(rt, val, cat) for (rt, val), cat in ssot_seen.items()], "SSOT", rep)
    check_generator_determinism(rep)
    check_encoding_and_eol(rep)
    check_exchange_unchanged(rep)

    qx_ai, qx_tk, _ = check_qx_files(ssot, rep)
    loon_ai, loon_tk = check_loon_files(ssot, rep)
    sr_ai, sr_tk = check_sr_files(ssot, rep)
    clash_ai, clash_tk = check_clash_files(ssot, rep)

    check_parity_and_conflicts(
        ssot,
        qx_ai,
        loon_ai,
        sr_ai,
        clash_ai,
        {"QX": qx_tk, "Loon": loon_tk, "Shadowrocket": sr_tk, "Clash": clash_tk},
        rep,
    )

    if args.report:
        generate_report(ssot, args.report, rep)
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
