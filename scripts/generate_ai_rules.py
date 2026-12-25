#!/usr/bin/env python3
"""Deterministic AI & TikTok rule generator for ming-box.

Reads rules/ai-ssot.json and:
  1. Generates standalone rule lists under rules/qx/, rules/list/, rules/clash/.
  2. Updates quantumultx-ai.conf, loon-ai.conf, shadowrocket-ai.conf, clash-ai.yaml
     idempotently (keeping strategy group names, exchange rules, DNS architecture,
     MITM, and subscription placeholders intact).
  3. Keeps tiktok.list, tiktok-qx.list, and inline TikTok supplement blocks in sync.

Usage:
  python scripts/generate_ai_rules.py --write
  python scripts/generate_ai_rules.py --check
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SSOT_PATH = ROOT / "rules" / "ai-ssot.json"

QX_TYPE_MAP = {
    "DOMAIN-SUFFIX": "host-suffix",
    "DOMAIN": "host",
    "DOMAIN-KEYWORD": "host-keyword",
    "IP-CIDR": "ip-cidr",
    "IP-CIDR6": "ip6-cidr",
}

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

FILE_SLUG_CATEGORIES: List[Tuple[str, List[str]]] = [
    ("ai-claude", ["claude"]),
    ("ai-openai", ["openai"]),
    ("ai-gemini", ["gemini", "antigravity", "google_creative", "google_colab"]),
    ("ai-copilot", ["copilot"]),
    ("ai-other", ["other_ai"]),
    ("ai-cn", ["domestic_ai"]),
]

TIKTOK_BASE_DOMAINS = [
    "byteintl.net",
    "byteintl.com",
    "byteoversea.net",
    "ttwstatic.com",
    "ttlivecdn.com",
    "ttcdn-us.com",
    "ttoverseaus.net",
    "byteeffecttos-g.com",
    "bytefcdn-oversea.com",
    "bytefcdn-ttpeu.com",
    "tiktokcdn-eu.com",
    "tiktokeu-cdn.com",
    "tiktokrow-cdn.com",
    "tiktokv.eu",
    "tiktokw.us",
    "tiktokw.eu",
    "tiktokvapp.com",
    "tiktokstaticb.com",
]

OVERSEAS_DOH = [
    "https://1.1.1.1/dns-query",
    "https://8.8.8.8/dns-query",
]

DOMESTIC_DOH = [
    "https://120.53.53.53/dns-query",
    "https://223.5.5.5/dns-query",
]


def load_ssot() -> dict:
    return json.loads(SSOT_PATH.read_text(encoding="utf-8"))


def fmt_qx_rule(item: dict, policy: str) -> str:
    qtype = QX_TYPE_MAP[item["type"]]
    val = item["value"]
    if item.get("no_resolve"):
        return f"{qtype}, {val}, {policy}, no-resolve"
    return f"{qtype}, {val}, {policy}"


def fmt_std_rule(item: dict, policy: str | None = None) -> str:
    rtype = item["type"]
    val = item["value"]
    parts = [rtype, val]
    if policy is not None:
        parts.append(policy)
    if item.get("no_resolve"):
        parts.append("no-resolve")
    return ",".join(parts)


def get_tiktok_domains(ssot: dict) -> List[str]:
    extras = [x["value"] for x in ssot.get("tiktok_extra_domains", [])]
    seen = set()
    out = []
    for d in TIKTOK_BASE_DOMAINS + extras:
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out


def render_qx_list(ssot: dict, slug: str, cats: List[str]) -> str:
    policy = ssot["policies"][cats[0]]["qx"]
    lines = [
        "# ═══════════════════════════════════════════════════════════════",
        f"# Quantumult X AI 规则集：{slug}（由 scripts/generate_ai_rules.py 自动生成）",
        "# 单一规则源：rules/ai-ssot.json",
        "# 格式规范：TYPE, PATTERN, POLICY[, no-resolve]",
        "# ═══════════════════════════════════════════════════════════════",
        "",
    ]
    for cat in cats:
        label = ssot["policies"][cat]["label"]
        lines.append(f"# ====== {label} ======")
        for item in ssot["categories"][cat]:
            lines.append(fmt_qx_rule(item, policy))
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def render_std_list(ssot: dict, slug: str, cats: List[str]) -> str:
    lines = [
        "# ═══════════════════════════════════════════════════════════════",
        f"# AI 规则集：{slug}（供 Shadowrocket / Loon 使用，自动生成）",
        "# 单一规则源：rules/ai-ssot.json",
        "# ═══════════════════════════════════════════════════════════════",
        "",
    ]
    for cat in cats:
        label = ssot["policies"][cat]["label"]
        lines.append(f"# ====== {label} ======")
        for item in ssot["categories"][cat]:
            lines.append(fmt_std_rule(item))
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def render_clash_yaml(ssot: dict, title: str, cats: List[str]) -> str:
    lines = [
        "# ═══════════════════════════════════════════════════════════════",
        f"# Clash/Mihomo classical 规则集：{title}（自动生成）",
        "# 单一规则源：rules/ai-ssot.json",
        "# ═══════════════════════════════════════════════════════════════",
        "payload:",
    ]
    for cat in cats:
        label = ssot["policies"][cat]["label"]
        lines.append(f"  # {label}")
        for item in ssot["categories"][cat]:
            lines.append(f"  - {fmt_std_rule(item)}")
    return "\n".join(lines) + "\n"


def render_tiktok_list(domains: List[str]) -> str:
    lines = [
        "# ═══════════════════════════════════════════════════════════════",
        "# TikTok 补充 CDN / 国际域名规则集（供 Shadowrocket / Loon 远程引用）",
        "# ═══════════════════════════════════════════════════════════════",
        "",
        f"# ====== 海外 CDN / 静态资源 / 直播 / 电商 / 国际 API 域名（{len(domains)} 条）======",
    ]
    for d in domains:
        lines.append(f"DOMAIN-SUFFIX,{d}")
    return "\n".join(lines) + "\n"


def render_tiktok_qx_list(domains: List[str]) -> str:
    infra = ["byteintl.net", "byteintl.com", "byteoversea.net"]
    rest = [d for d in domains if d not in infra]
    lines = [
        "# ═══════════════════════════════════════════════════════════════",
        "# Quantumult X TikTok 防卡顿补充域名规则集",
        "# 补全 blackmatrix7/TikTok.list 缺失的海外 CDN / 静态资源 / 直播 / 电商域名",
        "# 并于 China.list 之前抢回 byteintl.net，防止被误伤直连",
        "# 格式规范：TYPE,PATTERN,POLICY",
        "# ═══════════════════════════════════════════════════════════════",
        "",
        "# ====== 字节海外基建（抢在 China.list 之前）======",
    ]
    for d in infra:
        lines.append(f"host-suffix, {d}, 🎵 TikTok")
    lines.extend([
        "",
        f"# ====== 静态资源 / 直播 / 美欧及海外 CDN / 电商（{len(rest)} 条）======",
    ])
    for d in rest:
        lines.append(f"host-suffix, {d}, 🎵 TikTok")
    return "\n".join(lines) + "\n"


def replace_block(content: str, pattern: str, replacement: str, desc: str) -> str:
    match = re.search(pattern, content, flags=re.DOTALL)
    if not match:
        raise RuntimeError(f"Could not find target block ({desc}) for replacement")
    return content[:match.start()] + replacement + content[match.end():]


def build_qx_remote_ai_block(ssot: dict) -> str:
    base = ssot["repo_raw_base"]
    return "\n".join([
        "; ──────── ② AI 服务（自托管 SSOT 规则集；已停用 blackmatrix7 旧 AI 列表）────────",
        "; BEGIN GENERATED AI REMOTE RULES",
        f"{base}/rules/qx/ai-claude.list, tag=🧠 Claude, force-policy=🧠 Claude, update-interval=86400, opt-parser=false, enabled=true",
        f"{base}/rules/qx/ai-openai.list, tag=🤖 OpenAI, force-policy=🤖 OpenAI, update-interval=86400, opt-parser=false, enabled=true",
        f"{base}/rules/qx/ai-gemini.list, tag=💎 Gemini, force-policy=💎 Gemini, update-interval=86400, opt-parser=false, enabled=true",
        f"{base}/rules/qx/ai-copilot.list, tag=🛠 Copilot, force-policy=🛠 Copilot, update-interval=86400, opt-parser=false, enabled=true",
        f"{base}/rules/qx/ai-other.list, tag=🔮 OtherAI, force-policy=🔮 OtherAI, update-interval=86400, opt-parser=false, enabled=true",
        "; 以下 blackmatrix7 旧 AI 列表含通用 SDK/支付/监控/整段 Vultr ASN 误伤，且停更于 2025-06-06，已由上方自托管 SSOT 替代停用",
        "; https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/QuantumultX/Claude/Claude.list, tag=🧠 Claude(旧), force-policy=🧠 Claude, update-interval=172800, opt-parser=false, enabled=false",
        "; https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/QuantumultX/OpenAI/OpenAI.list, tag=🤖 OpenAI(旧), force-policy=🤖 OpenAI, update-interval=172800, opt-parser=false, enabled=false",
        "; https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/QuantumultX/BardAI/BardAI.list, tag=💎 Gemini(旧), force-policy=💎 Gemini, update-interval=172800, opt-parser=false, enabled=false",
        "; END GENERATED AI REMOTE RULES",
    ])


def build_qx_remote_cn_ai_line(ssot: dict) -> str:
    base = ssot["repo_raw_base"]
    return "\n".join([
        "; BEGIN GENERATED DOMESTIC AI REMOTE RULE",
        f"{base}/rules/qx/ai-cn.list, tag=国产AI直连, force-policy=DIRECT, update-interval=86400, opt-parser=false, enabled=true",
        "; END GENERATED DOMESTIC AI REMOTE RULE",
    ])


def build_qx_local_ai_block(ssot: dict) -> str:
    lines = [
        "; ──────── ② AI 服务（本地内联同步块，由 rules/ai-ssot.json 自动生成）────────",
        "; 注：本地内联同步块（与 [filter_remote] 自托管规则由 rules/ai-ssot.json 同源生成；远程失效或不同步更新时的优先级与残留边界详见 docs/ai-rules-audit-report.md）",
        "; BEGIN GENERATED AI RULES",
    ]
    for cat in GROUP_ORDER:
        meta = ssot["policies"][cat]
        lines.append("")
        lines.append(f"; {meta['label']}")
        for item in ssot["categories"][cat]:
            lines.append(fmt_qx_rule(item, meta["qx"]))
    lines.append("")
    meta_cn = ssot["policies"]["domestic_ai"]
    lines.append(f"; {meta_cn['label']}")
    for item in ssot["categories"]["domestic_ai"]:
        lines.append(fmt_qx_rule(item, meta_cn["qx"]))
    lines.append("; END GENERATED AI RULES")
    return "\n".join(lines)


def build_qx_local_tiktok_block(domains: List[str]) -> str:
    lines = [
        "; ──────── TikTok 补充 CDN 兜底（在 geoip, cn 之前）────────",
        "; BEGIN GENERATED TIKTOK RULES",
    ]
    for d in domains:
        lines.append(f"host-suffix, {d}, 🎵 TikTok")
    lines.append("; END GENERATED TIKTOK RULES")
    return "\n".join(lines)


def update_quantumultx(text: str, ssot: dict, tiktok_domains: List[str]) -> str:
    text = text.replace("\r\n", "\n")
    # 1. Remote AI rules
    remote_ai_new = build_qx_remote_ai_block(ssot)
    if "; BEGIN GENERATED AI REMOTE RULES" in text:
        text = replace_block(
            text,
            r"; ──────── ② AI 服务（自托管 SSOT.*?;\s*END GENERATED AI REMOTE RULES",
            remote_ai_new,
            "QX remote AI block",
        )
    else:
        text = replace_block(
            text,
            r"; ──────── ② AI 服务（远程规则集）────────\n.*?(?=\n; limbopro 表单内容不可控)",
            remote_ai_new,
            "QX initial remote AI block",
        )

    # 2. Remote domestic AI rule at top of ③ 国内直连
    cn_remote_new = build_qx_remote_cn_ai_line(ssot)
    if "; BEGIN GENERATED DOMESTIC AI REMOTE RULE" in text:
        text = replace_block(
            text,
            r"; BEGIN GENERATED DOMESTIC AI REMOTE RULE.*?; END GENERATED DOMESTIC AI REMOTE RULE",
            cn_remote_new,
            "QX remote domestic AI block",
        )
    else:
        anchor = "; ──────── ③ 国内直连（必须在国外服务前面）────────\n"
        if anchor not in text:
            raise RuntimeError("QX domestic anchor not found")
        text = text.replace(anchor, anchor + cn_remote_new + "\n", 1)

    # 3. Local AI rules
    local_ai_new = build_qx_local_ai_block(ssot)
    if "; BEGIN GENERATED AI RULES" in text:
        text = replace_block(
            text,
            r"; ──────── ② AI 服务（本地(?:兜底|内联同步块).*?;\s*END GENERATED AI RULES",
            local_ai_new,
            "QX local AI block",
        )
    else:
        text = replace_block(
            text,
            r"; ──────── ② AI 服务（本地补充）────────.*?(?=\n\n; ──────── 交易所（本地加固)",
            local_ai_new,
            "QX initial local AI block",
        )

    # 4. Local TikTok block
    tk_new = build_qx_local_tiktok_block(tiktok_domains)
    if "; BEGIN GENERATED TIKTOK RULES" in text:
        text = replace_block(
            text,
            r"; ──────── TikTok 补充 CDN 兜底.*?;\s*END GENERATED TIKTOK RULES",
            tk_new,
            "QX local TikTok block",
        )
    else:
        text = replace_block(
            text,
            r"; ──────── TikTok 补充 CDN 兜底（在 geoip, cn 之前）────────.*?(?=\n\n; ──────── ⑦ 兜底（本地）)",
            tk_new,
            "QX initial local TikTok block",
        )

    return text


def build_loon_remote_ai_block(ssot: dict) -> str:
    base = ssot["repo_raw_base"]
    return "\n".join([
        "# ──────── ② AI 服务（自托管 SSOT 规则集；已停用 blackmatrix7 旧 AI 列表）────────",
        "# BEGIN GENERATED AI REMOTE RULES",
        f"{base}/rules/list/ai-claude.list, policy=🧠 Claude, tag=Claude, enabled=true",
        f"{base}/rules/list/ai-openai.list, policy=🤖 OpenAI, tag=OpenAI, enabled=true",
        f"{base}/rules/list/ai-gemini.list, policy=💎 Gemini, tag=Gemini, enabled=true",
        f"{base}/rules/list/ai-copilot.list, policy=🛠 Copilot, tag=Copilot, enabled=true",
        f"{base}/rules/list/ai-other.list, policy=🔮 OtherAI, tag=OtherAI, enabled=true",
        "# 以下 blackmatrix7 旧 AI 列表含通用 SDK/支付/监控/整段 Vultr ASN 误伤，且停更于 2025-06-06，已由上方自托管 SSOT 替代停用",
        "# https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Loon/Claude/Claude.list, policy=🧠 Claude, tag=Claude(旧), enabled=false",
        "# https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Loon/OpenAI/OpenAI.list, policy=🤖 OpenAI, tag=OpenAI(旧), enabled=false",
        "# https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Loon/BardAI/BardAI.list, policy=💎 Gemini, tag=Gemini(旧), enabled=false",
        "# END GENERATED AI REMOTE RULES",
    ])


def build_loon_remote_cn_ai_line(ssot: dict) -> str:
    base = ssot["repo_raw_base"]
    return "\n".join([
        "# BEGIN GENERATED DOMESTIC AI REMOTE RULE",
        f"{base}/rules/list/ai-cn.list, policy=DIRECT, tag=国产AI直连, enabled=true",
        "# END GENERATED DOMESTIC AI REMOTE RULE",
    ])


def build_loon_local_ai_block(ssot: dict) -> str:
    lines = [
        "# ──────── ② AI 服务（本地兜底，由 rules/ai-ssot.json 自动生成）────────",
        "# BEGIN GENERATED AI RULES",
    ]
    for cat in GROUP_ORDER:
        meta = ssot["policies"][cat]
        lines.append("")
        lines.append(f"# {meta['label']}")
        for item in ssot["categories"][cat]:
            lines.append(fmt_std_rule(item, meta["loon"]))
    lines.append("")
    meta_cn = ssot["policies"]["domestic_ai"]
    lines.append(f"# {meta_cn['label']}")
    for item in ssot["categories"]["domestic_ai"]:
        lines.append(fmt_std_rule(item, meta_cn["loon"]))
    lines.append("# END GENERATED AI RULES")
    return "\n".join(lines)


def build_std_tiktok_block(domains: List[str], header: str, policy: str) -> str:
    lines = [
        header,
        "# BEGIN GENERATED TIKTOK RULES",
    ]
    for d in domains:
        lines.append(f"DOMAIN-SUFFIX,{d},{policy}")
    lines.append("# END GENERATED TIKTOK RULES")
    return "\n".join(lines)


def update_loon(text: str, ssot: dict, tiktok_domains: List[str]) -> str:
    text = text.replace("\r\n", "\n")
    # 1. Remote AI rules
    remote_ai_new = build_loon_remote_ai_block(ssot)
    if "# BEGIN GENERATED AI REMOTE RULES" in text:
        text = replace_block(
            text,
            r"# ──────── ② AI 服务（自托管 SSOT.*?# END GENERATED AI REMOTE RULES",
            remote_ai_new,
            "Loon remote AI block",
        )
    else:
        text = replace_block(
            text,
            r"# ──────── ② AI 服务（远程规则集）────────.*?(?=\n\n# ──────── ③ 国内直连)",
            remote_ai_new,
            "Loon initial remote AI block",
        )

    # 2. Remote domestic AI rule at top of ③ 国内直连
    cn_remote_new = build_loon_remote_cn_ai_line(ssot)
    if "# BEGIN GENERATED DOMESTIC AI REMOTE RULE" in text:
        text = replace_block(
            text,
            r"# BEGIN GENERATED DOMESTIC AI REMOTE RULE.*?# END GENERATED DOMESTIC AI REMOTE RULE",
            cn_remote_new,
            "Loon remote domestic AI block",
        )
    else:
        anchor = "# ──────── ③ 国内直连（必须在国外服务前面）────────\n"
        if anchor not in text:
            raise RuntimeError("Loon domestic anchor not found")
        text = text.replace(anchor, anchor + cn_remote_new + "\n", 1)

    # 3. Local AI rules
    local_ai_new = build_loon_local_ai_block(ssot)
    if "# BEGIN GENERATED AI RULES" in text:
        text = replace_block(
            text,
            r"# ──────── ② AI 服务（本地兜底.*?# END GENERATED AI RULES",
            local_ai_new,
            "Loon local AI block",
        )
    else:
        text = replace_block(
            text,
            r"# ──────── ② AI 服务（本地补充）────────.*?(?=\n\n# ──────── 交易所（本地加固)",
            local_ai_new,
            "Loon initial local AI block",
        )

    # 4. Local TikTok block
    tk_new = build_std_tiktok_block(
        tiktok_domains,
        "# ──────── TikTok 补充 CDN 兜底 ────────",
        "🎵 TikTok",
    )
    if "# BEGIN GENERATED TIKTOK RULES" in text:
        text = replace_block(
            text,
            r"# ──────── TikTok 补充 CDN 兜底 ────────.*?# END GENERATED TIKTOK RULES",
            tk_new,
            "Loon local TikTok block",
        )
    else:
        text = replace_block(
            text,
            r"# ──────── TikTok 补充 CDN 兜底 ────────.*?(?=\n\n# ──────── ⑦ 兜底（本地）)",
            tk_new,
            "Loon initial local TikTok block",
        )

    return text


def build_sr_ai_block(ssot: dict) -> str:
    lines = [
        "# ──────── ② AI 服务：独立策略组代理（由 rules/ai-ssot.json 自动生成）────────",
        "# BEGIN GENERATED AI RULES",
    ]
    for cat in GROUP_ORDER:
        meta = ssot["policies"][cat]
        lines.append("")
        lines.append(f"# {meta['label']}")
        for item in ssot["categories"][cat]:
            lines.append(fmt_std_rule(item, meta["sr"]))
    lines.append("# END GENERATED AI RULES")
    return "\n".join(lines)


def build_sr_domestic_ai_block(ssot: dict) -> str:
    meta_cn = ssot["policies"]["domestic_ai"]
    lines = [
        "# BEGIN GENERATED DOMESTIC AI RULES",
        f"# {meta_cn['label']}",
    ]
    for item in ssot["categories"]["domestic_ai"]:
        lines.append(fmt_std_rule(item, meta_cn["sr"]))
    lines.append("# END GENERATED DOMESTIC AI RULES")
    return "\n".join(lines)


def update_shadowrocket(text: str, ssot: dict, tiktok_domains: List[str]) -> str:
    text = text.replace("\r\n", "\n")
    # 1. Overseas AI rules
    ai_new = build_sr_ai_block(ssot)
    if "# BEGIN GENERATED AI RULES" in text:
        text = replace_block(
            text,
            r"# ──────── ② AI 服务：独立策略组代理.*?# END GENERATED AI RULES",
            ai_new,
            "Shadowrocket AI block",
        )
    else:
        text = replace_block(
            text,
            r"# ──────── ② AI 服务：独立策略组代理 ────────.*?(?=\n\n\n# ──────── ③ 国内直连：远程规则集)",
            ai_new,
            "Shadowrocket initial AI block",
        )

    # 2. Domestic AI rules at top of ③ 国内直连
    cn_new = build_sr_domestic_ai_block(ssot)
    if "# BEGIN GENERATED DOMESTIC AI RULES" in text:
        text = replace_block(
            text,
            r"# BEGIN GENERATED DOMESTIC AI RULES.*?# END GENERATED DOMESTIC AI RULES",
            cn_new,
            "Shadowrocket domestic AI block",
        )
    else:
        anchor = "# ──────── ③ 国内直连：远程规则集 ────────\n"
        if anchor not in text:
            raise RuntimeError("Shadowrocket domestic anchor not found")
        text = text.replace(anchor, anchor + cn_new + "\n", 1)

    # 3. Local TikTok block
    tk_new = build_std_tiktok_block(
        tiktok_domains,
        "# TikTok 补充 CDN 本地兜底（防止远程 tiktok.list 未及时刷新或拉取失败）",
        "TikTok",
    )
    if "# BEGIN GENERATED TIKTOK RULES" in text:
        text = replace_block(
            text,
            r"# TikTok 补充 CDN 本地兜底.*?# END GENERATED TIKTOK RULES",
            tk_new,
            "Shadowrocket TikTok block",
        )
    else:
        text = replace_block(
            text,
            r"# TikTok 补充 CDN 本地兜底（防止远程 tiktok\.list 未及时刷新或拉取失败）.*?(?=\n# TikTok 国际版（在 DouYin 之后)",
            tk_new,
            "Shadowrocket initial TikTok block",
        )

    return text


def _dns_key_for_item(item: dict) -> str:
    if item["type"] == "DOMAIN-SUFFIX":
        return f"+.{item['value']}"
    if item["type"] == "DOMAIN":
        return item["value"]
    raise ValueError(f"Unsupported DNS policy type: {item['type']}")


def _format_dns_group_entries(comment: str, keys: List[str], doh_servers: List[str]) -> List[str]:
    lines = [f'    # {comment}']
    key_str = ",".join(keys)
    lines.append(f'    "{key_str}":')
    for s in doh_servers:
        lines.append(f"      - {s}")
    return lines


def build_clash_dns_ai_block(ssot: dict) -> str:
    lines = [
        "    # BEGIN GENERATED AI DNS POLICY",
        "    # ====== 国产 AI 域名强制走国内 DNS（直连防误判，由 rules/ai-ssot.json 自动生成）======",
    ]
    cn_keys = [_dns_key_for_item(it) for it in ssot["categories"]["domestic_ai"] if it["dns_mode"] == "domestic"]
    lines.extend(_format_dns_group_entries("国产 AI（直连）", cn_keys, DOMESTIC_DOH))

    lines.append("    # ====== 海外 AI 域名强制走海外 IP-DoH（防污染，与分流规则 100% 对齐）======")
    dns_buckets: List[Tuple[str, List[str]]] = [
        ("Claude", ["claude"]),
        ("OpenAI", ["openai"]),
        ("Gemini / Google 创作 / Google Colab", ["gemini", "google_creative", "google_colab"]),
        ("Google Antigravity", ["antigravity"]),
        ("Copilot", ["copilot"]),
        ("OtherAI", ["other_ai"]),
    ]
    for label, cats in dns_buckets:
        keys: List[str] = []
        seen = set()
        for cat in cats:
            for it in ssot["categories"][cat]:
                if it["dns_mode"] == "overseas":
                    k = _dns_key_for_item(it)
                    if k not in seen:
                        seen.add(k)
                        keys.append(k)
        lines.extend(_format_dns_group_entries(label, keys, OVERSEAS_DOH))
    lines.append("    # END GENERATED AI DNS POLICY")
    return "\n".join(lines)


def build_clash_rules_ai_block(ssot: dict) -> str:
    lines = [
        "  # ──────── ④ AI 服务：本地精确域名规则（由 rules/ai-ssot.json 自动生成）────────",
        "  # BEGIN GENERATED AI RULES",
    ]
    for cat in GROUP_ORDER:
        meta = ssot["policies"][cat]
        lines.append("")
        lines.append(f"  # {meta['label']}")
        for item in ssot["categories"][cat]:
            lines.append(f"  - {fmt_std_rule(item, meta['clash'])}")
    lines.append("")
    meta_cn = ssot["policies"]["domestic_ai"]
    lines.append(f"  # {meta_cn['label']}（抢在 category-ai-!cn 远程规则集之前）")
    for item in ssot["categories"]["domestic_ai"]:
        lines.append(f"  - {fmt_std_rule(item, meta_cn['clash'])}")
    lines.append("  # END GENERATED AI RULES")
    return "\n".join(lines)


def build_clash_tiktok_block(domains: List[str]) -> str:
    lines = [
        "  # TikTok 补充 CDN/静态/直播/电商域名（抢在 cn-domains 前保住 byteintl.net 并补全漏网 CDN）",
        "  # BEGIN GENERATED TIKTOK RULES",
    ]
    for d in domains:
        lines.append(f"  - DOMAIN-SUFFIX,{d},🎵 TikTok")
    lines.append("  # END GENERATED TIKTOK RULES")
    return "\n".join(lines)


def update_clash(text: str, ssot: dict, tiktok_domains: List[str]) -> str:
    text = text.replace("\r\n", "\n")
    # 1. DNS nameserver-policy AI block: place FIRST inside nameserver-policy so explicit
    #    domestic/overseas AI entries always outrank rule-set:cn-domains / category-ai-!cn
    #    (Mihomo evaluates nameserver-policy top-to-bottom, first match wins).
    dns_ai_new = build_clash_dns_ai_block(ssot)
    if "# BEGIN GENERATED AI DNS POLICY" in text:
        # Remove existing AI DNS block wherever it currently sits
        text = re.sub(
            r"\n    # BEGIN GENERATED AI DNS POLICY.*?    # END GENERATED AI DNS POLICY",
            "",
            text,
            count=1,
            flags=re.DOTALL,
        )
    else:
        text = re.sub(
            r"\n    # ====== AI 域名强制走海外 DNS（防污染，最高优先级）======.*?(?=\n    # ====== 社交与流媒体域名强制走海外 DNS)",
            "",
            text,
            count=1,
            flags=re.DOTALL,
        )
    anchor_nsp = "  nameserver-policy:\n"
    if anchor_nsp not in text:
        raise RuntimeError("Clash nameserver-policy anchor not found")
    text = text.replace(anchor_nsp, anchor_nsp + dns_ai_new + "\n", 1)

    # 2. Ensure extra TikTok domains are in the social/streaming DNS policy line
    extra_tk_keys = [f"+.{x['value']}" for x in ssot.get("tiktok_extra_domains", [])]
    social_pattern = r'    "\+\.twitter\.com,\+\.twimg\.com,\+\.x\.com,\+\.tiktok\.com,\+\.tiktokv\.com,\+\.byteoversea\.com[^"]*":'
    social_replacement = (
        '    "+.twitter.com,+.twimg.com,+.x.com,+.tiktok.com,+.tiktokv.com,+.byteoversea.com,'
        + ",".join(extra_tk_keys)
        + '":'
    )
    text = replace_block(text, social_pattern, social_replacement, "Clash social/TikTok DNS line")

    # 3. Local AI rules block
    rules_ai_new = build_clash_rules_ai_block(ssot)
    if "# BEGIN GENERATED AI RULES" in text:
        text = replace_block(
            text,
            r"  # ──────── ④ AI 服务：本地精确域名规则.*?  # END GENERATED AI RULES",
            rules_ai_new,
            "Clash rules AI block",
        )
    else:
        text = replace_block(
            text,
            r"  # ──────── ④ AI 服务：本地精确域名规则（不依赖远程下载）────────.*?(?=\n\n  # ──────── ⑤ AI 远程规则集)",
            rules_ai_new,
            "Clash initial rules AI block",
        )

    # 4. TikTok supplement rules block
    tk_new = build_clash_tiktok_block(tiktok_domains)
    if "# BEGIN GENERATED TIKTOK RULES" in text:
        text = replace_block(
            text,
            r"  # TikTok 补充 CDN/静态/直播.*?  # END GENERATED TIKTOK RULES",
            tk_new,
            "Clash TikTok block",
        )
    else:
        text = replace_block(
            text,
            r"  # TikTok 补充 CDN/静态/直播域名（抢在 cn-domains 前保住 byteintl\.net 并补全漏网 CDN）.*?(?=\n  - RULE-SET,tiktok,🎵 TikTok)",
            tk_new,
            "Clash initial TikTok block",
        )

    return text


def compute_outputs(ssot: dict) -> Dict[Path, str]:
    outputs: Dict[Path, str] = {}
    tiktok_domains = get_tiktok_domains(ssot)

    # Standalone rule lists
    for slug, cats in FILE_SLUG_CATEGORIES:
        outputs[ROOT / "rules" / "qx" / f"{slug}.list"] = render_qx_list(ssot, slug, cats)
        outputs[ROOT / "rules" / "list" / f"{slug}.list"] = render_std_list(ssot, slug, cats)

    outputs[ROOT / "rules" / "clash" / "ai-overseas.yaml"] = render_clash_yaml(ssot, "ai-overseas", GROUP_ORDER)
    outputs[ROOT / "rules" / "clash" / "ai-cn.yaml"] = render_clash_yaml(ssot, "ai-cn", ["domestic_ai"])

    # TikTok shared lists
    outputs[ROOT / "tiktok.list"] = render_tiktok_list(tiktok_domains)
    outputs[ROOT / "tiktok-qx.list"] = render_tiktok_qx_list(tiktok_domains)

    # Four client main configs
    qx_path = ROOT / "quantumultx-ai.conf"
    loon_path = ROOT / "loon-ai.conf"
    sr_path = ROOT / "shadowrocket-ai.conf"
    clash_path = ROOT / "clash-ai.yaml"

    outputs[qx_path] = update_quantumultx(qx_path.read_text(encoding="utf-8"), ssot, tiktok_domains)
    outputs[loon_path] = update_loon(loon_path.read_text(encoding="utf-8"), ssot, tiktok_domains)
    outputs[sr_path] = update_shadowrocket(sr_path.read_text(encoding="utf-8"), ssot, tiktok_domains)
    outputs[clash_path] = update_clash(clash_path.read_text(encoding="utf-8"), ssot, tiktok_domains)

    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate AI & TikTok rules from rules/ai-ssot.json")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Write generated files")
    group.add_argument("--check", action="store_true", help="Verify generated files are up-to-date")
    args = parser.parse_args()

    ssot = load_ssot()
    outputs = compute_outputs(ssot)

    if args.check:
        drifted = []
        for path, expected in outputs.items():
            if not path.exists():
                drifted.append(f"MISSING: {path.relative_to(ROOT)}")
                continue
            actual = path.read_bytes()
            if actual != expected.encode("utf-8"):
                drifted.append(f"DRIFT:   {path.relative_to(ROOT)}")
        if drifted:
            print("Generator check FAILED:")
            for line in drifted:
                print("  " + line)
            return 1
        print(f"Generator check PASSED ({len(outputs)} files up-to-date, UTF-8 no BOM, pure LF).")
        return 0

    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))
        print(f"WROTE {path.relative_to(ROOT)} ({len(content.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
