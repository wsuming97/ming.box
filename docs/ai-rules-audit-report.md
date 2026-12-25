# ming-box 统一 AI 规则源（SSOT）实施与验收审计报告

- **基线提交**：`0c323cd`（本地保护分支 `backup/pre-ai-ssot` 与 `main` 均保留在 `0c323cd`）
- **单一规则源**：[ai-ssot.json](file:///C:/Users/suming/.newmax/workspace/xiangfa/ming-box/rules/ai-ssot.json)
- **确定性生成器**：[generate_ai_rules.py](file:///C:/Users/suming/.newmax/workspace/xiangfa/ming-box/scripts/generate_ai_rules.py)
- **自动化校验脚本**：[validate_rules.py](file:///C:/Users/suming/.newmax/workspace/xiangfa/ming-box/scripts/validate_rules.py)
- **静态验收结果**：✅ 全部通过（0 错误）

## 一、四端改动统计

| 客户端配置 | 基线本地 AI 规则 | 新本地 AI 规则 | 海外 AI | 国产 AI 直连 | 远程 AI 列表变更 | TikTok 补充 | MITM / 交易所 / 策略组 |
| :--- | ---: | ---: | ---: | ---: | :--- | ---: | :--- |
| `quantumultx-ai.conf` | 78 | 147 | 136 | 11 | 停用 bm7 旧 3 条；启用自托管 6 条 | 18 → 22 | 零变更 |
| `loon-ai.conf` | 78 | 147 | 136 | 11 | 停用 bm7 旧 3 条；启用自托管 6 条 | 18 → 22 | 零变更（hostname 为空） |
| `shadowrocket-ai.conf` | 79 | 147 | 136 | 11 | 原无 bm7 远程 AI；保持纯本地轻量 | 18 → 22 | 零变更 |
| `clash-ai.yaml` | 77 | 147 | 136 | 11 | 保留 MetaCubeX `.mrs`；同步 DNS 策略 | 18 → 22 | 零变更 |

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
| `gemini` | `DOMAIN-KEYWORD` | `-aiplatform.googleapis.com` | `added` | Vertex AI / Gemini API | Google Cloud Vertex AI 区域端点命名规范 | 精确匹配 us-central1-aiplatform.googleapis.com 等区域端点（不与全局域重叠） | QX/SR/Loon/Clash | 高 |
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
| `antigravity` | `DOMAIN` | `daily-cloudcode-pa.googleapis.com` | `added` | Antigravity / Cloud Code | Google Antigravity 官方防火墙说明 + Google DoH | Antigravity 常用生产后端 API（不含 sandbox/autopush） | QX/SR/Loon/Clash | 高 |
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
| `openai` | `DOMAIN-SUFFIX` | `openaimerge.com` | `added` | OpenAI / ChatGPT | MetaCubeX openai.list + Google DoH (cdn.openaimerge.com) | OpenAI 静态/合并资源域名（覆盖 cdn.openaimerge.com） | QX/SR/Loon/Clash | 中 |
| `openai` | `DOMAIN-SUFFIX` | `chatgpt.livekit.cloud` | `migrated_bm7` | ChatGPT 实时语音 | blackmatrix7 OpenAI.list 迁移 + MetaCubeX openai.list + Google DoH | ChatGPT LiveKit 语音通话 WebRTC/WSS 服务域 | QX/SR/Loon/Clash | 高 |
| `openai` | `DOMAIN-SUFFIX` | `host.livekit.cloud` | `migrated_bm7` | ChatGPT 实时语音 | blackmatrix7 OpenAI.list 迁移 + MetaCubeX openai.list + Google DoH | LiveKit 托管信令域名（停用 bm7 前迁移保留语音功能） | QX/SR/Loon/Clash | 中 |
| `openai` | `DOMAIN-SUFFIX` | `turn.livekit.cloud` | `migrated_bm7` | ChatGPT 实时语音 | blackmatrix7 OpenAI.list 迁移 + MetaCubeX openai.list + Google DoH | LiveKit TURN 中继域名（保障实时语音连通） | QX/SR/Loon/Clash | 中 |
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

## 三、本地原有规则移除 / 清理清单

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

## 四、`blackmatrix7` 旧 AI 远程列表完整展开与差异（共 48 条）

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

## 五、潜在误伤与防护边界

- **已规避的高风险项**：未引入 `sentry.io`、`stripe.com`、`auth0.com`、`intercom.io`、`datadoghq.com`、`statsigapi.net`、`featuregates.org`、`segment.io`、`algolia.net`、`launchdarkly.com`、`identrust.com`、`challenges.cloudflare.com`、`hcaptcha.com`、`workos.com`、`cdn.usefathom.com`、`IP-ASN,20473`（Vultr 全段）、`HOST-KEYWORD,openai`、`DOMAIN-KEYWORD,generativelanguage`、`host-keyword,antigravity` 及测试环境 `sandbox`/`autopush`/`copilot-stg`。
- **需关注的低概率边界**：
  1. `host.livekit.cloud` / `turn.livekit.cloud` 为 LiveKit 托管域；若其它海外 App 也使用 LiveKit 语音，会随 OpenAI 节点代理（不影响国内直连主流量，可在发现异常时回退）。
  2. `-aiplatform.googleapis.com` 关键词仅匹配包含 `-aiplatform.googleapis.com` 的 Vertex AI 区域端点，不会匹配普通 Google API。
  3. `default.exp-tas.com`（原基线保留）为 VS Code 实验分流服务；如非 Copilot 强依赖，未来可按真机抓包决定是否下线。
  4. **推送前提醒**：QX 与 Loon `[filter_remote]`/`[Remote Rule]` 引用了 `raw.githubusercontent.com/wsuming97/ming.box/main/rules/...`；在用户确认合并并推送至 `main` 之前，这两个 App 拉取新远程 URL 会返回 404，此时由四端已注入的本地内联块完全兜底。

## 六、三层验收状态（明确区分）

| 验收层级 | 状态 | 说明 |
| :--- | :--- | :--- |
| 1. 静态语法与一致性校验 | ✅ 已通过 | 由 `scripts/generate_ai_rules.py --check` 与 `scripts/validate_rules.py` 实跑验证 |
| 2. 客户端实际加载校验 | ⏳ 待真机验证 | 尚未在 Quantumult X / Shadowrocket / Loon / Clash Mi / Clash Verge 实机导入加载 |
| 3. 真实业务访问验证 | ⏳ 待真机验证 | 尚未登录真实账号执行端到端业务请求（不代用户进行账号授权） |

### 待真机逐项验收清单

1. ChatGPT Web / Desktop / Codex CLI / OpenAI API 登录、对话、图片上传、实时语音（LiveKit）。
2. Claude Web / Claude Code / Anthropic API / MCP Apps 动态 iframe 渲染（`*.claudemcpcontent.com`）。
3. Gemini Web / Google AI Studio / Gemini API / Vertex AI 区域端点。
4. Google Antigravity IDE / AGY CLI / Agent 通信。
5. Google Flow / Veo / Nano Banana / Labs 创作与媒体生成。
6. Google Colab 网页端、Colab MCP、Colab CLI 运行时创建与输出预览。
7. GitHub Copilot 代码补全、Chat 及附件上传。
8. OpenRouter / Perplexity / ElevenLabs（含 WSS）/ Runway / Replicate（含媒体输出）。
9. DeepSeek / Kimi / 通义千问 / MiniMax / 豆包 / 智谱 国内直连速度与 DNS 解析。
10. TikTok 浏览、直播与 TikTok Shop 链接加载；交易所与微信直连无回归。
11. 推送 `main` 后在 QX 与 Loon 中更新远程订阅，确认 6 个 `rules/*/ai-*.list` 拉取正常。
