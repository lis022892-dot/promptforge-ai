# PromptForge AI 🔨

[English](README.md) | **中文版**

**本地优先的 AI 视频工具箱：分镜生成器、角色定妆表、Agent Skill 安全体检、MCP 服务器——外加可选的多家大模型增强（Grok、OpenAI、Claude、Gemini、DeepSeek、OpenRouter，或任意 OpenAI 兼容接口）。**
没有 API key 也能全程离线工作；填上任意一家厂商的 key，同一套分镜会被该厂商的模型增强。纯 Python 标准库，零依赖，两种模式都是。

把一句话想法，变成能直接喂给 AI 视频工具的分镜表；把角色定妆锁死不串样；顺手还能给 Agent Skill 做带评分的安全体检。v1.7 起分镜自带叙事节拍层（故事脊柱+每镜节拍角色与价值翻转+N1–N5 五条规则 0–100 分），「只有画面没有变化」的片子在生成前就会被拦下。

![CI](https://github.com/lis022892-dot/promptforge-ai/actions/workflows/ci.yml/badge.svg)
[![PyPI](https://img.shields.io/pypi/v/promptforge-video)](https://pypi.org/project/promptforge-video/)
[![Python](https://img.shields.io/pypi/pyversions/promptforge-video)](https://pypi.org/project/promptforge-video/)

> **Forge 系列** —— 分镜做完之后，用 [ClipForge](https://github.com/lis022892-dot/clipforge) 把长视频切片。

## 演示

**[▶ 在浏览器里试 PromptForge Studio](https://lis022892-dot.github.io/promptforge-studio/)** —— PromptForge 的提示词润色半边做成了免费网页工具：选赛道、选目标模型（Seedance / Kling / Veo / Sora），输入一句粗糙想法，输出可直接拍的五段式提示词，附 18 项前后对照检查表。全程在浏览器本地运行，无 key、不上传。

**[▶ 演示视频（52 秒，1280×720）](https://github.com/lis022892-dot/promptforge-ai/blob/main/docs/demo/promptforge-demo.mp4)** —— 真实运行实录，全程离线、无 key、无模拟数据：分镜生成、五段式电影感提示词（自检 10/10）、朴素提示词体检（0/10 对比）、无 key 自动回退本地生成。

## 用 PromptForge 拍出的片子

真实成片：一句话进去，分镜和逐镜提示词出来，生成、剪辑、验收全走 Forge 流水线。完整案例库（可播放片段 + 一键试同款提示词）：**[PromptForge Studio 案例库](https://lis022892-dot.github.io/promptforge-studio/#showcase)**。

| 片子 | 一句话想法 | 实测证据 |
|---|---|---|
| 黄昏海边骑行（20 秒） | 男孩骑车载女孩沿海骑行，咖啡桌边两只手差一点碰到 | 两段以 50% 动作切点拼接，切点偏差 **0 帧**，−14.24 LUFS / TP −1.48 |
| 西藏女孩纪录片（15 秒竖屏） | 观察式纪录片：西藏田野录音师，@C01 身份锁 | 转头、低头、手过脸全程同一张脸；切点偏差 **0 帧**，−13.92 LUFS |
| 海边骑行·动漫版（17.9 秒） | 动漫男孩骑车载女孩沿日本海边骑行，夏日 | 自行车机械逐帧核对正确，结尾精美特写，1920×1080 |

每个案例都附提示词原文、剪辑决策表和 QC 数字——就是 `promptforge auto` 会为你的想法写出的同一套文件。

## 安装

```bash
pip install promptforge-video
```

（从源码安装：在仓库目录里 `pip install -e .`。需要 Python 3.10+。）

## 快速上手

```bash
# 1) 分镜：一句话想法 → 分镜表（可加 --platform youtube、--format srt|csv|json）
promptforge storyboard "一只小羊在海边看日落的治愈日常" --seconds 25 --shots 5

# 2) 角色定妆表：把角色锁死，避免镜头之间串样
promptforge character "Mooncurl" "cream-yellow lamb, two moon curls on head" "mint moon pajamas, orange scarf"

# 3) 给 Agent Skill 做安全体检（安装别人分享的技能之前先扫一遍）
promptforge check-skill examples/demo-skill

# 4) 叙事检查：五条确定性规则（N1–N5）给故事脊柱打分——转折位置、价值翻转、死镜、钩子门、因果回收
promptforge narrative-check board.json

# 5) 以 MCP 服务器方式运行
promptforge mcp

# 6) 可选：用大模型增强（需要对应厂商的 key，见下文）
promptforge storyboard "a funny cat chef" --provider grok     # 或 openai / claude / gemini / …
promptforge storyboard "a funny cat chef" --provider auto     # 用找到的第一个 key

# 6) 把分镜导出成一个自包含的 HTML 分享页
promptforge preview "a funny cat chef" -o plan.html

# 7) 拯救朴素提示词（打印修复前后的体检分数）
promptforge fix-prompt "epic cinematic 4K video of a cat chef, stunning"

# 8) 两种产物并排对比；把提示词按目标模型的真实限制校验
promptforge compare "a funny cat chef"
promptforge cinematic "a swordsman in the rain" --duration 25 --model-target seedance   # 会警告：25 秒超过单次生成上限
promptforge cinematic "a lighthouse at dusk" --duration 5 --model-target veo            # 会警告：5 秒不是 Veo 的合法时长（4/6/8）

# 9) 跑回归评测集（CI 每次推送也会跑）
promptforge eval

# 10) 批量模式：一个清单文件 → 一整套分镜
promptforge batch project.json -o out/ --cinematic
```

完整指南（英文）：[docs/USAGE.md](docs/USAGE.md) · 配方集：[docs/COOKBOOK.md](docs/COOKBOOK.md) · MCP 细节：[docs/MCP.md](docs/MCP.md) · 路线图：[docs/ROADMAP.md](docs/ROADMAP.md)

## 功能

- 🎬 **分镜生成器** —— 一句话想法 → 带画面提示词、负面提示词、运镜、时间戳、配乐方向和英文台词的分镜表。
  - **16 种题材**，中英双语识别：治愈 · 搞笑 · 史诗 · 爱情 · 产品广告 · 教程科普 · 旅行 · 恐怖 · 儿童 · 科技 · 黑色电影 · 赛博朋克 · 纪录片 · 美食 · 运动 · 舞蹈
  - **平台预设**：`short` / `douyin` / `tiktok`（9:16）、`youtube` / `bilibili`（16:9）、`square`（1:1），各带制作说明
  - **10 个故事节拍**：Hook → Setup → Build → Turn → Escalation → Detail → Reaction → Payoff → Callback → Button
  - **导出**：Markdown、JSON、**SRT 字幕**、**CSV 分镜表**
  - **素材编号（v1.1）**：每块分镜统一编号——`C01` 角色、`S01` 场景、`P01` 道具——每拍标注它用到的编号
  - **动作连续性（v1.1）**：每拍带**动作切点**（动作名、50% 进度、下一拍视角、续接点）和**首尾状态链**——第 n+1 拍的 `start_state` 与第 n 拍的 `end_state` 逐字相同（姿态、运动方向/速度、视线、呼吸/衣物动态），30 秒处接的是第 29 秒的动作，而不是每段从静止雕像重新开始；`batch` 跨段自动传递
- 🧍 **角色定妆表** —— AI 视频最大的痛点是角色跨镜头串样。生成一次锁定提示词，外加 6 张转面图和 6 张表情图提示词，贴进每个镜头。**v1.1**：锁定升级为三段式**身份锁**（@C01 令牌 + 逐项继承清单 + 禁继承清单 + 跨镜头条款），并带**动作签名**——这个角色独有的动法（重心高低、发力顺序、速度曲线、惯用侧、呼吸模式、收势习惯），锁的不只是脸，还有动作本身。
- 🛡️ **Agent Skill 体检** —— 校验 `SKILL.md` 结构，扫描硬编码密钥（OpenAI / GitHub / AWS / Google / Slack / JWT / 私钥）、危险命令、管道执行远程脚本、动态代码执行和提示词注入话术。输出 **0–100 安全分 + A–F 评级**，以及供 GitHub 代码扫描用的 **SARIF** 格式。**只读，绝不执行被检的技能。** `--full`（v1.1）把分数 + 问题 + 每条问题的具体修法合并成一个三合一输出。
- 🎥 **五段式电影感提示词** —— `promptforge cinematic "想法"` 按一线 AI 短片创作者的五段结构写可直接投喂模型（Sora / Veo / Kling / Seedance / Runway）的提示词：核心主题标签 → 带刻意瑕疵的人物与场景 → 真实相机/镜头锚定 → 呼吸感手持规则 → 逐秒分镜与留白结尾。16 个题材包和 4 张相机锚定卡都是数据文件（`src/promptforge/data/genres/`、`src/promptforge/data/cameras/`）。**v1.1**：`--format json` 输出结构化分键 JSON（镜头/主体/场景/摄影分键，音频拆 ambient/tempo/vocal_style，`dialogue.subtitles: false` 显式布尔位），`--shot N` 只生成单个镜头，题材包带**风格排除清单**，非结尾拍以 **50% 动作切点**收尾并链式衔接 start state。**`promptforge lint-prompt`** 按同一张 15 项清单给任意提示词（文本或 JSON）打分——朴素提示词通常 0–3/15，生成的提示词自检 15/15。
- 🔧 **提示词自动修复** —— `promptforge fix-prompt` 用同一套五段式机器重写朴素提示词，并打印修复前后的真实分数（自带示例：**0/15 → 15/15**）。
- 🌐 **HTML 分镜预览** —— `promptforge preview "想法" -o plan.html` 把分镜渲染成**一个自包含 HTML 页面**：只有内联 CSS、无任何外部资源，离线可开、单文件可分享。也能渲染已有的分镜 JSON（`--from-json`）。
- 🔌 **MCP 服务器** —— 6 个工具（`make_storyboard`、`storyboard_srt`、`make_character_sheet`、`check_skill`、`preview_storyboard`、`fix_prompt`），stdio JSON-RPC，任何 MCP 客户端可用。仓库自带符合官方注册表 schema 的 [`server.json`](server.json) 和分宿主安装指南（[docs/MCP.md](docs/MCP.md)）。
- 🎯 **模型方言校验** —— `storyboard` / `cinematic` 加 `--model-target seedance|kling|veo|sora`，按目标模型**官方文档记录的限制**校验产物（时长、画幅、参考图数量、负面词字段位置等）。不合规只打印精确警告，绝不偷偷改写输出。方言表在 `src/promptforge/data/dialects/`。
- 🧪 **回归评测** —— `promptforge eval` 跑 [`evals/cases.json`](evals/cases.json) 里的声明式用例集（34 条），报告通过率；有用例失败时退出码非零，CI 每次推送都跑，生成器改动不会悄悄让提示词质量退步。
- 🗂️ **批量 / 项目模式** —— `promptforge batch project.json -o out/ --cinematic` 把清单（JSON 或 Markdown 列表）变成一文件夹分镜：每条 Markdown + JSON，可选电影感提示词，外加 `index.html` 浏览页和 `index.json` 汇总。坏条目会被记录并跳过；文件本身写坏了则整轮停下。**v1.1**：段与段自动衔接——下一段的开场由上一段的切点与最终 end state 生成，状态链断了会自动补齐并记录。
- ⚖️ **对比** —— `promptforge compare "想法"` 把本地分镜和电影感提示词并排展示（体量、体检分数、各自携带什么、何时用哪个）。全程离线。
- 🧩 **本身也是一个 Agent Skill** —— [`skills/promptforge/SKILL.md`](skills/promptforge/SKILL.md) 加 `.claude-plugin/` 清单，可装进 Claude Code 等宿主；这个技能用自家体检器验过，**100/100（A 级）**。
- 🤖 **多家大模型增强（可选）** —— `--provider grok|openai|claude|gemini|deepseek|openrouter|custom|auto`。默认关闭；没有 key 时自动回退本地生成。
- 📦 **零依赖** —— 只用 Python 3.10+ 标准库，包括各家厂商的 API 客户端（`urllib`）。

## 多家厂商支持

| 厂商（`--provider`） | key 环境变量 | 默认模型 |
|---|---|---|
| `grok` | `XAI_API_KEY` | `grok-4.7` |
| `openai` | `OPENAI_API_KEY` | `gpt-6.2-astra` |
| `claude` | `ANTHROPIC_API_KEY` | `claude-opus-5-5` |
| `gemini` | `GEMINI_API_KEY`（或 `GOOGLE_API_KEY`） | `gemini-4-carbon` |
| `deepseek` | `DEEPSEEK_API_KEY` | `deepseek-chat` |
| `openrouter` | `OPENROUTER_API_KEY` | `openai/gpt-4o` |
| `custom` | `PROMPTFORGE_CUSTOM_API_KEY` | ——（需自设，见英文 README） |

所有厂商共同的规矩：

- **模型选择**：`--model` 优先，其次 `PROMPTFORGE_<厂商>_MODEL` 环境变量，最后才是上表默认值。
- **key 只读环境变量**：绝不硬编码、绝不写文件、绝不打印——报错信息在到达你之前会先把 key 打码。
- **自动回退**：没 key、网络/HTTP 出错、或回复不可用 → 本地离线分镜 + stderr 明确提示。本地骨架（节拍、运镜、时间戳）永远不会被厂商改动；模型只重写提示词、台词和配乐方向。
- **MCP**：`make_storyboard` 和 `storyboard_srt` 同样接受 `provider` / `model` 参数，包括 `"auto"`。

> 如实说明：各厂商客户端由模拟网络的单元测试覆盖（请求构造、Claude/Gemini 原生格式解析、回退、key 不泄漏断言）。测试套件不会发起任何真实付费 API 调用。

## 示例

真实运行产物，不是样板——[examples/](examples/README.md) 里每个文件都是 CLI 的实际输出，并标注了生成它的确切命令。常见失败模式（坏提示词、体检/方言校验抓到的问题、修好后的分数）收在[失败→修复案例库](docs/failure-cases.md)。

## 安全与合规

- **只做防御性和创作类工具**：生成提示词、*检测*风险模式。不做爬虫、不做账号自动化、不做互动造假、不做声音/人脸克隆、不绕过任何平台规则。见 [SECURITY.md](SECURITY.md)。
- 全部示例内容为原创。MIT 许可证——随便用、随便改、随便发布。

## 作为 Agent Skill 使用

```bash
/plugin marketplace add lis022892-dot/promptforge-ai   # 在 Claude Code 里
/plugin install promptforge@promptforge-ai
```

…或者把 `skills/promptforge/` 拷进你的宿主技能目录。

## 参与贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。推送前先跑测试：

```bash
python -m pytest tests/ -q
```

## 更新日志

见 [CHANGELOG.md](CHANGELOG.md)。当前版本：**1.0.0**。

## 许可证

MIT © 2026 PromptForge Contributors
