# PromptForge AI 🔨

[English](README.md) | **中文版**

**本地优先的 AI 视频工具箱：分镜生成器、角色定妆表、Agent Skill 安全体检、MCP 服务器——外加可选的多家大模型增强（Grok、OpenAI、Claude、Gemini、DeepSeek、OpenRouter，或任意 OpenAI 兼容接口）。**
没有 API key 也能全程离线工作；填上任意一家厂商的 key，同一套分镜会被该厂商的模型增强。纯 Python 标准库，零依赖，两种模式都是。

把一句话想法，变成能直接喂给 AI 视频工具的分镜表；把角色定妆锁死不串样；顺手还能给 Agent Skill 做带评分的安全体检。v1.7 起分镜自带叙事节拍层（故事脊柱+每镜节拍角色与价值翻转+N1–N5 五条规则 0–100 分），「只有画面没有变化」的片子在生成前就会被拦下。v1.8 起生产层也有了护栏：后端注册表（`promptforge backends`，每个生成/渲染后端声明能力、方言与成本模型，价格都标注依据、可按项目覆盖）；成本守卫（`promptforge budget`，按镜估算生成成本、带 1.3 倍重抽缓冲与成本区间，估算→预留→对账三步走，超单次审批阈值（默认 $0.50）或超项目上限直接拒绝并给出可读原因，台账最后产出可贴进发布包的成本行）；五条流水线预设（`promptforge pipeline`：AI 短片全流程、免费素材纪实片、长视频切条、播客拆段、翻译+重配音，阶段产物契约、人工门禁、评审焦点与过关标准全是数据，`pipeline validate` 先验计划再花钱）；素材授权台账（`promptforge assets`，每件素材记提供方/授权/原始链接/用途，缺授权证据不许发布）；分段检查点（`promptforge checkpoint`，每段状态+产物 SHA-256，失败只重跑失败段、每段最多 3 次，改一帧不重做全片）。方法借鉴 OpenMontage 的预算治理/流水线/检查点纪律（AGPL-3.0，只学方法、未复制代码）。v1.9 起再加一层：六条自家实测案例做成可注入的技法库（`--reference`），全部校验器编成一道编译干跑门（错误即拦截生成、auto 门禁拦截时不写镜头提示词），素材升级为 `@ID` 注册表引用链，预览新增 6/9 宫格定版与审核徽标，分镜/清单/台账带 `_meta` 追溯戳与导演审核 ≤2 轮门禁；方法借鉴 LuoJiangYong/muse-video-skill（MIT，只学结构、实现自研）。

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

```bash
# 11) 案例技法库 + 编译干跑（v1.9）
promptforge cases list
promptforge storyboard "牛奶浪慢动作产品镜头" --reference milk-wave-slow-motion --format json > board.json
promptforge dry-run board.json                       # 仅分镜时 lint 为建议级，错误仍拦截
promptforge auto "牛奶浪慢动作产品镜头" --reference milk-wave-slow-motion --dry-run-gate
promptforge preview --from-json board.json --grid 9 -o grid.html   # 宫格定版 + 审核徽标
promptforge assets check-refs board.json             # 未登记的 @ID 引用退出码 1
```

完整指南（英文）：[docs/USAGE.md](docs/USAGE.md) · 配方集：[docs/COOKBOOK.md](docs/COOKBOOK.md) · MCP 细节：[docs/MCP.md](docs/MCP.md) · 路线图：[docs/ROADMAP.md](docs/ROADMAP.md) · 机制治理：[docs/mechanism-retirement-review.md](docs/mechanism-retirement-review.md)

## 功能

- 🎬 **分镜生成器** —— 一句话想法 → 带画面提示词、负面提示词、运镜、时间戳、配乐方向和英文台词的分镜表。
  - **32 种题材**，中英双语识别：治愈 · 搞笑 · 史诗 · 爱情 · 产品广告 · 教程科普 · 旅行 · 恐怖 · 儿童 · 科技 · 黑色电影 · 赛博朋克 · 纪录片 · 美食 · 运动 · 舞蹈 · 历史科普 · 剧情短剧 · 萌宠 · 解压 · 美妆穿搭 · 武侠古装 · 健身 · 知识口播 · 悬疑推理 · 科幻 · 家居装修 · 汽车 · 音乐MV · 自然风光 · 职场 · 游戏（v1.8 新增后十六种，按创作者需求证据选取；识别按关键词命中数计分，具体题材优先于泛题材）
  - **平台预设**：`short` / `douyin` / `tiktok`（9:16）、`youtube` / `bilibili`（16:9）、`square`（1:1），各带制作说明
  - **10 个故事节拍**：Hook → Setup → Build → Turn → Escalation → Detail → Reaction → Payoff → Callback → Button
  - **导出**：Markdown、JSON、**SRT 字幕**、**CSV 分镜表**
  - **素材编号（v1.1）**：每块分镜统一编号——`C01` 角色、`S01` 场景、`P01` 道具——每拍标注它用到的编号
  - **动作连续性（v1.1）**：每拍带**动作切点**（动作名、50% 进度、下一拍视角、续接点）和**首尾状态链**——第 n+1 拍的 `start_state` 与第 n 拍的 `end_state` 逐字相同（姿态、运动方向/速度、视线、呼吸/衣物动态），30 秒处接的是第 29 秒的动作，而不是每段从静止雕像重新开始；`batch` 跨段自动传递
