# PromptForge AI 🔨

<!-- mcp-name: io.github.lis022892-dot/promptforge -->

[English](README.md) | **中文版** | [日本語版](README.ja.md)

**本地优先的 AI 视频工具箱：分镜生成器、角色定妆表、Agent Skill 安全体检、MCP 服务器——外加可选的多家大模型增强（Grok、OpenAI、Claude、Gemini、DeepSeek、OpenRouter，或任意 OpenAI 兼容接口）。**
没有 API key 也能全程离线工作；填上任意一家厂商的 key，同一套分镜会被该厂商的模型增强。纯 Python 标准库，零依赖，两种模式都是。

把一句话想法，变成能直接喂给 AI 视频工具的分镜表；把角色定妆锁死不串样；顺手还能给 Agent Skill 做带评分的安全体检。

![CI](https://github.com/lis022892-dot/promptforge-ai/actions/workflows/ci.yml/badge.svg)
[![PyPI](https://img.shields.io/pypi/v/promptforge-video)](https://pypi.org/project/promptforge-video/)
[![Python](https://img.shields.io/pypi/pyversions/promptforge-video)](https://pypi.org/project/promptforge-video/)
[![lis022892-dot/promptforge-ai MCP server](https://glama.ai/mcp/servers/lis022892-dot/promptforge-ai/badges/score.svg)](https://glama.ai/mcp/servers/lis022892-dot/promptforge-ai)

> **Forge 系列** —— 分镜做完之后，用 [ClipForge](https://github.com/lis022892-dot/clipforge) 把长视频切片。

## Auto：一句话进，生产包出

**一句话进去。一套可直接开拍、经机器逐项校验的生产包出来。零依赖。**

```bash
pip install promptforge-video
promptforge auto "a boy rides a bicycle carrying a girl along the sea in Japan"
```

`auto` 把一句话变成 `./promptforge-package/` 里的一套完整生产包：

- **分镜表**：带 @C01 身份锁、首尾状态链、50% 动作切点和 SNAP 快照链
- **跨接缝不失效的锁定（v1.5）** —— 标志性道具 @P01 带结构化状态链（位置/持有者/状态：静置 → 拿起 → 放回；道具全程不动时用 `--prop-fixed`），`asset_refs` 由校验器检查的同一条规则推导（镜头再也不可能点名一个它没引用的素材），动作签名的发力顺序可选（`--force-sequence ground|wrist|breath|hips|custom`），续写（`--from-board`）逐字继承角色锁、灯光清单、道具链和签名——并把上一段的尾帧点名为参考图
- **舞蹈题材（v1.5）** —— `--genre dance --dance-style ballet|classical|kpop|latin`：编舞按八拍小节计数，每个切点落在音乐重音上，髋部主导的舞蹈签名、服装运动描述、力学护栏（四肢完整、五指齐全、不反足、不漂浮）
- **逐镜生成提示词**：每条都经自动 lint→修复循环校验到 **18/18**——五段式结构加合成师式镜头卡的灯光/缺陷清单、表情纪律（面部平静、不满屏咧嘴笑）、生动度层（呼吸、眼神光、次级运动、六字段动作签名），并在情绪峰值镜上给一镜**精美特写**
- **模型方言适配**（Seedance / Kling / Veo / Sora，`--model`）：时长按能力卡吸附、Seedance 参考图角色、Kling 的 2500 字符紧凑形态、模型需要独立负面提示词时生成独立文件
- **剪辑契约即数据**（`edit-decisions.json`）：高潮后 0.3–0.5s 切、接缝分档、J/L 声桥、两遍响度到 −14 LUFS、按题材氛围选调色（清新题材保持中性 6500K——不偏黄）
- **音频方案**（对白镜生成带年轻声线的原生同步语音）、**QC 清单**（四级结论）、预览 + 1200×630 分享卡，以及一份记录每个分数和每个已知限制的 **MANIFEST**
- **`--style anime`** 把整包切换到动漫工艺：赛璐璐上色、干净线条、两段硬阴影、动漫眼高光
- **`promptforge voice-direct`** 把一句对白（情绪弧线、重音词、停顿、语速）导演成可直接进提示词的声线规格加 Chatterbox 参数——导演过的台词不再平；**`promptforge voice-qc`** 测量生成的多个 take（音高变化半音数、停顿、语速，纯标准库 WAV 分析）并排序，方便多 take 选优
- **叙事节拍层（v1.7）**：每份分镜自带一条**故事脊柱**——一句能复述的故事、一种形状（spine / story_circle / 氛围片用 kishotenketsu / single_reversal）、want / need / obstacle（或 reframe）/ stakes / turn、首尾镜像画面对和钩子契约——外加逐镜**节拍角色**，带 McKee 价值电荷（+|-|0）、因果连接（therefore/but/and_then）、信息缺口、铺垫/回收引用和微奖励时刻。五条确定性规则（**N1–N5**：脊柱完整性、40–75% 处单转折带价值翻转、死镜+镜像检查、钩子门、因果与回收纪律）在 18 项提示词 lint 旁给故事打 0–100 分；Error 级发现在 MANIFEST 里拦截 auto 交付。生成倒着走（先定尾帧画面+转折），两段 15 秒短片在 Gap 处切分（第一段打开、第二段闭合），SNAP 链跨接缝携带 value_charge / want_progress / open_loop。用 **`promptforge narrative-check`** 或 MCP **`narrative_check`** 检查任意分镜
- **配音生产护栏（v1.6.2）**：**`promptforge voice-ref-qc`** 在克隆前给声音克隆参考 WAV 打分（静音、削波、SNR 估计、最佳 3–15 秒窗口），给出 ready/fixable/unusable 结论；每句导演过的台词都带结构化**声线设计规格**（年龄段、音高范围、口音、情绪弧线）并按引擎渲染（`voice-direct --design`）；**引擎授权注册表**（`promptforge voice-engines`）拦截非商用权重（CC-BY-NC、AGPL）用于付费项目并点名合规替代；MCP **`dub_plan`** 把译制台词拟合进原始时间窗，带语速结论和 QC 门禁
- **生产层（v1.8）**：拍摄本身有了护栏。**后端注册表**（`promptforge backends`）声明每个生成/渲染后端的能力、方言绑定和规划成本模型（每个价格都标注依据；项目可覆盖）。**成本守卫**（`promptforge budget`）逐镜估算分镜成本，带 1.3 倍重抽缓冲和低–高区间，再按项目上限执行 估算→预留→对账，带单次审批阈值（默认 $0.50）和预留保留金——超阈值或超上限的动作会被拒绝并给出可读原因，JSON 台账最后产出一行可发布的成本行。**流水线预设**（`promptforge pipeline`）以数据形式交付五条生产流（AI 短片、免费素材纪实片、经 ClipForge 的长视频切片、播客拆段、本地化+重配音），带逐阶段产物契约、人工门禁、评审焦点和过关标准；`pipeline validate` 先验计划再花钱。**素材授权台账**（`promptforge assets`）为每件素材记录提供方/授权/原始链接/用途，缺授权证据时拦截发布。**分段检查点**（`promptforge checkpoint`）按段记录状态和产物 SHA-256，失败镜头只重跑自己——只有未完成或校验和过期的段会重跑，每段最多 3 次。MCP：`estimate_budget`、`list_backends`、`pipeline_info`、`check_assets`、`resume_plan`。方法借鉴 OpenMontage 的预算治理/流水线/检查点纪律（AGPL-3.0——只学方法、未复制代码）
- **技法库 + 干跑门（v1.9）**：六条来自真实制作的**案例库案例**（`promptforge cases list|show`）带结构化技法（相机 / 灯光 / 构图 / 运动 / 护栏 / 后期）加实测证据；`--reference milk-wave-slow-motion`（或自由文本）把案例注入 `storyboard` / `cinematic` / `shotcard` / `auto`。**编译干跑**（`promptforge dry-run`、`auto --dry-run-gate`）把全部校验器跑成一道门——方言限制、18 项 lint、静态词禁令、连续性契约、N1–N5、必填字段、素材台账、孤儿字幕——任一错误即在花钱前拦截生成，被拦截的 auto 包不写镜头提示词。素材升级为类型化**注册表**（`assets register`、`assets check-refs`）：`@ID` 引用对照注册表解析，未登记的引用是硬错误。`preview --grid 6|9` 渲染可打印的宫格页，带逐格审核徽标；分镜/清单/台账带 `_meta` 追溯戳（阶段、导演审核轮次 ≤2、批准位）。MCP：`list_cases`、`get_case`、`dry_run_check`。方法借鉴 LuoJiangYong/muse-video-skill（MIT——只学结构、实现自研；案例写自我们自己的制作）。护栏本身每季度复判去留：见[机制退役审查](docs/mechanism-retirement-review.md)
- **`promptforge learn`** 汇总历次生产包的修复记录和薄弱点，给出生成器改进建议——工具会复盘自己的工作

确定性、全离线：同一句话永远产出逐字节相同的文件。真实的真人版+动漫版生产包见 [examples/auto-example/](examples/auto-example/)。

## 演示

**[▶ 在浏览器里试 PromptForge Studio](https://lis022892-dot.github.io/promptforge-studio/)** —— PromptForge 的提示词润色半边做成了免费网页工具：选赛道、选目标模型（Seedance / Kling / Veo / Sora），输入一句粗糙想法，输出可直接拍的五段式提示词，附 18 项前后对照检查表。全程在浏览器本地运行，无 key、不上传。

**[▶ 演示视频（52 秒，1280×720）](https://github.com/lis022892-dot/promptforge-ai/blob/main/docs/demo/promptforge-demo.mp4)** —— 真实运行实录，全程离线、无 key、无模拟数据。视频里每一行输出都是工具在真实运行中打印的：

| 时间 | 发生了什么 |
|---|---|
| 0:04 | `promptforge storyboard "a lone swordsman in the rain at night…"` → 一份 5 镜分镜，带节拍、运镜、逐镜提示词和台词 |
| 0:17 | `promptforge cinematic … --genre epic --camera imax --self-check` → 一条五段式电影级提示词（IMAX + Panavision 锚定、瑕疵细节、呼吸感手持、留白结尾），自检 **10/10** |
| 0:30 | `promptforge lint-prompt` → 朴素提示词 `"epic cinematic 4K video of a swordsman"` 得 **0/10**；生成的电影感提示词得 **10/10** |
| 0:42 | `promptforge storyboard … --provider auto` → 没设 key，于是回退到本地生成并给出明确提示；设上任意一家厂商的 key（第 4 步列了清单）即可改为增强模式 |

视频文件也在本仓库：[`docs/demo/promptforge-demo.mp4`](docs/demo/promptforge-demo.mp4)。

## 用 PromptForge 拍出的片子

真实成片：一句话进去，分镜和逐镜提示词出来，生成、剪辑、验收全走 Forge 流水线。完整案例库（可播放片段 + 一键试同款提示词）：**[PromptForge Studio 案例库](https://lis022892-dot.github.io/promptforge-studio/#showcase)**。

| 片子 | 一句话想法 | 实测证据 |
|---|---|---|
| 黄昏海边骑行（20 秒） | 男孩骑车载女孩沿海骑行，咖啡桌边两只手差一点碰到 | 两段以 50% 动作切点拼接，切点偏差 **0 帧**，−14.24 LUFS / TP −1.48 |
| 西藏女孩纪录片（15 秒竖屏） | 观察式纪录片：西藏田野录音师，@C01 身份锁 | 转头、低头、手过脸全程同一张脸；切点偏差 **0 帧**，−13.92 LUFS |
| 海边骑行·动漫版（17.9 秒） | 动漫男孩骑车载女孩沿日本海边骑行，夏日 | 自行车机械逐帧核对正确，结尾精美特写，1920×1080 |

每个案例都附提示词原文、剪辑决策表和 QC 数字——就是 `promptforge auto` 会为你的想法写出的同一套文件。

## 与 Grok 一起构建

PromptForge 天生为**与 Grok 配合**而造：本地生成器产出确定性的分镜骨架（节拍、运镜、时间戳、平台预设），可选的 **Grok provider** 把骨架发给 [xAI API](https://docs.x.ai) 上的 Grok 模型，重写每一镜的画面提示词和英文台词——提示词更丰富、更具体，结构不变。

- **API**：xAI 的 OpenAI 兼容 API，base URL `https://api.x.ai/v1`，端点 `/chat/completions`，只用标准库的 `urllib` 调用。
- **模型**：默认 `grok-4.7`（xAI 官方文档中的旗舰 Grok 模型）。可用 `--model` 或 `PROMPTFORGE_GROK_MODEL` 环境变量覆盖。
- **key 处理**：key 只从 `XAI_API_KEY` 环境变量读取。绝不硬编码、绝不写文件、绝不打印。
- **离线回退**：没 key、或 API 任何报错 → 你拿到本地离线分镜，外加 stderr 上的一句明确提示。什么都不会坏。

```bash
# 1) 在 https://console.x.ai 拿 key 并导出（绝不提交进仓库）
export XAI_API_KEY="xai-..."        # PowerShell: $env:XAI_API_KEY = "xai-..."

# 2) 用 Grok 增强一份分镜
promptforge storyboard "a funny cat chef" --provider grok
promptforge storyboard "一只小羊在海边看日落的治愈日常" --provider grok --model grok-4.7 --format json

# 3) 没设 key？照样能跑——本地生成，带回退提示
promptforge storyboard "a funny cat chef" --provider grok
```

MCP 工具接受同样的选项：给 `make_storyboard` 或 `storyboard_srt` 传 `"provider": "grok"`（可选 `"model"`），并在 MCP 服务器的环境里设好 `XAI_API_KEY`。

## 多家厂商支持

Grok 是主打 provider（见上文），但同一层增强还能对接另外六家厂商——每家都按该厂商官方文档实现，依然只用 `urllib`：

| 厂商（`--provider`） | key 环境变量 | 默认模型 | 协议格式 | 拿 key |
|---|---|---|---|---|
| `grok` | `XAI_API_KEY` | `grok-4.7` | xAI，OpenAI 兼容（`https://api.x.ai/v1`） | [console.x.ai](https://console.x.ai) |
| `openai` | `OPENAI_API_KEY` | `gpt-6.2-astra` | OpenAI Chat Completions | [platform.openai.com/api-keys](https://platform.openai.com/api-keys) |
| `claude` | `ANTHROPIC_API_KEY` | `claude-opus-5-5` | Anthropic Messages API（原生格式） | [console.anthropic.com](https://console.anthropic.com/settings/keys) |
| `gemini` | `GEMINI_API_KEY`（或 `GOOGLE_API_KEY`） | `gemini-4-carbon` | Gemini `generateContent`（原生格式） | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) |
| `deepseek` | `DEEPSEEK_API_KEY` | `deepseek-chat` | OpenAI 兼容 | [platform.deepseek.com](https://platform.deepseek.com/api_keys) |
| `openrouter` | `OPENROUTER_API_KEY` | `openai/gpt-4o` | OpenAI 兼容（一个 key 多个模型） | [openrouter.ai/keys](https://openrouter.ai/keys) |
| `custom` | `PROMPTFORGE_CUSTOM_API_KEY` | ——（需自设，见下） | 任意 OpenAI 兼容接口 | 你自己的接口 |

```bash
# 用你手上有的任意一家 key
export ANTHROPIC_API_KEY="sk-ant-..."
promptforge storyboard "a funny cat chef" --provider claude

# 或者让 PromptForge 自己选：按固定优先级用找到的第一个 key：
#   grok → openai → claude → gemini → deepseek → openrouter → custom
promptforge storyboard "a funny cat chef" --provider auto

# 任意 OpenAI 兼容接口（本地服务器、网关、其他厂商）：
export PROMPTFORGE_CUSTOM_BASE_URL="https://llm.example.com/v1"
export PROMPTFORGE_CUSTOM_API_KEY="..."          # 接口不需要 key 时可省略
export PROMPTFORGE_CUSTOM_MODEL="my-model"       # 或用 --model 传
promptforge storyboard "a funny cat chef" --provider custom
```

对**每一家**厂商都成立的规矩：

- **模型选择**：`--model` 优先，其次 `PROMPTFORGE_<厂商>_MODEL`（如 `PROMPTFORGE_OPENAI_MODEL`），最后才是上表默认值。
- **key 只读环境变量**：绝不硬编码、绝不写文件、绝不打印——报错信息在到达你之前会先把 key 打码。
- **自动回退**：没 key、网络/HTTP 出错、或回复不可用 → 本地离线分镜 + stderr 明确提示。本地骨架（节拍、运镜、时间戳）永远不会被厂商改动；模型只重写提示词、台词和配乐方向。
- **MCP**：`make_storyboard` 和 `storyboard_srt` 同样接受 `provider` / `model` 参数，包括 `"auto"`。

> 如实说明：各厂商客户端由模拟网络的单元测试覆盖（请求构造、Claude/Gemini 原生格式解析、回退、key 不泄漏断言）。测试套件不会发起任何真实付费 API 调用。

## 为什么是现在（2026 年 12 月）

2026 年 12 月的 GitHub Trending 被三件事主导：

1. **Agent Skills** —— 可复用的 `SKILL.md` 包成了编程智能体的新扩展格式。
2. **MCP 服务器** —— 一套协议，让 Claude Code、Cursor、Gemini CLI 和 Copilot 都能调用同一批工具。
3. **AI 短视频工具** —— 本地优先的视频创作工具是爆款赛道。

PromptForge 正好站在这个交叉点上——而且和大多数同类不同，它**全程离线、零依赖**，你可以在信任它之前读完每一行代码。

## 功能

- 🎬 **分镜生成器** —— 一句话想法 → 带画面提示词、负面提示词、运镜、时间戳、配乐方向和每镜英文台词的分镜表。
  - **32 种题材**，中英双语识别（EN / 中文）：healing 治愈 · comedy 搞笑 · epic 史诗 · romance 爱情 · product 产品广告 · education 教程科普 · travel 旅行 · horror 恐怖 · kids 儿童 · tech 科技 · noir 黑色电影 · cyberpunk 赛博朋克 · documentary 纪录片 · food 美食 · sports 运动 · dance 舞蹈 · history 历史科普 · drama 剧情短剧 · pets 萌宠 · asmr 解压 · beauty 美妆穿搭 · wuxia 武侠古装 · fitness 健身 · knowledge 知识口播 · mystery 悬疑推理 · scifi 科幻 · home 家居装修 · cars 汽车 · music 音乐MV · nature 自然风光 · workplace 职场 · gaming 游戏（v1.8 新增后十六种，按创作者需求证据选取；识别按关键词命中数计分，具体题材优先于泛题材）
  - **平台预设**：`short` / `douyin` / `tiktok`（9:16）、`youtube` / `bilibili`（16:9）、`square`（1:1），各带制作说明
  - **10 个故事节拍**：Hook → Setup → Build → Turn → Escalation → Detail → Reaction → Payoff → Callback → Button
  - **素材编号（v1.1）**：每块分镜统一编号——`C01` 角色、`S01` 场景、`P01` 道具——每拍标注它用到的编号
  - **动作连续性（v1.1）**：每拍带**动作切点**（动作名、50% 进度、下一拍视角、续接点）和**首尾状态链**——第 n+1 拍的 `start_state` 与第 n 拍的 `end_state` 逐字相同（姿态、运动方向/速度、视线、呼吸/衣物动态），30 秒的片子在第 29 秒接的是延续的动作，而不是每段从静止雕像重新开始；`batch` 跨段自动传递两者
  - **快照链（v1.3）**：每个镜头边界都是一个具名快照——第 n 拍结束于 `SNAP-{n:02d}`，第 n+1 拍从那里开始，尾帧点名最后一个，`batch` 跨段携带这个名字（`<slug>/SNAP-NN`）。连续性不再是一种感觉，而是一份可逐帧核对的契约（见下文帧级 QC）
  - **导出**：Markdown、JSON、**SRT 字幕**、**CSV 分镜表**
- 🧍 **角色定妆表** —— AI 视频最大的痛点是角色跨镜头串样。生成一次锁定提示词，外加 6 张转面图和 6 张表情图提示词，贴进每个镜头。**v1.1**：锁定升级为三段式**身份锁**（@C01 令牌 + 逐项继承清单 + 禁继承清单 + 跨镜头条款），并带**动作签名**——这个角色独有的动法（重心高低、发力顺序、速度曲线、惯用侧、呼吸模式、收势习惯），锁的不只是脸，还有动作本身。
- 🛡️ **Agent Skill 体检** —— 解析 `SKILL.md` 前置元数据，扫描硬编码密钥（OpenAI / GitHub / AWS / Google / Slack / JWT / 私钥）、危险命令、管道执行远程脚本、动态代码执行和提示词注入话术。v0.3（v1.7.1，学自 OpenClaw 的技能模型）新增名称/文件夹一致性、声明需求与实际需求对照（二进制、环境变量）、网络出口清单、二进制/符号链接载荷检测、隐藏 Unicode 检测、未锁定版本的下载即运行检查。输出 **0–100 安全分 + A–F 评级**，以及供 GitHub 代码扫描用的 **SARIF** 格式。**只读，绝不执行被检的技能。** `--full`（v1.1）把分数 + 问题 + 每条问题的具体修法合并成一个三合一输出。
- 🎥 **五段式电影感提示词** —— `promptforge cinematic "想法"` 按一线 AI 短片创作者的五段结构写可直接投喂模型（Sora / Veo / Kling / Seedance / Runway）的提示词：核心主题标签 → 带刻意瑕疵的人物与场景 → 真实相机/镜头锚定（IMAX + Panavision C 系列、ARRI Alexa 65、变形宽银幕、16mm）→ 呼吸感手持规则 → 逐秒分镜与留白结尾、仅现场声规则、无可读文字护栏。32 个题材包和 4 张相机锚定卡都是数据文件（`src/promptforge/data/genres/`、`src/promptforge/data/cameras/`；v0.9 新增 noir、cyberpunk、documentary、food、sports）。**v1.1**：`--format json` 输出同样的提示词但分键结构化（镜头/主体/场景/摄影，音频拆 ambient/tempo/vocal_style，`dialogue.subtitles: false` 显式布尔位），供 Veo 式 JSON 工作流使用；`--shot N` 只生成带完整五段上下文的单个镜头；题材包带**风格排除清单**；非结尾节拍以 **50% 动作切点**收尾并链式衔接 start state。**v1.3**：节拍点名其**快照**（SNAP-00…SNAP-03，JSON 里也有），`--variant pov|talking-head` 覆盖严格第一人称和正对镜头的口型同步形态，`--dialogue` 编写口播台词，`--character` 附一份**参考范围声明**（参考图可以贡献什么、不可以贡献什么）。**`promptforge lint-prompt`** 按 18 项清单给任意提示词（文本或 JSON）打分——朴素提示词通常 2/18，生成的提示词自检 18/18。
- 🔧 **提示词自动修复** —— `promptforge fix-prompt "epic cinematic 4K video of a swordsman…"` 用同一套五段式机器重写朴素提示词，并报告修复前后的真实 lint 分数（自带示例：**2/18 → 18/18**）。题材自动识别；竖屏提示词保持竖屏。
- 🌐 **HTML 分镜预览** —— `promptforge preview "想法" -o plan.html` 把分镜渲染成**一个自包含 HTML 页面**：带时间戳、运镜、完整提示词和台词的镜头卡，只有内联 CSS、无任何外部资源，离线可开、单文件可分享。也能渲染已有的分镜 JSON（`--from-json`）。加 `--share-card` 得到固定 **1200×630 海报版**（标题、统计、镜头时间线、最长镜头特写）——截图就能发。加 `--grid 6` 或 `--grid 9` 得到可打印的**宫格页**（3×2 / 3×3；每格：描述、相机、灯光、美术方向、提示词、审核徽标——用 `--review review.json` 喂徽标）
- 🎬 **镜头卡（v1.3）** —— `promptforge shotcard "想法" --genre noir` 按让 AI 画面不再显假的顺序构建合成师式镜头卡提示词：角色锁 → **灯光清单**（场景、主光、每个点光源都点名、不留无名补光）→ **瑕疵清单**（五类缺陷族中选 2–3 类：光、镜头、介质、焦点、空气）→ 走位，外加一行风格锚和「干净拍摄、后期加颗粒」的提示。32 套题材灯光方案；`--defects`、`--key-light`、`--point`、`--character-json` 可覆盖；`--quickref` 把一种效果（光晕、耀斑、焦外光斑……）映射到必须先布的那盏光和要写的那句话。灯光在缺陷之前，因为几乎每种缺陷都是光造成的。参考提示词的寻宝地图在 [docs/PROMPT-SOURCES.md](docs/PROMPT-SOURCES.md)。
- ✅ **生成后帧级 QC（v1.3）** —— `promptforge qc board.json` 把分镜变成一份由计划本身生成的逐镜清单：首帧对起始快照、尾帧对结束快照 + 50% 切点、身份素材、快照连续性、护栏、台词。填入 `pass`/`fail`/`na` 观察（肉眼或视觉智能体），`--observations` 把它们打成四级结论（**ready / post_fix / regenerate_segment / reject**），附确切的重生成清单和后期修复清单；观察可带备注，每份报告都列出帧级 QC 验不了的东西（音频、口型同步、运动流畅度）；未填的检查绝不静默通过，计划本身坏了会在评判任何帧之前先报出来。电影感节拍和 JSON 带同样的 `SNAP-NN` 编号。
- 💬 **逐词定时字幕（v1.3）** —— `promptforge subtitles transcript.json` 消费 **WhisperX 输出契约**（强制对齐的逐词时间戳、逐词置信分、`SPEAKER_00` 说话人分离标签——WhisperX 本身保持外部可选上游，不做任何导入），把词重组为生产级字幕条：说话人变化、句末和静默处硬断；字符数、时长和阅读速度软上限，优先在逗号处断。不可对齐的词会被插值并标记，低置信字幕条会被标出，`--format json` 保留完整逐词契约，供卡拉 OK 高亮和逐词吸附的切片边界使用。普通 Whisper 分段 JSON 可优雅降级。
- 🎞️ **动效镜头目录（v2.0）** —— `promptforge motion match board.json` 给每一拍配包装方案：24 个原创模板分六类（hook 标题、数据图表、章节卡、产品 UI、步骤/证明、结尾 CTA），按节拍契合、中英关键词命中、题材亲和、时长窗口、首尾位置规则打分匹配，全片只用**一种 look**（7 种预设：ember-dark、clean-light、neon-grid、paper-ink、cinema-warm、mono-minimal、sunset-pop——色板 + 字体气质 + 动效手感；按分镜题材自动选或 `--look` 钉死）。匹配表写清 拍→模板→look→理由→待填字段；没有模板过证据线的拍拿本类兜底模板并标 `fallback: true`，绝不静默编造。`dry-run --motion table.json` 复验匹配表（模板存在、全片 look 不漂移、每拍都覆盖），任一错误即拦截。目录化匹配结构学自 Yihui 的 Motion Skill 文章；模板与打分全部原创。`motion list` / `motion looks` 可浏览目录。
- ⏱️ **动效设计（v2.1）** —— 运动的量化时值体系：四种人格原型（playful 150–300 ms / ease-out-back / 过冲 10–20%；premium 350–600 ms / 0%；corporate 200–400 ms / 0–3%；energetic 100–250 ms / 15–30%）、缓动与弹簧参数表、情绪→运动映射、迪士尼量化 lint（空间运动禁用 linear、交错 ≤500 ms、过冲预算、次级动作 30–50% 晚 50–100 ms、预备动作、跟随延迟、1/3 规则、退场为入场的 65–75%）。每份分镜按题材自动带人格：每拍有 `motion_design` 规格、提示词里带量化动效句，续写段人格原样继承；`lint-prompt` 对 linear 运动与无时值的运动描述发警告，生动度评分对量化时值语言加分。命令 `promptforge motion design|apply|lint`；MCP 工具 `motion_spec`。参数体系学自 LottieFiles 的 motion-design 技能（MIT），双时钟规则学自 hairline（MIT）。
- 🔌 **MCP 服务器** —— 29 个工具（`make_storyboard`、`storyboard_srt`、`make_character_sheet`、`check_skill`、`preview_storyboard`、`fix_prompt`、`qc_storyboard`、`make_subtitles`、`make_shot_card`、`share_card`、`auto_package`、`continue_storyboard`、`direct_voice`、`reference_qc`、`dub_plan`、`narrative_check`、`estimate_budget`、`list_backends`、`pipeline_info`、`check_assets`、`resume_plan`，外加 v1.9 的 `list_cases`、`get_case`、`dry_run_check`，v2.0 的 `portrait_lock`、`build_ugc_matrix`、`route_genre`、`camera_moves`，以及 v2.1 的 `motion_spec`），stdio JSON-RPC，任何 MCP 客户端可用。仓库自带可直接提交注册表的 [`server.json`](server.json)（官方 MCP Registry schema）和分宿主安装指南（[docs/MCP.md](docs/MCP.md)）。
- 🎯 **模型方言校验** —— 在 `storyboard` / `cinematic` 上加 `--model-target seedance|kling|veo|sora|muse`，按目标模型**官方文档记录的限制**校验产物（Seedance：单次生成 4–15 秒、`@Image 1` 参考角色、参考文件 ≤9/≤3/≤3；Kling：仅 16:9/9:16/1:1、提示词上限 2,500 字符、负面词放独立的 `negative_prompt` 字段；Veo 3.1：离散 4/6/8 秒时长、仅 16:9/9:16、负面词放 `negativePrompt` 参数；Sora 2：离散 4/8/12/16/20 秒 `seconds` 参数、无负面词字段——用正向引导）。违规只打印精确警告；输出绝不偷偷改写。方言表在 `src/promptforge/data/dialects/`。
- 🏫 **Muse 六流派天花板层**（v2.0）——源自 205 条提示词的实测研究：`lint-prompt` 警告 Muse 会忽略的假规格（720p/24fps/约 10s 天花板）、隐藏的参考图依赖（+ ASCII 文件名预检）、10 秒超 3 个强动作、感官提示词缺声音层、提示词长度远离该题材流派的实测带宽；`promptforge route 带货` 把目标路由到流派/题材，`acts` 把分镜拆成 ≤10s 的幕（主体段落逐字复用 + 视觉符号），`verify-specs` 用 ffprobe 对账宣称规格与真实文件。
- 🔒 **定妆锁 + UGC 矩阵**（v2.0）—— `character --portrait-lock` 输出穷尽锁定的定妆 JSON 提示词（每个会被模型随机化的变量都钉死具体值、缺失项锁为 "none"、guidance 4 / steps 28 固定），带去 AI 味审计；`pipeline ugc` 构建钩子×演示广告矩阵（共用一段演示、一钩一脸归因干净、单条成本走预算守卫）。动作描述里的引号词现在会触发 lint 警告（可能被模型画成画面字幕），`voice-qc --expect-gender` 增加 F0 性别 sanity 门——转写分不出男女声，每份 QC 报告结尾都带「必须人耳听测」提示。
- 🧪 **回归评测** —— `promptforge eval` 跑声明式用例集（115 条，覆盖 storyboard / cinematic / lint / fix / dialects / batch / qc / subtitles / shotcard / narrative / dryrun / case_ref / motion / motion_design：分数区间、必含短语、警告触发、QC 结论、字幕重组、镜头卡章节顺序、叙事节拍结论、干跑放行结论、案例技法注入、动效匹配弧线与兜底、动效人格应用与量化 lint 结论），报告通过率；用例随包一起发布，`pip install` 后在任何目录都能跑（仓库检出中的 [`evals/cases.json`](evals/cases.json) 优先，且有同步测试保证两份副本一致）；有用例失败时退出码非零，CI 每次推送都跑，生成器改动不会悄悄让提示词质量退步。
- 🗂️ **批量 / 项目模式** —— `promptforge batch project.json -o out/ --cinematic` 把清单（JSON 或 Markdown 列表，单项可用 `|` 后缀覆盖参数）变成一文件夹分镜：每条 Markdown + JSON，可选电影感提示词，外加 `index.html` 浏览页和 `index.json` 汇总。坏条目会被记录并跳过；文件本身写坏了则整轮停下。**v1.1**：段与段自动衔接——下一段的开场由上一段的切点与最终 end state 生成，状态链断了会自动补齐并记录。
- ⚖️ **对比** —— `promptforge compare "想法"` 把本地分镜和电影感提示词并排展示（体量、体检分数、各自携带什么、何时用哪个）。全程离线。
- 🧩 **本身也是一个 Agent Skill** —— [`skills/promptforge/SKILL.md`](skills/promptforge/SKILL.md) 加 `.claude-plugin/` 清单，把 PromptForge 打包给 Claude Code / 智能体宿主；这个技能用自家体检器验过，**100/100（A 级）**。
- 🤖 **多家大模型增强（可选）** —— `--provider grok|openai|claude|gemini|deepseek|openrouter|custom|auto` 用你选的模型增强分镜（见[与 Grok 一起构建](#与-grok-一起构建)和[多家厂商支持](#多家厂商支持)）。默认关闭；没有 key 时自动回退本地生成。
- 📦 **零依赖** —— 只用 Python 3.10+ 标准库，包括各家厂商的 API 客户端（`urllib`）。

## 快速上手

```bash
pip install promptforge-video

# （从源码检出安装：pip install -e .）

# 1) 分镜（按需加 --platform youtube、--format srt|csv|json）
promptforge storyboard "一只小羊在海边看日落的治愈日常" --seconds 25 --shots 5

# 2) 角色定妆表
promptforge character "Mooncurl" "cream-yellow lamb, two moon curls on head" "mint moon pajamas, orange scarf"

# 3) 安装 Agent Skill 之前先给它做体检
promptforge check-skill examples/demo-skill
promptforge check-skill ~/.claude/skills/some-skill-you-downloaded --format text

# 4) 以 MCP 服务器方式运行
promptforge mcp

# 5) 可选：用大模型 provider 增强（需要对应厂商的 key，见上文）
promptforge storyboard "a funny cat chef" --provider grok     # 或 openai / claude / gemini / …
promptforge storyboard "a funny cat chef" --provider auto     # 用找到的第一个 key

# 6) 把分镜分享成一个自包含 HTML 页（或 1200x630 海报版）
promptforge preview "a funny cat chef" -o plan.html
promptforge preview "a funny cat chef" --share-card -o card.html

# 7) 拯救朴素提示词（打印修复前后的 lint 分数 + 修好的提示词）
promptforge fix-prompt "epic cinematic 4K video of a cat chef, stunning"

# 8) 两种产物并排对比；把提示词按模型的真实限制校验
promptforge compare "a funny cat chef"
promptforge cinematic "a swordsman in the rain" --duration 25 --model-target seedance   # 会警告：25 秒超过单次生成上限 15 秒
promptforge cinematic "a lighthouse at dusk" --duration 5 --model-target veo            # 会警告：5 秒不是 Veo 的合法时长（4/6/8）

# 9) 跑回归评测集（CI 里也会跑）
promptforge eval

# 10) 批量模式：一个清单文件 → 一整套分镜
promptforge batch project.json -o out/ --cinematic

# 11) 把生成的片段按计划逐帧验收（快照 SNAP-00..SNAP-NN）
promptforge storyboard "a funny cat chef" --format json > board.json
promptforge qc board.json                                  # 清单本身
promptforge qc board.json --observations obs.json          # -> ready / post_fix / regenerate_segment / reject

# 12) 从 WhisperX 转写生成字幕条（逐词时间 + 说话人）
promptforge subtitles transcript.json --speaker-labels

# 13) 合成师式镜头卡：先灯光，后瑕疵
promptforge shotcard "a swordsman in the rain" --genre noir
promptforge shotcard --quickref   # 效果 -> 要布的灯 -> 要写的那句话

# 14) 案例技法库 + 编译干跑（v1.9）
promptforge cases list
promptforge storyboard "a slow-motion milk wave product shot" --reference milk-wave-slow-motion --format json > board.json
promptforge dry-run board.json                       # 仅分镜：lint 为建议级，错误仍拦截
promptforge auto "a slow-motion milk wave product shot" --reference milk-wave-slow-motion --dry-run-gate
promptforge dry-run promptforge-package/storyboard.json --prompts promptforge-package   # 对编译好的提示词严格校验
promptforge preview --from-json board.json --grid 9 -o grid.html   # 可打印宫格 + 审核徽标
promptforge assets register --registry registry.json --type product --label "ivory milk wave hero" --reference-path refs/milk.png
promptforge assets check-refs board.json             # 未登记的 @ID 引用退出码 1
```

完整指南：[docs/USAGE.md](docs/USAGE.md) · **配方集：[docs/COOKBOOK.md](docs/COOKBOOK.md)** · MCP 细节：[docs/MCP.md](docs/MCP.md) · 下一步：[docs/ROADMAP.md](docs/ROADMAP.md) · 护栏治理：[docs/mechanism-retirement-review.md](docs/mechanism-retirement-review.md)

MCP 客户端配置：

```json
{
  "mcpServers": {
    "promptforge": { "command": "promptforge", "args": ["mcp"] }
  }
}
```

## 示例输出（节选）

```text
# Storyboard: a funny cat chef
- Genre: comedy | Platform: short (9:16) | Total: 25s
| 1 | Hook | 0.0–5.0s | quick zoom-in |
## Shot 1 — Hook (5.0s)
- Prompt: `a funny cat chef, beat: hook, bright daylight, exaggerated expressions, quick cuts, ...`
- Negative: `extra fingers, deformed hands, face changing between shots, flicker, watermark, ...`

Skill check: Score: 100/100 (grade A) — OK
```

## 示例

真实运行产物，不是样板——[examples/](examples/README.md) 里每个文件都是 CLI 的实际输出，并标注了生成它的确切命令：

- [storyboard-example.md](examples/storyboard-example.md) —— 一份完整的 5 镜分镜（雨夜剑客），现为 输入 → 输出 → 拆解 格式，索引在 [examples/index.json](examples/index.json)
- [cinematic-example.txt](examples/cinematic-example.txt) —— 一条完整的五段式电影感提示词，自检 18/18
- [preview-example.html](examples/preview-example.html) —— 同一份分镜的自包含 HTML 页（在浏览器里打开）
- [fix-prompt-example.md](examples/fix-prompt-example.md) —— 一条朴素提示词被 `fix-prompt` 重写：lint 2/18 → 18/18

由这些命令组成的十条端到端工作流在[配方集](docs/COOKBOOK.md)里——包括半动作切点（配方 9）和拼接长视频不带「重置感」的动作签名+状态链配方（配方 10）。真实失败模式——坏提示词、lint/方言校验抓到的确切问题、修好后的分数——收在[失败→修复案例库](docs/failure-cases.md)。

## 安全与合规

- **只做防御性和创作类工具**：生成提示词、*检测*风险模式。不做爬虫、不做账号自动化、不做互动造假、不做声音/人脸克隆、不绕过任何平台规则。见 [SECURITY.md](SECURITY.md)。
- 全部示例内容为原创。MIT 许可证——随便用、随便改、随便发布。

## 路线图

- [x] 题材包：product、education、travel、horror、kids、tech
- [x] 角色定妆表
- [x] SRT / CSV 导出、SARIF 输出、安全评分
- [x] Grok / xAI API 集成：OpenAI 兼容端点（`https://api.x.ai/v1`）带来更丰富的 Grok 增强分镜（自备 `XAI_API_KEY`，默认关闭，本地回退）
- [x] 多家厂商支持：OpenAI、Claude（Messages API）、Gemini（generateContent）、DeepSeek、OpenRouter 和自定义 OpenAI 兼容端点，外加自动选第一个已配置 key 的 `auto` 模式
- [x] HTML 分镜预览页（`promptforge preview`）、提示词自动修复（`promptforge fix-prompt`）、示例库和配方集
- [x] 模型方言层 v1（Seedance + Kling 校验）、`promptforge compare`、MCP `server.json` + 分宿主安装指南、Agent Skill 打包（`skills/promptforge/` + `.claude-plugin/`）
- [x] PyPI 发布流水线：完整打包元数据、基于 Trusted Publishing（OIDC、无令牌）的 GitHub Release 发布工作流、构建/wheel 冒烟检查——见 [docs/RELEASING.md](docs/RELEASING.md)。*自 v0.9.1 起已上线：[pypi.org/project/promptforge-video](https://pypi.org/project/promptforge-video/) —— `pip install promptforge-video`。*
- [x] 回归评测集（`promptforge eval`，22 条声明式用例，已接入 CI）、方言层 v2（Veo + Sora）、题材包数据文件化（`src/promptforge/data/genres/` + `index.json`）
- [x] 批量 / 项目文件模式（`promptforge batch`）、新增五个题材包（noir、cyberpunk、documentary、food、sports——共 15 个）、带工具核验分数的[失败→修复案例库](docs/failure-cases.md)、评测集扩到 31 条（含 batch 类型）

前瞻积压——v1.0 发布标准（PyPI 页面、MCP Registry 提交、镜头配方卡、check-skill 规格检查）和长期项——在 [docs/ROADMAP.md](docs/ROADMAP.md)。

## 作为 Agent Skill 使用

```bash
/plugin marketplace add lis022892-dot/promptforge-ai   # 在 Claude Code 里
/plugin install promptforge@promptforge-ai
```

…或者把 `skills/promptforge/` 拷进你的宿主技能目录。这个技能会教智能体上面全部命令（以及 key 安全规矩：key 只从环境变量来，绝不走聊天）。

## 参与贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。推送前先跑测试（v1.9 时为 602 个测试 + 98 条评测用例）：

```bash
python -m pytest tests/ -q
promptforge eval
```

## 更新日志

见 [CHANGELOG.md](CHANGELOG.md)。当前版本：**1.9.0**。

## 许可证

MIT © 2026 PromptForge Contributors
