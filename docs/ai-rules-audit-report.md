# ming-box 统一 AI 规则源（SSOT）实施与验收审计报告

- **基线提交**：`0c323cd`（本地保护分支 `backup/pre-ai-ssot` 与 `main` 均保留在 `0c323cd`）
- **单一规则源**：[ai-ssot.json](file:///C:/Users/suming/.newmax/workspace/xiangfa/ming-box/rules/ai-ssot.json)
- **确定性生成器**：[generate_ai_rules.py](file:///C:/Users/suming/.newmax/workspace/xiangfa/ming-box/scripts/generate_ai_rules.py)
- **自动化校验脚本**：[validate_rules.py](file:///C:/Users/suming/.newmax/workspace/xiangfa/ming-box/scripts/validate_rules.py)
- **远程 `.mrs` 核查模式**：已在线拉取 MetaCubeX `.list` 源实证
- **静态验收结果**：✅ 全部通过（0 错误）

## 一、四端改动统计

| 客户端配置 | 基线本地 AI 规则 | 新本地 AI 规则 | 海外 AI | 国产 AI 直连 | 远程 AI 列表变更 | TikTok 补充 | MITM / 交易所 / 策略组 |
| :--- | ---: | ---: | ---: | ---: | :--- | ---: | :--- |
| `quantumultx-ai.conf` | 78 | 147 | 136 | 11 | 停用 bm7 旧 3 条；启用自托管 6 条 | 18 → 22 | 零变更 |
| `loon-ai.conf` | 78 | 147 | 136 | 11 | 停用 bm7 旧 3 条；启用自托管 6 条 | 18 → 22 | 零变更（hostname 为空） |
| `shadowrocket-ai.conf` | 79 | 147 | 136 | 11 | 原无 bm7 远程 AI；保持纯本地轻量 | 18 → 22 | 零变更 |
| `clash-ai.yaml` | 77 | 147 | 136 | 11 | 保留 MetaCubeX `.mrs`；显式 AI DNS 已前置最高优先级 | 18 → 22 | 零变更 |

### 逻辑分组分布（共 9 组，复用现有前端策略组）

| 逻辑分组 | 条数 | QX 策略组 | SR 策略组 | Loon 策略组 | Clash 策略组 |
| :--- | ---: | :--- | :--- | :--- | :--- |
| `claude`（Claude（Web / Claude Code / API / MCP Apps）） | 13 | `🧠 Claude` | `Claude` | `🧠 Claude` | `🤖 AI 服务` |
| `gemini`（Gemini（Web / AI Studio / Gemini API / NotebookLM）） | 25 | `💎 Gemini` | `Gemini` | `💎 Gemini` | `🤖 AI 服务` |
| `antigravity`（Google Antigravity（IDE / AGY CLI / Agent）） | 12 | `💎 Gemini` | `Gemini` | `💎 Gemini` | `🤖 AI 服务` |
| `google_creative`（Google 创作（Flow / Veo / Nano Banana / Labs）） | 10 | `💎 Gemini` | `Gemini` | `💎 Gemini` | `🤖 AI 服务` |
| `google_colab`（Google Colab（Web / Colab MCP / Colab CLI）） | 4 | `💎 Gemini` | `Gemini` | `💎 Gemini` | `🤖 AI 服务` |
| `openai`（OpenAI（ChatGPT / Codex / API）） | 17 | `🤖 OpenAI` | `OpenAI` | `🤖 OpenAI` | `🤖 AI 服务` |
| `copilot`（GitHub / Microsoft Copilot） | 8 | `🛠 Copilot` | `Copilot` | `🛠 Copilot` | `🤖 AI 服务` |
| `other_ai`（OtherAI（OpenRouter / Perplexity / ElevenLabs / Runway / Replicate 等）） | 47 | `🔮 OtherAI` | `OtherAI` | `🔮 OtherAI` | `🤖 AI 服务` |
| `domestic_ai`（国产 AI 服务（直连）） | 11 | `DIRECT` | `DIRECT` | `DIRECT` | `🔒 国内服务` |

## 二、新增 / 迁移域名完整清单

| 分组 | 类型 | 规则值 | 状态 | 产品/工具 | 来源 | 用途 | 四端覆盖 | 可信度 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `claude` | `DOMAIN-SUFFIX` | `claude.app` | `added` | Claude | MetaCubeX category-ai-!cn + Google DoH (160.79.104.10) | Claude 官方应用域（解析至 Anthropic 官方 IP 段） | QX/SR/Loon/Clash | 高 |
| `claude` | `DOMAIN-SUFFIX` | `claudemcpcontent.com` | `added` | Claude Code / MCP Apps | Anthropic 官方文档 (claude.com) + Google DoH (160.79.104.10) | MCP Apps 交互组件动态沙箱 iframe 域名（官方要求通配） | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN-SUFFIX` | `gemini.google` | `added` | Gemini | MetaCubeX category-ai-!cn + Google DoH | Gemini 官方独立 TLD 入口域 | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN-SUFFIX` | `gemini.gstatic.com` | `added` | Gemini Static | MetaCubeX category-ai-!cn + Google DoH | Gemini 专属静态资源子域（不放开整个 gstatic.com） | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN-SUFFIX` | `ai.studio` | `added` | Google AI Studio | MetaCubeX category-ai-!cn + Google DoH | Google AI Studio 官方短域名入口 | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN-SUFFIX` | `ai.google.dev` | `migrated_bm7` | Gemini API 文档 | blackmatrix7 BardAI.list 迁移 + MetaCubeX category-ai-!cn + Google DoH | Gemini 开发者文档与 SDK 入口 | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN-SUFFIX` | `generativeai.google` | `migrated_bm7` | Gemini / Google AI | blackmatrix7 BardAI.list 迁移 + MetaCubeX category-ai-!cn + Google DoH | Google Generative AI 官方门户 | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN-SUFFIX` | `aiplatform.googleapis.com` | `added` | Vertex AI / Gemini API | Google Antigravity / Vertex 官方文档 + Google DoH | Vertex AI / Gemini 全局 API 端点 | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN-KEYWORD` | `-aiplatform.googleapis.com` | `added` | Vertex AI / Gemini API | Google Cloud Vertex AI 区域端点命名规范 | 关键词子串匹配：补齐 DOMAIN-SUFFIX 因连字符无法匹配的 Vertex AI 区域端点（如 us-central1-aiplatform.googleapis.com）；属子串匹配而非精确匹配，存在理论子串边界 | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN` | `notebooklm-pa.googleapis.com` | `added` | NotebookLM | MetaCubeX category-ai-!cn + Google DoH | NotebookLM 后端 PA API 接口 | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN` | `notebooklm.googleapis.com` | `added` | NotebookLM | MetaCubeX category-ai-!cn + Google DoH | NotebookLM API 接口 | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN` | `robinfrontend-pa.googleapis.com` | `added` | Gemini Web / App | MetaCubeX category-ai-!cn + Google DoH | Gemini 移动端/网页前端核心 API | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN` | `geminiweb-pa.clients6.google.com` | `added` | Gemini Web | MetaCubeX category-ai-!cn + Google DoH | Gemini Web RPC 后端接口 | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN` | `alkalimakersuite-pa.clients6.google.com` | `migrated_bm7` | Google AI Studio | blackmatrix7 BardAI.list 迁移 + MetaCubeX category-ai-!cn + Google DoH | Google AI Studio clients6 API 接口 | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN` | `alkalicore-pa.clients6.google.com` | `added` | Google AI Studio | MetaCubeX category-ai-!cn + Google DoH | Google AI Studio 核心 RPC 接口 | QX/SR/Loon/Clash | 高 |
| `gemini` | `DOMAIN` | `webchannel-alkalimakersuite-pa.clients6.google.com` | `added` | Google AI Studio | MetaCubeX category-ai-!cn + Google DoH | Google AI Studio 流式 WebChannel 通道 | QX/SR/Loon/Clash | 高 |
| `antigravity` | `DOMAIN-SUFFIX` | `antigravity.google` | `added` | Google Antigravity | antigravity.google 官方文档 + Google DoH | Antigravity 官网、OAuth 回调与远程 Agent 入口 | QX/SR/Loon/Clash | 高 |
| `antigravity` | `DOMAIN-SUFFIX` | `antigravity.google.com` | `added` | Google Antigravity | MetaCubeX category-ai-!cn + Google DoH | Antigravity Google 子域入口 | QX/SR/Loon/Clash | 高 |
| `antigravity` | `DOMAIN-SUFFIX` | `antigravity-unleash.goog` | `added` | Google Antigravity | yeahwu 线索核验 + Google DoH | Antigravity 特性开关与远端配置域 | QX/SR/Loon/Clash | 高 |
| `antigravity` | `DOMAIN` | `antigravity.googleapis.com` | `added` | Google Antigravity | MetaCubeX category-ai-!cn + Google DoH | Antigravity 核心 API 端点 | QX/SR/Loon/Clash | 高 |
| `antigravity` | `DOMAIN` | `antigravity-pa.googleapis.com` | `added` | Google Antigravity | MetaCubeX category-ai-!cn + Google DoH | Antigravity PA 后端服务（IDE/AGY CLI/Agent） | QX/SR/Loon/Clash | 高 |
| `antigravity` | `DOMAIN` | `antigravity.static.usercontent.goog` | `added` | Google Antigravity | MetaCubeX category-ai-!cn + Google DoH | Antigravity 静态用户内容沙箱域 | QX/SR/Loon/Clash | 高 |
| `antigravity` | `DOMAIN` | `cloudcode-pa.googleapis.com` | `added` | Antigravity / Cloud Code | Google Antigravity 官方防火墙说明 + Google DoH | Cloud Code / Agent 编排核心 API | QX/SR/Loon/Clash | 高 |
| `antigravity` | `DOMAIN` | `daily-cloudcode-pa.googleapis.com` | `added` | Antigravity / Cloud Code | Google Antigravity / Cloud Code / Gemini Code Assist 官方企业防火墙网络说明 + Google DoH | 桌面端/CLI 登录与 Agent 通信必需的生产后端端点（与 cloudcode-pa.googleapis.com、aicode.googleapis.com 并列；sandbox/autopush 测试域已排除） | QX/SR/Loon/Clash | 高 |
| `antigravity` | `DOMAIN` | `cloudaicompanion.googleapis.com` | `added` | Antigravity / Gemini Code Assist | Google Cloud 官方文档 + Google DoH | Gemini Code Assist 后端接口 | QX/SR/Loon/Clash | 高 |
| `antigravity` | `DOMAIN` | `aicode.googleapis.com` | `added` | Antigravity / AI Code | Google Antigravity 官方防火墙说明 + Google DoH | Google AI 代码助手 API 端点 | QX/SR/Loon/Clash | 高 |
| `antigravity` | `DOMAIN` | `businessaicode.googleapis.com` | `added` | Antigravity / Business AI Code | yeahwu 线索核验 + Google DoH | 企业版 AI 代码助手 API 端点 | QX/SR/Loon/Clash | 中 |
| `antigravity` | `DOMAIN` | `aida.googleapis.com` | `added` | Antigravity / AIDA | MetaCubeX category-ai-!cn + Google DoH | Google AI 开发辅助后端 API | QX/SR/Loon/Clash | 高 |
| `google_creative` | `DOMAIN-SUFFIX` | `flow.google` | `added` | Google Flow / Veo / Nano Banana | MetaCubeX category-ai-!cn + Google DoH | Google Flow 独立短域名入口 | QX/SR/Loon/Clash | 高 |
| `google_creative` | `DOMAIN-SUFFIX` | `flow.google.com` | `added` | Google Flow / Veo / Nano Banana | blog.google + MetaCubeX category-ai-!cn + Google DoH | Google Flow 创意工作室（集成 Veo / Nano Banana） | QX/SR/Loon/Clash | 高 |
| `google_creative` | `DOMAIN-SUFFIX` | `jules.google` | `added` | Google Jules | MetaCubeX category-ai-!cn + Google DoH | Google Jules 异步编程 Agent 入口域 | QX/SR/Loon/Clash | 高 |
| `google_creative` | `DOMAIN-SUFFIX` | `jules.google.com` | `added` | Google Jules | MetaCubeX category-ai-!cn + Google DoH | Google Jules Web 控制台 | QX/SR/Loon/Clash | 高 |
| `google_creative` | `DOMAIN-SUFFIX` | `opal.google` | `added` | Google Opal | MetaCubeX category-ai-!cn + Google DoH | Google Labs Opal AI 工作流入口域 | QX/SR/Loon/Clash | 高 |
| `google_creative` | `DOMAIN-SUFFIX` | `opal.google.com` | `added` | Google Opal | MetaCubeX category-ai-!cn + Google DoH | Google Labs Opal Web 应用域 | QX/SR/Loon/Clash | 高 |
| `google_creative` | `DOMAIN-SUFFIX` | `stitch.withgoogle.com` | `added` | Google Stitch | MetaCubeX category-ai-!cn + Google DoH | Google Labs Stitch AI UI 生成工具 | QX/SR/Loon/Clash | 高 |
| `google_creative` | `DOMAIN` | `aisandbox-pa.googleapis.com` | `added` | Google Flow / Veo / Nano Banana | MetaCubeX category-ai-!cn + 实测解析核验 | Flow / ImageFX / Veo / Nano Banana 媒体生成后端 API | QX/SR/Loon/Clash | 高 |
| `google_colab` | `DOMAIN-SUFFIX` | `colab.google` | `added` | Google Colab | Google 官方 + Google DoH | Google Colab 官方主域 | QX/SR/Loon/Clash | 高 |
| `google_colab` | `DOMAIN-SUFFIX` | `colab.research.google.com` | `added` | Google Colab Web | Google 官方 + Google DoH | Google Colab Jupyter Notebook 主界面 | QX/SR/Loon/Clash | 高 |
| `google_colab` | `DOMAIN-SUFFIX` | `colaboratory.googleapis.com` | `added` | Colab MCP / Colab CLI | Google 官方 API/MCP 文档 (colaboratory.googleapis.com/mcp) + Google DoH | Colab 托管 MCP 端点与 Colab CLI 运行时 REST API | QX/SR/Loon/Clash | 高 |
| `google_colab` | `DOMAIN-SUFFIX` | `colab.googleusercontent.com` | `added` | Google Colab Runtime | Google 官方 + Google DoH | Colab 专属输出与运行时沙箱子域（不放开整个 googleusercontent.com） | QX/SR/Loon/Clash | 高 |
| `openai` | `DOMAIN-SUFFIX` | `chat.com` | `added` | ChatGPT | MetaCubeX openai.list + Google DoH | OpenAI 官方收购并跳转至 ChatGPT 的入口短域 | QX/SR/Loon/Clash | 高 |
| `openai` | `DOMAIN-SUFFIX` | `oaistatsig.com` | `added` | ChatGPT / Codex Desktop | OpenAI 官方防火墙文档 + MetaCubeX openai.list + Google DoH | OpenAI 第一方 Statsig 遥测与特性开关域（替代通用 statsigapi.net） | QX/SR/Loon/Clash | 高 |
| `openai` | `DOMAIN` | `cdn.openaimerge.com` | `added` | OpenAI / ChatGPT CDN | OpenAI 官方企业防火墙白名单文档 + Google DoH | OpenAI 官方允许列表明确列出的静态/合并资源 CDN 子域（按最小范围原则仅保留精确子域，不扩大至整个 openaimerge.com 父后缀） | QX/SR/Loon/Clash | 高 |
| `openai` | `DOMAIN-SUFFIX` | `chatgpt.livekit.cloud` | `migrated_bm7` | ChatGPT 实时语音 | blackmatrix7 OpenAI.list 迁移 + MetaCubeX openai.list + Google DoH | ChatGPT LiveKit 语音通话 WebRTC/WSS 服务域 | QX/SR/Loon/Clash | 高 |
| `openai` | `DOMAIN-SUFFIX` | `host.livekit.cloud` | `migrated_bm7` | ChatGPT 实时语音 | OpenAI×LiveKit Cloud 官方合作架构 + bm7 OpenAI.list + MetaCubeX openai.list + Google DoH | LiveKit Cloud 托管信令域（承载 ChatGPT Advanced Voice/Realtime 实时语音信令；共享基础设施，详见边界说明） | QX/SR/Loon/Clash | 中 |
| `openai` | `DOMAIN-SUFFIX` | `turn.livekit.cloud` | `migrated_bm7` | ChatGPT 实时语音 | OpenAI×LiveKit Cloud 官方合作架构 + bm7 OpenAI.list + MetaCubeX openai.list + Google DoH | LiveKit Cloud TURN 中继域（保障 ChatGPT 实时语音连通；共享基础设施，详见边界说明） | QX/SR/Loon/Clash | 中 |
| `openai` | `DOMAIN` | `openaicom.imgix.net` | `migrated_bm7` | OpenAI 图片 CDN | blackmatrix7 OpenAI.list 迁移 + MetaCubeX openai.list | OpenAI 专属 Imgix 图片渲染子域（从 bm7 精确迁出） | QX/SR/Loon/Clash | 高 |
| `copilot` | `DOMAIN-SUFFIX` | `copilot.cloud.microsoft` | `added` | Microsoft Copilot | MetaCubeX category-ai-!cn + Google DoH | Microsoft 365 Copilot 云端入口 | QX/SR/Loon/Clash | 高 |
| `copilot` | `DOMAIN` | `copilot-telemetry-service.githubusercontent.com` | `added` | GitHub Copilot | MetaCubeX category-ai-!cn + Google DoH | GitHub Copilot 新版遥测服务子域 | QX/SR/Loon/Clash | 高 |
| `copilot` | `DOMAIN` | `copilotprodattachments.blob.core.windows.net` | `added` | GitHub Copilot | MetaCubeX category-ai-!cn + Google DoH | Copilot 对话附件 Azure Blob 存储域 | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `openrouter.ai` | `added` | OpenRouter | OpenRouter 官方 + MetaCubeX category-ai-!cn + Google DoH | OpenRouter 网页与 API 网关 (openrouter.ai/api/v1) | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `pplx.ai` | `added` | Perplexity | Perplexity 官方 + MetaCubeX category-ai-!cn + Google DoH | Perplexity 短链与跳转域名 | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `elevenlabs.io` | `added` | ElevenLabs | ElevenLabs 官方 + MetaCubeX category-ai-!cn + Google DoH | ElevenLabs 主站及 API/WSS (api.elevenlabs.io) | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `elevenlabs.com` | `added` | ElevenLabs | MetaCubeX category-ai-!cn + Google DoH | ElevenLabs 官网入口域名 | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `elevenlabsusercontent.com` | `added` | ElevenLabs | MetaCubeX category-ai-!cn + Google DoH | ElevenLabs 生成音频用户内容域 | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `runwayml.com` | `added` | Runway | Runway 官方文档 + Google DoH | Runway 主站及 API (api.dev.runwayml.com) | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `replicate.com` | `added` | Replicate | Replicate 官方 + Google DoH | Replicate 主站与模型推理 API | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `replicate.delivery` | `added` | Replicate | Replicate 官方 + Google DoH | Replicate 生成图片/视频/音频输出 CDN 域 | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `windsurf.com` | `added` | Windsurf | MetaCubeX category-ai-!cn + Google DoH | Windsurf 新主域名（原仅配置旧版 windsurf.ai） | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `suno.com` | `added` | Suno | MetaCubeX category-ai-!cn + Google DoH | Suno AI 音乐生成主域 | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `udio.com` | `added` | Udio | 精选 P1 + Google DoH | Udio AI 音乐生成主域 | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `together.ai` | `added` | Together AI | 精选 P1 + Google DoH | Together AI 推理 API 平台 | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `civitai.com` | `added` | Civitai | 精选 P1 + Google DoH | Civitai 开源模型社区 | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `bolt.new` | `added` | Bolt.new | MetaCubeX category-ai-!cn + Google DoH | Bolt AI 全栈编程平台 | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `lovable.dev` | `added` | Lovable | MetaCubeX category-ai-!cn + Google DoH | Lovable AI 应用生成平台 | QX/SR/Loon/Clash | 高 |
| `other_ai` | `DOMAIN-SUFFIX` | `ai.com` | `relocated` | ai.com (Crypto.com CEO 旗下独立 AI Agent) | 公开收购报道 (2026-02) + theblock.co | 2026-02 由 Crypto.com CEO 收购并独立运营，从 OpenAI 组迁至 OtherAI | QX/SR/Loon/Clash | 高 |
| `domestic_ai` | `DOMAIN-SUFFIX` | `deepseek.com` | `added` | DeepSeek | DeepSeek 官方 + Google DoH（bm7 China.list 缺失） | DeepSeek 网页与 API 国内直连 | QX/SR/Loon/Clash | 高 |
| `domestic_ai` | `DOMAIN-SUFFIX` | `kimi.com` | `added` | Kimi (月之暗面) | Kimi 官方 + Google DoH（bm7 China.list 缺失） | Kimi 国内版直连（不纳入国际版 kimi.ai） | QX/SR/Loon/Clash | 高 |
| `domestic_ai` | `DOMAIN-SUFFIX` | `moonshot.cn` | `added` | Moonshot AI 开放平台 | 月之暗面官方 + Google DoH（bm7 China.list 缺失） | Kimi/Moonshot 国内开放平台 API 直连（不纳入 moonshot.ai） | QX/SR/Loon/Clash | 高 |
| `domestic_ai` | `DOMAIN-SUFFIX` | `minimaxi.com` | `added` | MiniMax | MiniMax 官方 + Google DoH（解析至阿里云北京，bm7 缺失） | MiniMax 国内版直连（不纳入国际版 minimax.io） | QX/SR/Loon/Clash | 高 |
| `domestic_ai` | `DOMAIN-SUFFIX` | `tongyi.com` | `added` | 通义千问 (阿里) | 阿里官方 + Google DoH（解析至 alibabacorp，bm7 缺失） | 通义入口域国内直连 | QX/SR/Loon/Clash | 高 |
| `domestic_ai` | `DOMAIN-SUFFIX` | `qianwen.com` | `added` | 通义千问 (阿里) | 阿里官方 + Google DoH（解析至 alibabacorp，bm7 缺失） | 千问入口域国内直连（不纳入国际版 qwen.ai/qwen.com） | QX/SR/Loon/Clash | 高 |
| `domestic_ai` | `DOMAIN-SUFFIX` | `doubao.com` | `added` | 豆包 (字节跳动) | 豆包官方 + Google DoH（ByteDance.list 已有，显式加固） | 豆包国内版直连（防止 Clash 被 category-ai-!cn 误判） | QX/SR/Loon/Clash | 高 |
| `domestic_ai` | `DOMAIN-SUFFIX` | `baichuan-ai.com` | `added` | 百川智能 | 百川官方 + Google DoH（bm7 China.list 缺失） | 百川大模型国内版直连 | QX/SR/Loon/Clash | 高 |
| `domestic_ai` | `DOMAIN-SUFFIX` | `bigmodel.cn` | `added` | 智谱清言开放平台 | 智谱官方 + Google DoH（bm7 China.list 缺失） | 智谱 GLM 开放平台 API 国内直连 | QX/SR/Loon/Clash | 高 |
| `domestic_ai` | `DOMAIN-SUFFIX` | `zhipuai.cn` | `added` | 智谱 AI | 智谱官方 + Google DoH（bm7 China.list 缺失） | 智谱 AI 官网与服务国内直连 | QX/SR/Loon/Clash | 高 |
| `domestic_ai` | `DOMAIN-SUFFIX` | `chatglm.cn` | `added` | 智谱清言 | 智谱官方 + Google DoH（bm7 China.list 缺失） | 智谱清言网页端国内直连 | QX/SR/Loon/Clash | 高 |

### TikTok 共享清单新增（18 → 22 条）

| 类型 | 域名 | 来源 | 用途 | 四端覆盖 |
| :--- | :--- | :--- | :--- | :--- |
| `DOMAIN-SUFFIX` | `tiktokshop.com` | TikTok Shop 官方 + Google DoH | TikTok Shop 国际电商主域 | tiktok.list / tiktok-qx.list / 四端 + Clash DNS |
| `DOMAIN-SUFFIX` | `tiktokglobalshop.com` | TikTok Shop 官方 + Google DoH | TikTok Shop 全球电商域名 | tiktok.list / tiktok-qx.list / 四端 + Clash DNS |
| `DOMAIN-SUFFIX` | `byteicdn.com` | 字节海外 CDN + Google DoH (Akamai NS) | TikTok 国际静态资源 Akamai CDN | tiktok.list / tiktok-qx.list / 四端 + Clash DNS |
| `DOMAIN-SUFFIX` | `tik-tok.com` | TikTok 官方历史/跳转域 + Google DoH | TikTok 备用/跳转域名 | tiktok.list / tiktok-qx.list / 四端 + Clash DNS |

## 三、边界规则来源与保留依据

| 规则 | 所属分组 | 决策 | 来源 | 保留/收窄依据与已知边界 |
| :--- | :--- | :--- | :--- | :--- |
| `DOMAIN,cdn.openaimerge.com` | `openai` | 已收窄为精确主机规则 | OpenAI 官方企业防火墙白名单文档（仅列出 cdn.openaimerge.com）+ Google DoH | 原规则使用 DOMAIN-SUFFIX,openaimerge.com 覆盖整个父后缀；按最小范围原则收窄为精确 DOMAIN,cdn.openaimerge.com，避免未来其他未核实子域被扩大代理。 |
| `DOMAIN-KEYWORD,-aiplatform.googleapis.com` | `gemini` | 保留（注明为关键词子串匹配） | Google Cloud Vertex AI 区域端点命名规范（如 us-central1-aiplatform.googleapis.com） | DOMAIN-SUFFIX 仅匹配点号边界，无法覆盖带连字符的 <region>-aiplatform.googleapis.com；该条属关键词子串匹配而非精确匹配。已知理论边界：x-aiplatform.googleapis.com.evil.com 也会命中（无真实业务影响）。Clash DNS 中禁止使用 *-aiplatform.googleapis.com（Mihomo ValidAndSplitDomain 拒绝段内部分通配符），区域端点 DNS 由 rule-set:google（含 +.googleapis.com）远程继承覆盖。 |
| `DOMAIN-SUFFIX,host.livekit.cloud / turn.livekit.cloud` | `openai` | 保留（标注共享基础设施边界） | OpenAI×LiveKit Cloud 官方合作架构（ChatGPT Advanced Voice/Realtime）+ blackmatrix7 OpenAI.list + MetaCubeX openai.list | 停用 blackmatrix7 后防止 ChatGPT 实时语音信令/TURN 中继中断。注意二者为 LiveKit Cloud 共享域名，若其他海外 App 也使用 LiveKit 语音，会随 OpenAI 节点代理；不影响国内直连主流量，异常时可单独移除。 |
| `DOMAIN,default.exp-tas.com` | `copilot` | 保留（兼容基线与灰度特性） | Microsoft 官方 Visual Studio Code Network Connections 文档 + ming-box 基线 0c323cd | 用于 VS Code Experiment Service（/vscode/ab 实验特性与灰度分配），与 Copilot 特性开关相关；偏遥测/实验用途，如关闭遥测可按需单独移除。 |
| `DOMAIN,daily-cloudcode-pa.googleapis.com` | `antigravity` | 保留（官方必需生产端点） | Google Antigravity / Cloud Code / Gemini Code Assist 官方企业防火墙网络说明 | 虽含 daily 命名，但官方明确将其与 cloudcode-pa.googleapis.com、aicode.googleapis.com 并列为桌面端/CLI 登录与 Agent 通信必需的出站 HTTPS 端点；真正的测试/沙箱域（daily-cloudcode-pa.sandbox.googleapis.com、autopush-cloudcode-pa.sandbox.googleapis.com）已列入 forbidden_patterns 排除。 |

## 四、四端规则匹配正反例与边界测试结果

共执行 **57 组用例 × 4 端 = 228 次断言**（模拟各端真实规则顺序与语法映射）。

| 测试域名 | 预期 | 命中规则 | 说明 |
| :--- | :--- | :--- | :--- |
| `us-central1-aiplatform.googleapis.com` | `gemini` | `DOMAIN-KEYWORD,-aiplatform.googleapis.com` | Vertex AI 美中区域端点（经 -aiplatform.googleapis.com 关键词命中） |
| `asia-northeast1-aiplatform.googleapis.com` | `gemini` | `DOMAIN-KEYWORD,-aiplatform.googleapis.com` | Vertex AI 东京区域端点（关键词命中） |
| `europe-west4-aiplatform.googleapis.com` | `gemini` | `DOMAIN-KEYWORD,-aiplatform.googleapis.com` | Vertex AI 欧洲区域端点（关键词命中） |
| `global-aiplatform.googleapis.com` | `gemini` | `DOMAIN-KEYWORD,-aiplatform.googleapis.com` | Vertex AI global 前缀端点（关键词命中） |
| `aiplatform.googleapis.com` | `gemini` | `DOMAIN-SUFFIX,aiplatform.googleapis.com` | Vertex AI 全局端点（DOMAIN-SUFFIX 命中） |
| `cdn.openaimerge.com` | `openai` | `DOMAIN,cdn.openaimerge.com` | OpenAI 官方 CDN 子域（精确 DOMAIN） |
| `openaimerge.com` | `none_ai` | `NONE` | 收窄反例：openaimerge.com 根域不应命中 AI |
| `other.openaimerge.com` | `none_ai` | `NONE` | 收窄反例：未核实子域不应命中 AI |
| `api.openai.com` | `openai` | `DOMAIN-SUFFIX,openai.com` | OpenAI API / Codex CLI |
| `chatgpt.livekit.cloud` | `openai` | `DOMAIN-SUFFIX,chatgpt.livekit.cloud` | ChatGPT LiveKit 语音 |
| `w1.claudemcpcontent.com` | `claude` | `DOMAIN-SUFFIX,claudemcpcontent.com` | Claude Code MCP Apps 动态沙箱 |
| `claude.app` | `claude` | `DOMAIN-SUFFIX,claude.app` | Claude 应用域名 |
| `antigravity.google` | `antigravity` | `DOMAIN-SUFFIX,antigravity.google` | Google Antigravity 官网/OAuth |
| `daily-cloudcode-pa.googleapis.com` | `antigravity` | `DOMAIN,daily-cloudcode-pa.googleapis.com` | Antigravity / Cloud Code 官方生产端点 |
| `flow.google.com` | `google_creative` | `DOMAIN-SUFFIX,flow.google.com` | Google Flow（Veo / Nano Banana） |
| `aisandbox-pa.googleapis.com` | `google_creative` | `DOMAIN,aisandbox-pa.googleapis.com` | Flow / Veo 媒体生成后端 |
| `colaboratory.googleapis.com` | `google_colab` | `DOMAIN-SUFFIX,colaboratory.googleapis.com` | Colab 托管 MCP / CLI API |
| `s1.colab.googleusercontent.com` | `google_colab` | `DOMAIN-SUFFIX,colab.googleusercontent.com` | Colab 沙箱子域 |
| `copilot.cloud.microsoft` | `copilot` | `DOMAIN-SUFFIX,copilot.cloud.microsoft` | Microsoft 365 Copilot |
| `default.exp-tas.com` | `copilot` | `DOMAIN,default.exp-tas.com` | VS Code / Copilot 实验服务 |
| `openrouter.ai` | `other_ai` | `DOMAIN-SUFFIX,openrouter.ai` | OpenRouter API 网关 |
| `api.elevenlabs.io` | `other_ai` | `DOMAIN-SUFFIX,elevenlabs.io` | ElevenLabs API |
| `api.dev.runwayml.com` | `other_ai` | `DOMAIN-SUFFIX,runwayml.com` | Runway API |
| `x.replicate.delivery` | `other_ai` | `DOMAIN-SUFFIX,replicate.delivery` | Replicate 输出 CDN |
| `ai.com` | `other_ai` | `DOMAIN-SUFFIX,ai.com` | ai.com 已从 OpenAI 迁至 OtherAI |
| `deepseek.com` | `domestic_ai` | `DOMAIN-SUFFIX,deepseek.com` | DeepSeek 直连 |
| `api.deepseek.com` | `domestic_ai` | `DOMAIN-SUFFIX,deepseek.com` | DeepSeek API 直连 |
| `kimi.com` | `domestic_ai` | `DOMAIN-SUFFIX,kimi.com` | Kimi 国内版直连 |
| `moonshot.cn` | `domestic_ai` | `DOMAIN-SUFFIX,moonshot.cn` | Moonshot 国内平台直连 |
| `minimaxi.com` | `domestic_ai` | `DOMAIN-SUFFIX,minimaxi.com` | MiniMax 国内版直连 |
| `tongyi.com` | `domestic_ai` | `DOMAIN-SUFFIX,tongyi.com` | 通义国内版直连 |
| `qianwen.com` | `domestic_ai` | `DOMAIN-SUFFIX,qianwen.com` | 千问国内版直连 |
| `doubao.com` | `domestic_ai` | `DOMAIN-SUFFIX,doubao.com` | 豆包国内版直连 |
| `bigmodel.cn` | `domestic_ai` | `DOMAIN-SUFFIX,bigmodel.cn` | 智谱开放平台直连 |
| `kimi.ai` | `not_domestic_ai` | `NONE` | 反例：Kimi 国际版不命中本地国产直连 |
| `moonshot.ai` | `not_domestic_ai` | `NONE` | 反例：Moonshot 国际版不命中本地国产直连 |
| `minimax.io` | `not_domestic_ai` | `NONE` | 反例：MiniMax 国际版不命中本地国产直连 |
| `qwen.ai` | `not_domestic_ai` | `NONE` | 反例：Qwen 国际版不命中本地国产直连 |
| `www.googleapis.com` | `none_ai` | `NONE` | 反例：普通 Google API 不应命中 AI |
| `accounts.google.com` | `none_ai` | `NONE` | 反例：Google 账号域不应命中 AI |
| `storage.googleapis.com` | `none_ai` | `NONE` | 反例：通用 GCS 不应命中 AI |
| `lh3.googleusercontent.com` | `none_ai` | `NONE` | 反例：Google 头像域不应命中 AI |
| `not-colab.googleusercontent.com` | `none_ai` | `NONE` | 反例：非 Colab 沙箱子域不应命中 AI |
| `daily-cloudcode-pa.sandbox.googleapis.com` | `none_ai` | `NONE` | 反例：sandbox 测试域已排除 |
| `autopush-cloudcode-pa.sandbox.googleapis.com` | `none_ai` | `NONE` | 反例：autopush 测试域已排除 |
| `my-aiplatform.example.com` | `none_ai` | `NONE` | 反例：无关域名不应命中 AI |
| `aiplatform.example.com` | `none_ai` | `NONE` | 反例：无关域名不应命中 AI |
| `sentry.io` | `none_ai` | `NONE` | 反例：通用监控 SDK 已剔除 |
| `stripe.com` | `none_ai` | `NONE` | 反例：通用支付网关已剔除 |
| `auth0.com` | `none_ai` | `NONE` | 反例：通用认证 SaaS 已剔除 |
| `intercom.io` | `none_ai` | `NONE` | 反例：通用客服 SDK 已剔除 |
| `sora.com` | `none_ai` | `NONE` | 反例：已停运域名已移除 |
| `x-aiplatform.googleapis.com.evil.com` | `boundary_keyword_hit` | `DOMAIN-KEYWORD,-aiplatform.googleapis.com` | 已知子串边界：确认 -aiplatform.googleapis.com 为关键词匹配 |
| `shop.tiktokshop.com` | `tiktok` | `DOMAIN-SUFFIX,tiktokshop.com` | TikTok Shop 主域 |
| `tiktokglobalshop.com` | `tiktok` | `DOMAIN-SUFFIX,tiktokglobalshop.com` | TikTok Global Shop |
| `a.byteicdn.com` | `tiktok` | `DOMAIN-SUFFIX,byteicdn.com` | TikTok Akamai CDN |
| `tik-tok.com` | `tiktok` | `DOMAIN-SUFFIX,tik-tok.com` | TikTok 备用域 |

## 五、Clash 内联规则 / 远程 `.mrs` / DNS 策略最终组合效果

> 经核查 Mihomo 源码（`config/config.go`、`dns/resolver.go`、`component/trie/domain.go`）：
> 1. `dns.nameserver-policy` 为有序 Map，严格自上而下**首个命中即终止**；本轮已将显式国产 AI 与显式海外 AI DNS 区块前置到所有 `rule-set:*` **之前**。
> 2. Mihomo `ValidAndSplitDomain` 严格拒绝段内部分通配符（例如 `*-aiplatform.googleapis.com`），因此区域端点 DNS 不写入显式关键词，而是由 `rule-set:google` 远程继承覆盖。

### DNS 覆盖三态分层

- **显式覆盖（Explicit）**：海外 AI **133** 条（走 `1.1.1.1`/`8.8.8.8` DoH）、国产 AI **11** 条（走 `120.53.53.53`/`223.5.5.5` DoH），均排在 `rule-set:*` 之前。
- **远程继承覆盖（Remote-Inherited）**：Vertex AI 区域端点样本结果如下：

| 域名 | DNS 覆盖状态 | 命中条目 | 上游方向 |
| :--- | :--- | :--- | :--- |
| `us-central1-aiplatform.googleapis.com` | `remote_inherited` | `rule-set:google` | `overseas` |
| `asia-northeast1-aiplatform.googleapis.com` | `remote_inherited` | `rule-set:google` | `overseas` |
| `europe-west4-aiplatform.googleapis.com` | `remote_inherited` | `rule-set:google` | `overseas` |
| `global-aiplatform.googleapis.com` | `remote_inherited` | `rule-set:google` | `overseas` |

### `openaimerge.com` 收窄后 DNS 状态

| 域名 | DNS 覆盖状态 | 命中条目 | 上游方向 |
| :--- | :--- | :--- | :--- |
| `openaimerge.com` | `remote_inherited` | `rule-set:category-ai-!cn` | `overseas` |
| `other.openaimerge.com` | `remote_inherited` | `rule-set:category-ai-!cn` | `overseas` |

### 内联规则 vs MetaCubeX `.mrs` 远程规则集重叠（在线实证）

- **双层覆盖（内联 + 远程 `.mrs`）**：**114** 条海外 AI 域名。
- **仅靠内联显式覆盖（远程 `.mrs` 未收录，不可移除内联）**：**19** 条：

| 分组 | 域名 |
| :--- | :--- |
| `claude` | `claude.co` |
| `claude` | `anthropic.auth0.com` |
| `openai` | `openai-api.arkoselabs.com` |
| `google_colab` | `colab.google` |
| `copilot` | `default.exp-tas.com` |
| `other_ai` | `runwayml.com` |
| `other_ai` | `replicate.com` |
| `other_ai` | `replicate.delivery` |
| `other_ai` | `udio.com` |
| `other_ai` | `together.ai` |
| `other_ai` | `civitai.com` |
| `other_ai` | `ai.com` |
| `other_ai` | `cursor.so` |
| `other_ai` | `windsurf.ai` |
| `other_ai` | `stability.ai` |
| `other_ai` | `replit.com` |
| `other_ai` | `auth.meta.com` |
| `other_ai` | `accountscenter.meta.com` |
| `other_ai` | `llama.meta.com` |

- **国产 AI 域名与远程 `.mrs` 关系（均确认未被 `category-ai-!cn` 误收）**：

| 域名 | 命中的远程 `.mrs` |
| :--- | :--- |
| `deepseek.com` | `cn-domains, geolocation-cn` |
| `kimi.com` | `cn-domains, geolocation-cn` |
| `moonshot.cn` | `geolocation-cn` |
| `minimaxi.com` | `cn-domains, geolocation-cn` |
| `tongyi.com` | `cn-domains, geolocation-cn` |
| `qianwen.com` | `cn-domains, geolocation-cn` |
| `doubao.com` | `cn-domains, geolocation-cn` |
| `baichuan-ai.com` | `cn-domains, geolocation-cn` |
| `bigmodel.cn` | `geolocation-cn` |
| `zhipuai.cn` | `geolocation-cn` |
| `chatglm.cn` | `geolocation-cn` |

## 六、Quantumult X 与 Loon 本地内联 / 远程规则共存专项核查

| 核查维度 | Quantumult X（`[filter_remote]` + `[filter_local]`） | Loon（`[Rule]` + `[Remote Rule]`） |
| :--- | :--- | :--- |
| **实际优先级** | 官方文档及社区资料多描述 `[filter_local] > [filter_remote] > FINAL`；**但仓库既有真机维护经验曾标注按 `[filter_remote] > [filter_local]` 排查（待真机抓包确认）** | 官方文档明确：`[Rule]`（本地）> `[Remote Rule]`（远程）> `FINAL`；域名规则先于 `GEOIP` |
| **更新覆盖** | 远程 `update-interval=86400` 自动刷新；修改 SSOT 后若只刷新远程、不重导主配置，**本地内联块会保持旧版** | 仅刷新远程订阅时，**无法覆盖已有本地 `[Rule]` 同名条目**；必须同步更新主配置 |
| **删除后残留** | 若从 SSOT 删除域名且仅更新远程，本地内联块中旧规则仍会残留，直至重导主配置 | 若从 SSOT 删除域名且仅更新远程，**本地 `[Rule]` 旧规则会继续命中生效（高优先级残留）** |
| **远程失效/404** | 若客户端实际按 `[filter_remote] > [filter_local]` 或首载无缓存，远程 AI 404 时 **`Google.list`/`Microsoft.list`/`GitHub.list`/`China.list` 会提前拦截对应子域，不能假设本地内联必然完整兜底** | 有本地 `[Rule]` 同源规则时可继续匹配本地；但需注意**若两者版本不一致，仍以本地为准** |
| **首次加载行为** | 首次导入配置时若远程 URL 尚未合入 `main`（返回 404），对应远程列表为空，依赖本地内联块；待合入 `main` 并手动「更新远程资源」后方能完成双端同步 | 首次导入配置时即使远程 404，本地 `[Rule]` 会立即生效；待合入 `main` 后更新远程资源即可保持一致 |

**运维结论**：保留当前“同源本地 + 远程”结构期间，每次修改 `rules/ai-ssot.json` 并重新生成后，**不要仅依赖远程刷新**，应在合入 `main` 后同步重新导入主配置（或在 App 内同时更新主配置与远程资源），避免新旧规则残留冲突。

## 七、本地原有规则移除 / 清理清单

| 原规则 | 原分组 | 处置理由 |
| :--- | :--- | :--- |
| `DOMAIN-SUFFIX,sora.com` | `OpenAI` | OpenAI 已于 2026-04-26 停运 Sora 独立消费端，2026-09-24 停运 Sora API，移除过期条目 |
| `DOMAIN-SUFFIX,ai.com` | `OpenAI` | 2026-02 由 Crypto.com CEO 收购并独立运营 AI Agent 平台，迁移至 OtherAI 组 |
| `DOMAIN-SUFFIX,api.anthropic.com` | `Claude` | 被 DOMAIN-SUFFIX,anthropic.com 完全覆盖，消除冗余 |
| `DOMAIN-SUFFIX,auth0.openai.com` | `OpenAI` | 被 DOMAIN-SUFFIX,openai.com 完全覆盖，消除冗余 |
| `DOMAIN-SUFFIX,individual.githubcopilot.com` | `Copilot` | 被 DOMAIN-SUFFIX,githubcopilot.com 完全覆盖，消除冗余 |
| `DOMAIN-SUFFIX,business.githubcopilot.com` | `Copilot` | 被 DOMAIN-SUFFIX,githubcopilot.com 完全覆盖，消除冗余 |
| `DOMAIN-SUFFIX,grok.x.ai` | `OtherAI` | 被 DOMAIN-SUFFIX,x.ai 完全覆盖，消除冗余 |
| `DOMAIN,cdn.usefathom.com` | `Claude` | 通用第三方隐私分析脚本域名，并非 Claude 核心通信所必需，停用以避免误分流其他站点 |
| `DOMAIN-KEYWORD,generativelanguage` | `Gemini` | 宽泛关键词，已由精确 DOMAIN-SUFFIX,generativelanguage.googleapis.com 覆盖 |

## 八、`blackmatrix7` 旧 AI 远程列表完整展开与差异（共 48 条）

> QX 与 Loon 原引用的 `blackmatrix7/ios_rule_script` AI 列表均停更于 `2025-06-06`。完成自有 SSOT 全覆盖后已注释停用，避免通用 SDK/支付/整段 Vultr ASN 误分流。

### `Claude.list`（3 条）

| 规则 | 处置 | 理由 |
| :--- | :--- | :--- |
| `DOMAIN,cdn.usefathom.com` | 移除 | 通用第三方统计分析 CDN，非 Claude 核心必需 |
| `DOMAIN-SUFFIX,anthropic.com` | 保留（自托管） | 已由 SSOT claude 组托管 |
| `DOMAIN-SUFFIX,claude.ai` | 保留（自托管） | 已由 SSOT claude 组托管 |

### `BardAI.list`（10 条）

| 规则 | 处置 | 理由 |
| :--- | :--- | :--- |
| `DOMAIN,ai.google.dev` | 迁入（升级为 SUFFIX） | 已迁入 SSOT gemini 组 |
| `DOMAIN,alkalimakersuite-pa.clients6.google.com` | 迁入（自托管） | 已迁入 SSOT gemini 组 |
| `DOMAIN,generativelanguage.googleapis.com` | 保留（已为 SUFFIX） | 已由 SSOT gemini 组托管 |
| `DOMAIN,makersuite.google.com` | 保留（已为 SUFFIX） | 已由 SSOT gemini 组托管 |
| `DOMAIN-SUFFIX,bard.google.com` | 保留（自托管） | 已由 SSOT gemini 组托管 |
| `DOMAIN-SUFFIX,deepmind.com` | 保留（自托管） | 已由 SSOT gemini 组托管 |
| `DOMAIN-SUFFIX,deepmind.google` | 保留（自托管） | 已由 SSOT gemini 组托管 |
| `DOMAIN-SUFFIX,gemini.google.com` | 保留（自托管） | 已由 SSOT gemini 组托管 |
| `DOMAIN-SUFFIX,generativeai.google` | 迁入（自托管） | 已迁入 SSOT gemini 组 |
| `DOMAIN-SUFFIX,proactivebackend-pa.googleapis.com` | 保留（已为 DOMAIN） | 已由 SSOT gemini 组托管（精确域名足够） |

### `OpenAI.list`（35 条）

| 规则 | 处置 | 理由 |
| :--- | :--- | :--- |
| `DOMAIN,browser-intake-datadoghq.com` | 移除 | 通用 Datadog 监控上报，国内/海外大量站点共用 |
| `DOMAIN,chat.openai.com.cdn.cloudflare.net` | 保留（自托管） | 已由 SSOT openai 组托管 |
| `DOMAIN,openai-api.arkoselabs.com` | 保留（自托管） | 已由 SSOT openai 组托管 |
| `DOMAIN,openaicom-api-bdcpf8c6d2e9atf6.z01.azurefd.net` | 保留（自托管） | 已由 SSOT openai 组托管 |
| `DOMAIN,openaicomproductionae4b.blob.core.windows.net` | 保留（自托管） | 已由 SSOT openai 组托管 |
| `DOMAIN,production-openaicom-storage.azureedge.net` | 保留（自托管） | 已由 SSOT openai 组托管 |
| `DOMAIN,static.cloudflareinsights.com` | 移除 | 通用 Cloudflare Web Analytics 脚本，误分流面极大 |
| `DOMAIN-SUFFIX,ai.com` | 迁移至 OtherAI | 2026-02 已售予 Crypto.com CEO 独立运营 |
| `DOMAIN-SUFFIX,algolia.net` | 移除 | 通用搜索 SaaS SDK，大量网站共用 |
| `DOMAIN-SUFFIX,api.statsig.com` | 移除 | 通用实验平台 SDK；已用第一方 oaistatsig.com 替代 |
| `DOMAIN-SUFFIX,auth0.com` | 移除 | 通用身份认证 SaaS，误伤面极大（仅保留 anthropic.auth0.com） |
| `DOMAIN-SUFFIX,chatgpt.com` | 保留（自托管） | 已由 SSOT openai 组托管 |
| `DOMAIN-SUFFIX,chatgpt.livekit.cloud` | 迁入（自托管） | ChatGPT 语音通话 LiveKit 服务域 |
| `DOMAIN-SUFFIX,client-api.arkoselabs.com` | 移除 | 通用验证码平台 SDK（仅保留 openai-api.arkoselabs.com） |
| `DOMAIN-SUFFIX,events.statsigapi.net` | 移除 | 通用 Statsig 遥测域名（国内/海外大量 APP 共用） |
| `DOMAIN-SUFFIX,featuregates.org` | 移除 | 通用 Statsig 特性开关域名 |
| `DOMAIN-SUFFIX,host.livekit.cloud` | 迁入（自托管） | LiveKit 托管信令域（保留语音功能完整性） |
| `DOMAIN-SUFFIX,identrust.com` | 移除 | 通用 CA 证书吊销/OCSP 域名，不应绑死 OpenAI 策略组 |
| `DOMAIN-SUFFIX,intercom.io` | 移除 | 通用客服 SaaS SDK |
| `DOMAIN-SUFFIX,intercomcdn.com` | 移除 | 通用客服 SaaS 静态资源 |
| `DOMAIN-SUFFIX,launchdarkly.com` | 移除 | 通用特性开关 SaaS |
| `DOMAIN-SUFFIX,oaistatic.com` | 保留（自托管） | 已由 SSOT openai 组托管 |
| `DOMAIN-SUFFIX,oaiusercontent.com` | 保留（自托管） | 已由 SSOT openai 组托管 |
| `DOMAIN-SUFFIX,observeit.net` | 移除 | 通用审计/监控第三方域名 |
| `DOMAIN-SUFFIX,openai.com` | 保留（自托管） | 已由 SSOT openai 组托管 |
| `DOMAIN-SUFFIX,openaiapi-site.azureedge.net` | 保留（自托管） | 已由 SSOT openai 组托管 |
| `DOMAIN-SUFFIX,openaicom.imgix.net` | 迁入（升级为 DOMAIN） | OpenAI 专属 Imgix 图片子域 |
| `DOMAIN-SUFFIX,segment.io` | 移除 | 通用数据埋点 SaaS SDK |
| `DOMAIN-SUFFIX,sentry.io` | 移除 | 通用错误监控 SDK，大量国内外 App 共用 |
| `DOMAIN-SUFFIX,stripe.com` | 移除 | 通用国际支付网关，不应强绑 OpenAI 节点 |
| `DOMAIN-SUFFIX,turn.livekit.cloud` | 迁入（自托管） | LiveKit TURN 语音中继域（保留语音功能完整性） |
| `DOMAIN-KEYWORD,openai` | 移除 | 宽泛关键词，易误匹配含 openai 字样的第三方/国内域 |
| `IP-CIDR,24.199.123.28/32` | 移除 | DigitalOcean 临时单机 IP（bm7 停更于 2025-06），已过时 |
| `IP-CIDR,64.23.132.171/32` | 移除 | DigitalOcean 临时单机 IP（bm7 停更于 2025-06），已过时 |
| `IP-ASN,20473` | 移除 | AS20473 为整个 Vultr 云厂商 ASN，会劫持全球 Vultr VPS 流量 |

## 九、三层验收状态（明确区分）

| 验收层级 | 状态 | 说明 |
| :--- | :--- | :--- |
| 1. 静态语法、正反例与 DNS 一致性校验 | ✅ 已通过 | 由 `generate_ai_rules.py --check` 与 `validate_rules.py` 实跑验证 |
| 2. Mihomo 官方内核加载与分支远程 HTTP 校验 | ⏳ 待推送测试分支触发 CI（或本机安装 Mihomo 复跑） | 已写入 `.github/workflows/ci.yml`（使用脱敏占位节点，无真实订阅） |
| 3. 客户端真机加载与真实业务访问验证 | ⏳ 待真机验证 | 尚未在 QX / Shadowrocket / Loon / Clash Mi / Clash Verge 实机导入或登录真实账号 |

### 待真机逐项验收清单

1. ChatGPT Web / Desktop / Codex CLI / OpenAI API 登录、对话、图片上传、实时语音（LiveKit）。
2. Claude Web / Claude Code / Anthropic API / MCP Apps 动态 iframe 渲染（`*.claudemcpcontent.com`）。
3. Gemini Web / Google AI Studio / Gemini API / Vertex AI 区域端点。
4. Google Antigravity IDE / AGY CLI / Agent 通信（含 `daily-cloudcode-pa.googleapis.com`）。
5. Google Flow / Veo / Nano Banana / Labs 创作与媒体生成。
6. Google Colab 网页端、Colab MCP、Colab CLI 运行时创建与输出预览。
7. GitHub Copilot 代码补全、Chat 及附件上传。
8. OpenRouter / Perplexity / ElevenLabs（含 WSS）/ Runway / Replicate（含媒体输出）。
9. DeepSeek / Kimi / 通义千问 / MiniMax / 豆包 / 智谱 国内直连速度与 DNS 解析。
10. TikTok 浏览、直播与 TikTok Shop 链接加载；交易所与微信直连无回归。
11. 实机验证 QX 中 `[filter_remote]` 与 `[filter_local]` 的实际命中顺序（可在本地临时放一条测试规则验证）。
12. 推送 `main` 后在 QX 与 Loon 中同步重新导入主配置并更新远程订阅，确认 6 个 `rules/*/ai-*.list` 拉取正常。
