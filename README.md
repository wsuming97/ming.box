# 🚀 Ming.Box — 终极全栖开荒与深度调优系统

> 一站式工具箱：VPS 新机初始化 + DMIT 深度调优 + iOS 全平台 AI 代理配置。

---

## 📌 目录

- [⚡ VPS 一键初始化](#-vps-一键初始化)
- [📱 iOS 代理配置（AI 专用）](#-ios-代理配置ai-专用)

---

## ⚡ VPS 一键初始化

SSH 登录你的 VPS（需 root 权限），执行：

```bash
bash <(curl -sL https://raw.githubusercontent.com/wsuming97/ming.box/main/init.sh)
```

或使用 wget：

```bash
bash <(wget -qO- https://raw.githubusercontent.com/wsuming97/ming.box/main/init.sh)
```

> 🔒 脚本需要 root 权限运行，支持 Debian / Ubuntu / CentOS / Rocky / Alma / Alpine 等主流系统。

### 📋 功能一览

脚本包含两大模块，通过顶层菜单一键切换：

#### 🛡️ 模块一：新机防御与优化阵列

快速完成全新 VPS 的安全加固和性能优化，支持**一键全自动**串行执行（选 0）。

| 功能 | 说明 |
|------|------|
| 📦 系统更新 | `apt update && upgrade` + 安装 curl/wget/nano/sudo |
| 🕐 时区校正 | 设置为 `Asia/Shanghai` |
| 💾 SWAP 管理 | 交互式创建/删除虚拟内存，自定义大小 |
| 🛡️ Fail2ban | SSH 防暴力破解，3 次错误封 24 小时 |
| 🔑 SSH 安全 | 修改端口为 55520 + 密钥登录（yuju 版） |
| ⚡ BBRx 加速 | jerry048/Tune 内核调优 + BBRx 拥塞控制 |

#### 🛠️ 模块二：极客实验与深水专区（DMIT Box）

面向 DMIT 等高端 VPS 的深度网络调优工具箱。

<details>
<summary><b>🌐 网络工具（点击展开）</b></summary>

| 编号 | 功能 | 说明 |
|------|------|------|
| 1 | 网络体检 | 检测 IPv4/IPv6/DNS/MTU 状态 |
| 2 | 体检+自动修复 | 自动重拉 IPv6 地址/刷新 DNS |
| 3 | 开启 IPv6 | 重拉地址和路由，修复 RA/SLAAC |
| 4 | 关闭 IPv6 | 系统级 sysctl 禁用 |
| 5 | DNS 切换 | Cloudflare / Google / Quad9 |
| 6 | DNS 恢复 | 回到备份状态 |
| 7 | MTU 工具 | 自动探测 / 手动设置 / 开机持久化 |
| 8-10 | IPv4/IPv6 优先级 | 切换系统解析优先级 |
| 11 | IPv6 /64 工具 | 地址池管理 / NAT66 随机出网 |

</details>

<details>
<summary><b>🚄 TCP/BBR 调优（点击展开）</b></summary>

| 编号 | 功能 | 说明 |
|------|------|------|
| 12 | TCP 通用调优 | BBR + FQ + 缓冲区优化 |
| 13 | 恢复 Linux 默认 | CUBIC + pfifo_fast |
| 14 | 恢复 DMIT 默认 | DMIT 原厂 TCP 参数 |
| 15 | BBR 检测 | 检查内核 BBR 支持情况 |
| 16 | 安装 BBRv3 | XanMod 内核（需重启） |

</details>

<details>
<summary><b>🔐 系统/安全（点击展开）</b></summary>

| 编号 | 功能 | 说明 |
|------|------|------|
| 17 | 时区设置 | Asia/Shanghai |
| 18 | SSH 安全工具 | 密码/密钥/端口管理 |
| 19 | DD 重装系统 | 一键重装 Debian/Ubuntu/CentOS/Alpine 等 |

</details>

<details>
<summary><b>🧪 测试脚本（点击展开）</b></summary>

| 编号 | 功能 |
|------|------|
| GB5 | Geekbench 5 性能测试 |
| Bench | bench.sh 综合测试 |
| 回程 | 三网回程路由测试 |
| IP 质量 | IP.Check.Place 检测 |
| NodeQuality | 节点质量测试 |
| Telegram | Telegram 延迟测试 |
| 流媒体 | 流媒体解锁检测 |

</details>

<details>
<summary><b>🧰 工具（点击展开）</b></summary>

| 编号 | 功能 | 说明 |
|------|------|------|
| 21 | 一键还原 | 撤销脚本所有改动（DNS/MTU/IPv6/TCP/SSH） |
| 22 | 环境快照 | 保存当前系统网络配置（方便发工单） |
| 23 | 换 IP 防失联 | cloud-init / QGA 自动适配新 IP |

</details>

### 🔧 系统要求

- **权限**：root
- **系统**：Debian 10+ / Ubuntu 20.04+ / CentOS 7+ / Rocky 8+ / Alma 8+ / Alpine
- **架构**：x86_64 / ARM64
- **依赖**：curl 或 wget（脚本会自动安装缺失工具）

### ⚠️ 注意事项

- 脚本会在 `/root/dmit-backup/` 下自动备份原始配置，可使用「一键还原」恢复
- DD 重装系统功能**会清空系统盘**，请谨慎使用
- BBRv3 / BBRx 需要重启才能生效
- SSH 端口修改后请记住新端口，避免锁自己

---

## 📱 iOS 代理配置（AI 专用）

iOS 全平台代理配置，专为 AI 高强度使用场景定制。  
Claude / Gemini / OpenAI / Copilot 独立分流，防 DNS 泄露，按地区自动测速。

### 一键导入

| APP | 配置链接 | 导入方式 |
|-----|---------|---------|
| **Shadowrocket**（小火箭） | `https://raw.githubusercontent.com/wsuming97/ming.box/main/shadowrocket-ai.conf` | 配置 → + → 粘贴链接 → 下载 → 使用配置 |
| **Quantumult X**（圈X） | `https://raw.githubusercontent.com/wsuming97/ming.box/main/quantumultx-ai.conf` | ⚙️ → 配置文件 → 下载 → 粘贴链接 |
| **Loon** | `https://raw.githubusercontent.com/wsuming97/ming.box/main/loon-ai.conf` | 配置 → 从URL下载 → 粘贴链接 |
| **Clash / Mihomo**（Clash Mi / Verge） | `https://raw.githubusercontent.com/wsuming97/ming.box/main/clash-ai.yaml` | 导入模板 → 将 `proxy-providers.sub1.url` 替换为你的订阅链接 |

> ⚠️ 导入后需要**重新添加你的节点订阅**，配置文件不包含节点信息。

### ✨ 功能特性

**🧠 AI 服务独立分流** — 每个 AI 服务独立选择节点，互不影响：

| 策略组 | 覆盖服务 | 建议节点 |
|--------|---------|---------|
| 🧠 Claude | claude.ai / anthropic.com / claude.app / claudemcpcontent.com / 官方 IP 段 | 美国 |
| 💎 Gemini | Gemini / AI Studio / Vertex AI / Antigravity / Flow / Veo / Nano Banana / Colab | 日本 / 美国 |
| 🤖 OpenAI | ChatGPT / Codex / API / LiveKit 语音 / `cdn.openaimerge.com` | 日本 / 美国（封 HK） |
| 🛠 Copilot | githubcopilot.com / copilot.microsoft.com / copilot.cloud.microsoft 等 | 美国 |
| 🔮 OtherAI | OpenRouter / Perplexity / ElevenLabs / Runway / Replicate / Cursor / Grok / Meta AI 等 | 美国 / 日本 |
| DIRECT / 🔒 国内服务 | DeepSeek / Kimi / Moonshot / MiniMax / 通义千问 / 豆包 / 百川 / 智谱 | 国内直连 |

统一 AI 规则源（SSOT）总计覆盖 **147 条唯一规则**（海外 AI **136** 条 + 国产 AI 直连 **11** 条），**9 个逻辑分组**全部复用现有前端策略组，不增加额外节点选择组。

**🛡 DNS 防泄露** — 禁用系统 DNS + DoH 加密 + AI 域名走海外 DNS + IPv6 关闭 + WebRTC 拦截

**📺 流媒体分流** — YouTube / Netflix / Disney+ / TikTok / Telegram / Twitter 独立策略组

**⚡ 自动测速** — 🇭🇰 香港 · 🇹🇼 台湾 · 🇯🇵 日本 · 🇸🇬 新加坡 · 🇰🇷 韩国 · 🇺🇸 美国，每 5 分钟测速

**🎵 TikTok 解锁** — 默认美国区（支持切换日/韩/台）

### 导入后必做

1. **添加节点订阅**：导入配置后需重新添加机场订阅链接
2. **选择节点**：为各策略组选择合适的节点
3. **断开重连**：修改配置后关闭 → 重新打开

### 🧪 验证

- DNS 泄露：[ip.net.coffee/dns](https://ip.net.coffee/dns/)
- IP 泄露：[ipleak.net](https://ipleak.net/)
- WebRTC：[browserleaks.com/webrtc](https://browserleaks.com/webrtc)

### 🔧 统一 AI 规则源（SSOT）与长期维护指南

> **维护铁律**：后续增加、修改或删除 AI 域名时，**原则上只修改 `rules/ai-ssot.json`**，禁止直接手工编辑四端主配置中的 `BEGIN GENERATED ...` / `END GENERATED ...` 区块以及 `rules/{qx,list,clash}/` 生成产物。

#### 核心文件位置

- **单一规则源**：`rules/ai-ssot.json`
- **确定性生成器**：`scripts/generate_ai_rules.py`
- **自动化校验脚本**：`scripts/validate_rules.py`
- **审计与边界说明报告**：`docs/ai-rules-audit-report.md`
- **GitHub Actions CI**：`.github/workflows/ci.yml`（支持 `main` push / PR / `workflow_dispatch`，含 Mihomo 官方内核加载与反例测试）

#### 9 个逻辑分组与四端对应关系

| SSOT 逻辑分组 | Quantumult X 策略组 | Shadowrocket 策略组 | Loon 策略组 | Clash 策略组 | 生成文件（`qx` / `list`） |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `claude` | `🧠 Claude` | `Claude` | `🧠 Claude` | `🤖 AI 服务` | `ai-claude.list` |
| `openai` | `🤖 OpenAI` | `OpenAI` | `🤖 OpenAI` | `🤖 AI 服务` | `ai-openai.list` |
| `gemini` | `💎 Gemini` | `Gemini` | `💎 Gemini` | `🤖 AI 服务` | `ai-gemini.list` |
| `antigravity` | `💎 Gemini` | `Gemini` | `💎 Gemini` | `🤖 AI 服务` | `ai-gemini.list` |
| `google_creative` | `💎 Gemini` | `Gemini` | `💎 Gemini` | `🤖 AI 服务` | `ai-gemini.list` |
| `google_colab` | `💎 Gemini` | `Gemini` | `💎 Gemini` | `🤖 AI 服务` | `ai-gemini.list` |
| `copilot` | `🛠 Copilot` | `Copilot` | `🛠 Copilot` | `🤖 AI 服务` | `ai-copilot.list` |
| `other_ai` | `🔮 OtherAI` | `OtherAI` | `🔮 OtherAI` | `🤖 AI 服务` | `ai-other.list` |
| `domestic_ai` | `DIRECT` | `DIRECT` | `DIRECT` | `🔒 国内服务` | `ai-cn.list` |

> Clash/Mihomo 另有汇总文件 `rules/clash/ai-overseas.yaml` 与 `rules/clash/ai-cn.yaml`（`classical` 格式），并自动同步 `clash-ai.yaml` 中 `dns.nameserver-policy` 的显式海外/国内 DoH 条目（前置在所有 `rule-set:*` 之前）。

#### 增加 / 删除域名标准流程

1. 编辑 `rules/ai-ssot.json` 中对应分组（每条规则须填写 `type`、`value`、`no_resolve`、`dns_mode`、`status`、`product`、`source`、`purpose`、`confidence`）。
2. 执行确定性生成：
   ```bash
   python scripts/generate_ai_rules.py --write
   ```
3. 执行全量静态校验（含 `--check`、四端一致性、正反例、DNS 覆盖、非回归与泄露检查；可选加 `--check-remote-mrs` 核实 MetaCubeX 远程覆盖）：
   ```bash
   python scripts/validate_rules.py --check-remote-mrs --report docs/ai-rules-audit-report.md
   ```
4. 使用 `git diff` 核对变更仅落在预期 AI / TikTok / DNS 区域，交易所规则、MITM 与策略组零意外变更后提交。

#### QX 与 Loon 本地/远程共存运维提示

- Quantumult X 与 Loon 当前同时保留**同源本地内联块**和**自托管远程规则集**。
- 修改或删除域名并合入 `main` 后，**不要只点「更新远程资源」**，请同时重新导入主配置并更新远程资源，避免旧本地条目覆盖或残留（详见 `docs/ai-rules-audit-report.md` 第六节）。

#### 回退方式

- 回退单个配置文件至 SSOT 改造前基线：
  ```bash
  git checkout backup/pre-ai-ssot -- quantumultx-ai.conf loon-ai.conf shadowrocket-ai.conf clash-ai.yaml
  ```
- 整体切回改造前基线分支：`git checkout main` 或 `git checkout backup/pre-ai-ssot`。

### 规则来源

[blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) · [limbopro/Profiles4limbo](https://github.com/limbopro/Profiles4limbo) · [w37fhy/QuantumultX](https://github.com/w37fhy/QuantumultX) · [KOP-XIAO/QuantumultX](https://github.com/KOP-XIAO/QuantumultX) · [Semporia/TikTok-Unlock](https://github.com/Semporia/TikTok-Unlock) · [Koolson/Qure](https://github.com/Koolson/Qure)

---

## 📜 License

MIT