- 🧍 **角色定妆表** —— AI 视频最大的痛点是角色跨镜头串样。生成一次锁定提示词，外加 6 张转面图和 6 张表情图提示词，贴进每个镜头。**v1.1**：锁定升级为三段式**身份锁**（@C01 令牌 + 逐项继承清单 + 禁继承清单 + 跨镜头条款），并带**动作签名**——这个角色独有的动法（重心高低、发力顺序、速度曲线、惯用侧、呼吸模式、收势习惯），锁的不只是脸，还有动作本身。
- 🛡️ **Agent Skill 体检** —— 校验 `SKILL.md` 结构，扫描硬编码密钥（OpenAI / GitHub / AWS / Google / Slack / JWT / 私钥）、危险命令、管道执行远程脚本、动态代码执行和提示词注入话术。输出 **0–100 安全分 + A–F 评级**，以及供 GitHub 代码扫描用的 **SARIF** 格式。**只读，绝不执行被检的技能。** `--full`（v1.1）把分数 + 问题 + 每条问题的具体修法合并成一个三合一输出。
- 🎥 **五段式电影感提示词** —— `promptforge cinematic "想法"` 按一线 AI 短片创作者的五段结构写可直接投喂模型（Sora / Veo / Kling / Seedance / Runway）的提示词：核心主题标签 → 带刻意瑕疵的人物与场景 → 真实相机/镜头锚定 → 呼吸感手持规则 → 逐秒分镜与留白结尾。32 个题材包和 4 张相机锚定卡都是数据文件（`src/promptforge/data/genres/`、`src/promptforge/data/cameras/`）。**v1.1**：`--format json` 输出结构化分键 JSON（镜头/主体/场景/摄影分键，音频拆 ambient/tempo/vocal_style，`dialogue.subtitles: false` 显式布尔位），`--shot N` 只生成单个镜头，题材包带**风格排除清单**，非结尾拍以 **50% 动作切点**收尾并链式衔接 start state。**`promptforge lint-prompt`** 按同一张 18 项清单给任意提示词（文本或 JSON）打分——朴素提示词通常 2/18，生成的提示词自检 18/18。
- 🔧 **提示词自动修复** —— `promptforge fix-prompt` 用同一套五段式机器重写朴素提示词，并打印修复前后的真实分数（自带示例：**0/15 → 15/15**）。
- 🌐 **HTML 分镜预览** —— `promptforge preview "想法" -o plan.html` 把分镜渲染成**一个自包含 HTML 页面**：只有内联 CSS、无任何外部资源，离线可开、单文件可分享。也能渲染已有的分镜 JSON（`--from-json`）。`--grid 6|9` 渲染可打印的**宫格定版**（3×2 / 3×3，每格含描述/相机/灯光/美术/提示词/审核六栏与审核徽标，`--review` 喂审核数据）。
- 📚 **案例技法库 + 编译干跑（v1.9）** —— 六条自家实测案例（牛奶浪、水袖、西藏女孩/日照金山、咖啡厅对白、固定杯子）结构化成六维技法（相机/灯光/构图/运动/护栏/后期）+ 实测证据，`promptforge cases list|show` 查看，`--reference` 注入 storyboard/cinematic/shotcard/auto。**编译干跑**（`promptforge dry-run`、`auto --dry-run-gate`）把全部校验器编成一道门：方言限制、18 项 lint、静态词禁令、连续性契约、N1–N5、必填字段、素材台账、孤儿字幕，任一错误即拦截生成（退出码 1），门禁拦截的 auto 包不写 `shots/*.txt`、只出报告。素材升级为类型化**注册表**（`assets register` / `assets check-refs`，`@ID` 引用未登记即硬错误）；分镜/清单/台账带 `_meta` 追溯戳（阶段、导演审核轮次 ≤2、批准位）。方法借鉴 LuoJiangYong/muse-video-skill（MIT，只学结构、实现自研，案例自家实测）；护栏本身每季度按[机制退役审查](docs/mechanism-retirement-review.md)复判去留。
- 🔒 **定妆锁 + UGC 矩阵（v2.0）** —— `character --portrait-lock` 输出穷尽锁定的定妆 JSON 提示词（每个会被模型随机化的变量都钉死具体值、缺失项锁为 "none"、guidance 4 / steps 28 固定），带去 AI 味审计；`pipeline ugc` 构建钩子×演示广告矩阵（共用一段演示、一钩一脸归因干净、单条成本走预算守卫）。动作描述里的引号词现在会触发 lint 警告（可能被模型画成画面字幕），`voice-qc --expect-gender` 增加 F0 性别 sanity 门——转写分不出男女声，每份质检报告结尾都带「必须人耳听测」提示。
- 🎞️ **动效镜头目录（v2.0）** —— `promptforge motion match board.json` 给每一拍配包装方案：24 个原创模板分六类（hook 标题、数据图表、转场章节卡、产品 UI、步骤证明、结尾 CTA），按节拍契合、中英关键词命中、题材亲和、时长窗口、首尾位置规则打分匹配，全片只用**一种 look**（13 种预设：ember-dark 黑金、clean-light、neon-grid、paper-ink、cinema-warm、mono-minimal、sunset-pop，外加 v2.3 新增的 line-boil 逐帧手绘、isometric-2-5d 等距、hud-cyber 赛博 HUD、collage 拼贴、grid-bauhaus 包豪斯、variety-caption 综艺字幕竖屏，各带四段风格卡；含色板/字体气质/动效手感；按分镜题材自动选或 `--look` 钉死）。匹配表写清 拍→模板→look→理由→待填字段；没有模板过证据线的拍拿本类兜底模板并标 `fallback: true`，绝不静默编造。`dry-run --motion table.json` 复验匹配表（模板存在、全片 look 不漂移、每拍都覆盖），任一错误即拦截。目录化匹配结构学自 Yihui 的 Motion Skill 文章，模板与打分全部原创。`motion list` / `motion looks` 可浏览目录。
- 🔌 **MCP 服务器** —— 33 个工具（分镜/定妆/体检/预览/修复/QC/字幕/镜头卡/分享卡/auto 全套包/续写/配音指导/叙事检查/预算/后端/流水线/素材台账/断点续跑，外加 v1.9 的 `list_cases`、`get_case`、`dry_run_check`、v2.0 的 `portrait_lock`、`build_ugc_matrix`、`route_genre`、`camera_moves`、v2.1 的 `motion_spec` 、v2.5 的 `camera_spec`、`lottie_export` 与 v2.6 的 `shot_spec`），stdio JSON-RPC，任何 MCP 客户端可用。仓库自带符合官方注册表 schema 的 [`server.json`](server.json) 和分宿主安装指南（[docs/MCP.md](docs/MCP.md)）。
- 🎯 **模型方言校验** —— `storyboard` / `cinematic` 加 `--model-target seedance|kling|veo|sora|muse`，按目标模型**官方文档记录的限制**校验产物（时长、画幅、参考图数量、负面词字段位置等）。不合规只打印精确警告，绝不偷偷改写输出。方言表在 `src/promptforge/data/dialects/`。
- 🏫 **Muse 六流派天花板层**（v2.0）——源自 205 条爆款词实测研究：`lint-prompt` 警告假规格（720p/24fps/约10s 天花板）、隐藏参考图依赖（含中文文件名预检）、10 秒超 3 个强动作、感官片缺声音层、词长远离流派带；`promptforge route 带货` 按目标选流派/题材，`acts` 把分镜拆成 ≤10s 幕（主体段落逐字复用+视觉符号），`verify-specs` 用 ffprobe 对账宣称规格与真实文件。
- 🪞 **真实感层（v2.4）** —— 动作没有真实流程支撑时，生成片段就会显假。八个**流程包**（美妆、烹饪、饮品、手工维修、乐器、运动、园艺、绘画）把真实活动的准备、工具上载、接触方式、渐进累积、检查修正与材质行为写成可直接进提示词的调度句（美妆包知道压粉粉扑是哑光的：按压不会扬起粉尘，颜色靠轻拍渐进、双颊要配平）。每个 Auto 镜头提示词都带流程调度块，**假感筛查**（`realism_score`，0–100）对分屏、陈列式完美布景、瞬间变装、贴色块等假感扣分，修复回路改写缺项直至过 80 分；帧 QC 新增 **Gate R** 与 `process_contact` / `fake_tells` 两项检查。命令 `promptforge realism "想法" [--prompt 文件]`，MCP 工具 `realism_check`（共 33 个工具）。
- 🎥 **参数层（v2.5）** —— 规格开始带数字，不再只靠形容词。**相机参数化**：焦距↔垂直 FOV 档位（24/35/50/85mm，filmGauge=35）、orbit/tilt、dolly（相机移动、透视变化）与 zoom（变焦、透视不变）分开声明、惯性阻尼 0.05；五段式 Camera rules 行按镜头锚点参数化生成，`lint_camera` 抓未声明的 push-in 与贴近 ±90° 的 tilt 翻转风险。**帧时间轴**：镜头帧窗口、节拍子窗口（重叠/溢出/空隙校验）、interpolate 规格（clamp/extend/wrap/identity）、弹簧收束帧数解析估算与超时 lint、通道键时间线（yaw/pitch/roll/对数 zoom/apart，t=0 完整性，whip 段重定时保长）。**动效词表**：duration+bounce 弹簧（负 bounce 过阻尼、到达时刻不变）、restDelta/restSpeed 收束判据、anticipate/backOut/lift 缓动、GSAP 命名对齐（power1–4、back overshoot 1.70158、elastic(amplitude,period)）、inertia 规格卡、stagger 规格与按距离错峰 lint、离散/连续双时钟、intensity 三元表。**物理词表**：gravityScale（1/0.16/0）、restitution/friction 带、damping 感受表，道具三型 dynamic/fixed/kinematic 跨状态链校验（松手后仍 kinematic 会悬空——lint 会报；fixed 道具位移是 error）。**技法卡**：product-reveal 节拍（翻滚→0.24s whip→微距→hold→分解→hero）与节奏 lint、爆炸分解拆解序、等距剖面 look（45°/30°、四色调）、概念映射、共享元素匹配变形——已登记为案例/look/模板，Studio 题库可直接带入。**Lottie 导出**：动效规格转 Lottie JSON（null/shape 图层、ks 关键帧、贝塞尔手柄、弹簧每 2–3 帧采样）并带结构校验。QC 采样新增切点±1 帧反转帧、规格覆盖率 ≥60% 反占位检查、读数同源 lint——18 项 QC 计数不变。命令 `promptforge camera table|spec|lint`、`promptforge lottie`；MCP 工具 `camera_spec`、`lottie_export`（共 33 个工具）。参数模型学 three.js / Motion / hairline / anatomy / anatomy-reveal（MIT）；rapier / GSAP / Remotion 只学词表方法，代码零引入。
- ⏱️ **动效设计（v2.1）** —— 运动的量化时值体系：四种人格原型（Playful 150–300ms/ease-out-back/过冲 10–20%、Premium 350–600ms/0%、Corporate 200–400ms/0–3%、Energetic 100–250ms/15–30%）、缓动与弹簧参数表、情绪→运动映射、迪士尼量化 lint（空间运动禁用 linear、交错总预算 ≤500ms、过冲预算、次级动作 30–50% 晚 50–100ms、预备动作、跟随延迟、1/3 规则、退场=入场 65–75%；v2.3 新增三条导演层警告：单镜超 2.2s 无内部节拍、死停冻结、转场未注明携带物）。每份分镜按题材自动带人格：每拍有 `motion_design` 规格、提示词里带量化动效句，续写段人格原样继承；`lint-prompt` 对 linear 运动与无时值语言的运动描述发警告，生动度评分对量化时值语言加分。命令 `promptforge motion design|apply|lint`，MCP 工具 `motion_spec`。参数体系学自 LottieFiles 的 motion-design 技能（MIT），双时钟规则学自 hairline（MIT）。
- 🧪 **回归评测** —— `promptforge eval` 跑 [`evals/cases.json`](evals/cases.json) 里的声明式用例集（119 条，含 v1.9 的 dryrun 干跑放行/拦截、case_ref 技法注入、v2.0 的 motion 匹配弧线/兜底、v2.1 的 motion_design 人格应用与量化 lint、v2.3 的三条导演层 lint、quoted-action-text 引号字幕警告），报告通过率；有用例失败时退出码非零，CI 每次推送都跑，生成器改动不会悄悄让提示词质量退步。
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
