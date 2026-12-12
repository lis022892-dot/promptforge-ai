# PromptForge AI 🔨

<!-- mcp-name: io.github.lis022892-dot/promptforge -->

**Local-first AI video toolkit: storyboard generator, character consistency sheets, Agent Skill safety checker, and an MCP server — now with optional multi-provider LLM enhancement (Grok, OpenAI, Claude, Gemini, DeepSeek, OpenRouter, or your own OpenAI-compatible endpoint).**
Works fully offline with no API key; add any provider's API key and the same storyboards get enhanced by that provider's model. Pure Python standard library, zero dependencies either way.

把一句话想法，变成能直接喂给 AI 视频工具的分镜表；把角色定妆锁死不串样；顺手还能给 Agent Skill 做带评分的安全体检。

**English** | [中文版](README.zh.md)

![CI](https://github.com/lis022892-dot/promptforge-ai/actions/workflows/ci.yml/badge.svg)
[![PyPI](https://img.shields.io/pypi/v/promptforge-video)](https://pypi.org/project/promptforge-video/)
[![Python](https://img.shields.io/pypi/pyversions/promptforge-video)](https://pypi.org/project/promptforge-video/)
[![lis022892-dot/promptforge-ai MCP server](https://glama.ai/mcp/servers/lis022892-dot/promptforge-ai/badges/score.svg)](https://glama.ai/mcp/servers/lis022892-dot/promptforge-ai)

> **Part of the Forge series** — after storyboarding, slice the long video with [ClipForge](https://github.com/lis022892-dot/clipforge).

## Auto: one line in, a production package out

**One line in. A shootable, machine-checked production package out. Zero dependencies.**

```bash
pip install promptforge-video
promptforge auto "a boy rides a bicycle carrying a girl along the sea in Japan"
```

`auto` turns one sentence into a complete package in `./promptforge-package/`:

- **Storyboard** with the @C01 identity lock, start/end state chain, 50% action cut points and the SNAP snapshot chain
- **Locks that hold across every seam (v1.5)** — the signature prop @P01 carries a structured state chain (position/holder/condition: rest → pick-up → put-back, or `--prop-fixed` for a prop that never moves), `asset_refs` is derived from the same rule the validator checks (a shot can no longer name an asset it doesn't reference), the action signature's force sequence is selectable (`--force-sequence ground|wrist|breath|hips|custom`), and continuations (`--from-board`) inherit the character lock, light list, prop chain and signature verbatim — with the previous segment's final frame named as the reference image
- **Dance genre (v1.5)** — `--genre dance --dance-style ballet|classical|kpop|latin`: choreography counted in bars of eight, every cut lands on a musical accent, hips-led dance signature, costume-motion lines, mechanics guardrails (complete limbs, five fingers, no reversed feet, no floating)
- **Per-shot generation prompts**, each lint-checked to **18/18** by an automatic lint→repair loop — five-stage structure plus compositor shot-card lights/defects, expression discipline (calm faces, no full-frame grins), a vividness layer (breathing, catchlights, secondary motion, six-field action signature), a **realism layer (v2.4)** that stages the real activity's process mechanics (preparation, tool loading, contact pattern, gradual build, check-and-adjust, material behaviour — eight process packs from makeup to cooking) and screens every prompt for fake tells (a puff that never touches the cheek, instant transformations, catalogue-perfect sets, split panels), and a **beauty close-up** on the emotion-peak shot
- 🎯 **Single-shot spec (v2.6)** — the inside of one continuous shot, specified second by second. `promptforge shotspec "<idea>" --seconds 8 --bpm 115` cuts the shot into 0.3–0.6s timecoded segments, each stating what fills the frame and the order the viewer reads it in (distance first, then the seam and the back of the hand); the camera move is written as a physical trajectory — path verbs, roll/pitch travel, motion blur that follows camera speed, near/far parallax — from five named templates (`selfie_whip_arc`, `push_orbit`, `dolly_reveal`, `whip_pan_settle`, `orbit_rise`, auto-selected from the idea); a BPM beat map lists every beat timestamp and aligns the move's turn points to the nearest beat; negatives are derived from the shot's elements (window frame → no bent frames, camera roll → no auto-leveled horizon, close fabric → no texture drift, mirror → reflection must match motion) with the generic list kept at the tail; light is written as zones the camera crosses, not a static rig. Single-shot storyboards (`--shots 1`) now carry the spec block, drop the Want/Need narrative fill for one honest shot-intent line, and pick indoor window-daylight lighting for indoor ideas instead of the exterior dusk rig. MCP `shot_spec` (33 tools).
- 🎥 **Parameter layer (v2.5)** — specs now carry numbers, not adjectives. **Parametric camera**: focal↔vertical-FOV bands (24/35/50/85mm, filmGauge=35), orbit/tilt, dolly (camera moves, perspective changes) vs zoom (focal changes, perspective stays) declared separately, inertia damping 0.05; the five-stage Camera rules line is parameterized from the lens anchor, and `lint_camera` flags undeclared push-ins and near-pole tilts. **Frame timeline**: shot frame windows, beat sub-windows (overlap/overflow/gap checks), interpolate specs (clamp/extend/wrap/identity), analytic spring settle estimates with overrun lint, and channel-key timelines (yaw/pitch/roll/log-zoom/apart, t=0 completeness, whip segments keep their length when retiming). **Motion vocabulary**: duration+bounce springs (negative bounce = overdamped, same arrival), restDelta/restSpeed settle criteria, anticipate/backOut/lift easings, GSAP name alignment (power1–4, back overshoot 1.70158, elastic(amplitude,period)), inertia cards, stagger specs with distance-order lint, discrete/continuous dual clocks, intensity triples. **Physics vocabulary**: gravityScale (1/0.16/0), restitution/friction bands, damping feel, and dynamic/fixed/kinematic prop body types checked across the state chain (a released prop that stays kinematic hovers — lint says so; a fixed prop that moves is an error). **Technique cards**: product-reveal beats (tumble → 0.24s whip → macro → hold → explode → hero) with rhythm lint, exploded teardown order, isometric section look (45°/30°, four shades), concept mapping, shared-element match morphs — registered as cases, looks and templates the Studio catalog picks up. **Lottie export**: motion specs to Lottie JSON (null/shape layers, ks keyframes, bezier handles, springs sampled every 2–3 frames) with structural validation. QC sampling adds cut±1f reversal frames, a ≥60% spec-coverage anti-placeholder check and a readings single-source lint — the 18 QC kinds are unchanged. `promptforge camera table|spec|lint`, `promptforge lottie`; MCP `camera_spec`, `lottie_export` (33 tools). Parameter models after three.js / Motion / hairline / anatomy / anatomy-reveal (MIT); rapier / GSAP / Remotion vocabulary only, zero code.
- **Dialect adaptation** for Seedance / Kling / Veo / Sora (`--model`): duration snapping to the capability card, Seedance reference roles, Kling's 2500-char compact form, separate negative-prompt files where the model wants them
- **Edit contract as data** (`edit-decisions.json`): cuts 0.3–0.5s after the climax, seam tiers, J/L sound bridges, two-pass loudness to −14 LUFS, and a grade chosen by genre mood (fresh genres stay neutral 6500K — no yellow cast)
- **Audio plan** (dialogue shots generate native synced speech with a young voice), **QC checklist** with the four-level verdict, preview + 1200×630 share card, and a **MANIFEST** recording every score and every known limit
- **`--style anime`** switches the whole package to anime craft: cel shading, clean line art, two-tone hard shadows, anime eye highlights
- **`promptforge voice-direct`** directs one dialogue line (emotion arc, stress word, pauses, pace) into a prompt-ready voice spec plus Chatterbox parameters — directed lines stop sounding flat; **`promptforge voice-qc`** measures generated takes (pitch movement in semitones, pauses, speech rate, pure-stdlib WAV analysis) and ranks them for multi-take selection
- **Narrative beat layer (v1.7)**: every storyboard now carries a **story spine** — one retellable story sentence, a shape (spine / story_circle / kishotenketsu for atmosphere films / single_reversal), want / need / obstacle (or reframe) / stakes / turn, an opening/final image mirror pair and a hook contract — plus per-shot **beat roles** with McKee value charges (+|-|0), causal links (therefore/but/and_then), information gaps, setup/payoff refs and micro-reward times. Five deterministic rules (**N1–N5**: spine completeness, single turn at 40–75% with a value flip, dead-shot + mirror check, hook gate, causality & payoff discipline) score the story 0–100 next to the 18-item prompt lint; Error findings block auto delivery in the MANIFEST. Generation works backwards (final image + turn first), two-segment 15 s films split at the Gap (seg1 opens it, seg2 closes it), and the SNAP chain carries value_charge / want_progress / open_loop across seams. Check any board with **`promptforge narrative-check`** or MCP **`narrative_check`**
- **Voice production guards (v1.6.2)**: **`promptforge voice-ref-qc`** grades a voice-cloning reference WAV (silence, clipping, SNR estimate, best 3–15 s window) with a ready/fixable/unusable verdict before you clone; every directed line carries a structured **voice-design spec** (age band, pitch range, accent, emotion arc) rendered per engine (`voice-direct --design`); an **engine license registry** (`promptforge voice-engines`) blocks non-commercial weights (CC-BY-NC, AGPL) for paid work and names cleared alternatives; MCP **`dub_plan`** fits translated lines into original timing windows with pace verdicts and QC gates
- **Production layer (v1.8)**: the shoot itself gets guardrails. A **backend registry** (`promptforge backends`) declares every generation/render backend with capabilities, dialect binding and a planning cost model (every price states its basis; projects override). A **budget guard** (`promptforge budget`) prices a storyboard shot by shot with a 1.3× retry buffer and a low–high range, then enforces estimate → reserve → reconcile against a project cap with a single-action approval threshold (default $0.50) and a reserve holdback — over-threshold or over-cap actions are refused with a readable reason, and the JSON ledger ends in a publishable cost line. **Pipeline presets** (`promptforge pipeline`) ship five production flows as data (AI short film, free-stock documentary, long-video clipping via ClipForge, podcast clips, localize + re-dub) with per-stage artifact contracts, human gates, review focus and success criteria; `pipeline validate` checks the plan before money moves. An **asset license ledger** (`promptforge assets`) records provider/license/original-URL/usage per asset and blocks publishing while provenance is missing. **Segment checkpoints** (`promptforge checkpoint`) record per-segment state with artifact SHA-256s so a failed shot resumes alone — only unfinished or checksum-stale segments re-run, at most 3 attempts each. MCP: `estimate_budget`, `list_backends`, `pipeline_info`, `check_assets`, `resume_plan`. Methods adapted from OpenMontage's budget-governance/pipeline/checkpoint discipline (AGPL-3.0 — method studied, no code copied)
- **Technique library + dry-run gate (v1.9)**: six **casebook cases** from real productions (`promptforge cases list|show`) carry structured technique (camera / lighting / composition / motion / guardrails / post) plus measured evidence; `--reference milk-wave-slow-motion` (or free text) injects a case into `storyboard` / `cinematic` / `shotcard` / `auto`. The **compilation dry run** (`promptforge dry-run`, `auto --dry-run-gate`) runs every validator — dialect limits, 18-item lint, static-word ban, continuity contracts, N1–N5, required fields, asset ledger, orphan subtitles — as one gate: any error blocks generation before money moves, and a blocked auto package withholds its shot prompts. Assets become a typed **registry** (`assets register`, `assets check-refs`): `@ID` mentions resolve against it and an unregistered mention is a hard error. `preview --grid 6|9` renders print-ready panel pages with per-panel review badges, and boards/manifests/ledgers carry a `_meta` traceability stamp (stage, director review round ≤2, approval). MCP: `list_cases`, `get_case`, `dry_run_check`. Methods adapted from LuoJiangYong/muse-video-skill (MIT — structure studied, implementation our own; cases written from our own productions). Guardrails themselves are re-judged quarterly: see the [mechanism retirement review](docs/mechanism-retirement-review.md)
- **`promptforge learn`** aggregates past packages' repairs and weak spots into generator-improvement suggestions — the tool reviews its own work

Deterministic and fully offline: the same line always produces byte-identical files. See [examples/auto-example/](examples/auto-example/) for real live + anime packages.

## Demo

**[▶ Try PromptForge Studio in your browser](https://lis022892-dot.github.io/promptforge-studio/)** — the prompt-polishing half of PromptForge as a free web tool: pick a track and a target model (Seedance / Kling / Veo / Sora), type a rough idea, get a shootable five-stage prompt with an 18-point before/after checklist. Runs 100% locally in your browser, no key, no upload.

**[▶ Watch the demo video (52s, 1280×720)](https://github.com/lis022892-dot/promptforge-ai/blob/main/docs/demo/promptforge-demo.mp4)** — a real run of the actual CLI, fully offline, no API key, no mocks. Every line of output in the video is what the tool printed on a real run:

| Time | What happens |
|---|---|
| 0:04 | `promptforge storyboard "a lone swordsman in the rain at night…"` → a 5-shot storyboard with beats, camera moves, per-shot prompts and voiceover lines |
| 0:17 | `promptforge cinematic … --genre epic --camera imax --self-check` → a 5-stage film-grade prompt (IMAX + Panavision anchor, imperfections, breath-like handheld, quiet ending), self-check **10/10** |
| 0:30 | `promptforge lint-prompt` → the naive prompt `"epic cinematic 4K video of a swordsman"` scores **0/10**; the generated cinematic prompt scores **10/10** |
| 0:42 | `promptforge storyboard … --provider auto` → no key set, so it falls back to local generation with a clear notice; set any provider key (Step 4 lists them) to enhance instead |

The video file also lives in this repo at [`docs/demo/promptforge-demo.mp4`](docs/demo/promptforge-demo.mp4).

## Made with PromptForge

Real films produced from PromptForge prompts — one sentence in, storyboard + shot prompts out, generated, edited and QC-checked with the Forge pipeline. Full gallery with playable clips and one-click "try this prompt" links: **[PromptForge Studio showcase](https://lis022892-dot.github.io/promptforge-studio/#showcase)**.

| Film | One-line idea | Measured proof |
|---|---|---|
| Golden-hour seaside (20s) | A boy rides a bicycle carrying a girl along the sea at golden hour; at a café table their hands almost touch | Two segments joined at a 50% action cut point, seam deviation **0 frames**, −14.24 LUFS / TP −1.48 |
| Tibetan girl documentary (15s, vertical) | Observational documentary: a Tibetan field recordist, @C01 identity lock | Identity held across head turns, looking down and a hand passing the face; seam deviation **0 frames**, −13.92 LUFS |
| Seaside bike, anime (17.9s) | Anime boy rides a bicycle carrying a girl along the sea in Japan, summer | Correct bicycle mechanics frame-checked, beauty close-up finale, 1920×1080 |

Every case ships its prompt, its edit-decisions table and its QC numbers — the same artifacts `promptforge auto` writes for your idea.

## Building with Grok

PromptForge is built to work **with Grok**: the local generator produces a deterministic storyboard skeleton (beats, camera moves, timestamps, platform presets), and the optional **Grok provider** sends that skeleton to a Grok model on the [xAI API](https://docs.x.ai) to rewrite every shot's visual prompt and English voiceover line — richer, more specific prompts, same structure.

- **API**: xAI's OpenAI-compatible API, base URL `https://api.x.ai/v1`, endpoint `/chat/completions`, called with nothing but `urllib` from the standard library.
- **Model**: `grok-4.7` by default (the flagship Grok model in the official xAI docs). Override with `--model` or the `PROMPTFORGE_GROK_MODEL` environment variable.
- **Key handling**: the key is read *only* from the `XAI_API_KEY` environment variable. It is never hard-coded, never written to a file, and never printed.
- **Offline fallback**: no key, or any API error → you get the local offline storyboard plus a clear notice on stderr. Nothing breaks.

```bash
# 1) Get a key at https://console.x.ai and export it (never commit it)
export XAI_API_KEY="xai-..."        # PowerShell: $env:XAI_API_KEY = "xai-..."

# 2) Enhance a storyboard with Grok
promptforge storyboard "a funny cat chef" --provider grok
promptforge storyboard "一只小羊在海边看日落的治愈日常" --provider grok --model grok-4.7 --format json

# 3) No key set? It still works — local generation, with a fallback notice
promptforge storyboard "a funny cat chef" --provider grok
```

The MCP tools accept the same options: pass `"provider": "grok"` (and optionally `"model"`) to `make_storyboard` or `storyboard_srt`, with `XAI_API_KEY` set in the MCP server's environment.

## Multi-provider support

Grok is the headline provider (see above), but the same enhancement layer speaks to six more providers — each implemented against that vendor's official docs, still with nothing but `urllib`:

| Provider (`--provider`) | API key env var | Default model | Wire format | Get a key |
|---|---|---|---|---|
| `grok` | `XAI_API_KEY` | `grok-4.7` | xAI, OpenAI-compatible (`https://api.x.ai/v1`) | [console.x.ai](https://console.x.ai) |
| `openai` | `OPENAI_API_KEY` | `gpt-6.2-astra` | OpenAI Chat Completions | [platform.openai.com/api-keys](https://platform.openai.com/api-keys) |
| `claude` | `ANTHROPIC_API_KEY` | `claude-opus-5-5` | Anthropic Messages API (native format) | [console.anthropic.com](https://console.anthropic.com/settings/keys) |
| `gemini` | `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) | `gemini-4-carbon` | Gemini `generateContent` (native format) | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) |
| `deepseek` | `DEEPSEEK_API_KEY` | `deepseek-chat` | OpenAI-compatible | [platform.deepseek.com](https://platform.deepseek.com/api_keys) |
| `openrouter` | `OPENROUTER_API_KEY` | `openai/gpt-4o` | OpenAI-compatible (many models, one key) | [openrouter.ai/keys](https://openrouter.ai/keys) |
| `custom` | `PROMPTFORGE_CUSTOM_API_KEY` | — (set one, see below) | Any OpenAI-compatible endpoint | your own endpoint |

```bash
# Use whichever key you have
export ANTHROPIC_API_KEY="sk-ant-..."
promptforge storyboard "a funny cat chef" --provider claude

# Or let PromptForge pick: first key found wins, in this fixed priority:
#   grok → openai → claude → gemini → deepseek → openrouter → custom
promptforge storyboard "a funny cat chef" --provider auto

# Any OpenAI-compatible endpoint (local server, gateway, another vendor):
export PROMPTFORGE_CUSTOM_BASE_URL="https://llm.example.com/v1"
export PROMPTFORGE_CUSTOM_API_KEY="..."          # optional if your endpoint needs none
export PROMPTFORGE_CUSTOM_MODEL="my-model"       # or pass --model
promptforge storyboard "a funny cat chef" --provider custom
```

Rules that hold for **every** provider:

- **Model choice**: `--model` wins, then `PROMPTFORGE_<PROVIDER>_MODEL` (e.g. `PROMPTFORGE_OPENAI_MODEL`), then the default in the table.
- **Keys are env-only**: never hard-coded, never written to a file, never printed — error messages are even scrubbed of the key before they reach you.
- **Fallback**: no key, an HTTP/network error, or an unusable reply → the local offline storyboard plus a clear notice on stderr. The local skeleton (beats, camera, timestamps) is never changed by a provider; the model only rewrites the prompts, voiceover lines and music direction.
- **MCP**: the same `provider` / `model` arguments work on `make_storyboard` and `storyboard_srt`, including `"auto"`.

> Honest note: the provider clients are covered by mocked-network unit tests (request construction, native-format parsing for Claude/Gemini, fallbacks, key-leak assertions). No live paid API call is made by the test suite.

## Why this, why now (Dec 2026)

GitHub Trending in December 2026 is dominated by three things:

1. **Agent Skills** — reusable `SKILL.md` packs are the new extension format for coding agents.
2. **MCP servers** — one protocol so Claude Code, Cursor, Gemini CLI and Copilot can all call the same tools.
3. **AI short-video tooling** — local-first video creation tools are breakout hits.

PromptForge sits exactly at that intersection — and unlike most of them, it runs **fully offline with zero dependencies**, so you can read every line before you trust it.

## Features

- 🎬 **Storyboard generator** — one-line idea → shot list with visual prompt, negative prompt, camera move, timestamps, music direction and an English voiceover line per shot.
  - **32 genres**, bilingual detection (EN / 中文): healing 治愈 · comedy 搞笑 · epic 史诗 · romance 爱情 · product 产品广告 · education 教程科普 · travel 旅行 · horror 恐怖 · kids 儿童 · tech 科技 · noir 黑色电影 · cyberpunk 赛博朋克 · documentary 纪录片 · food 美食 · sports 运动 · dance 舞蹈 · history 历史科普 · drama 剧情短剧 · pets 萌宠 · asmr 解压 · beauty 美妆穿搭 · wuxia 武侠古装 · fitness 健身 · knowledge 知识口播 · mystery 悬疑推理 · scifi 科幻 · home 家居装修 · cars 汽车 · music 音乐MV · nature 自然风光 · workplace 职场 · gaming 游戏 (v1.8 adds the last sixteen, chosen by creator-demand evidence; detection scores key hits so a specific pack outranks a generic one)
  - **Platform presets**: `short` / `douyin` / `tiktok` (9:16), `youtube` / `bilibili` (16:9), `square` (1:1), each with production notes
  - **10 story beats**: Hook → Setup → Build → Turn → Escalation → Detail → Reaction → Payoff → Callback → Button
  - **Asset numbering (v1.1)**: every board numbers its assets once — `C01` character, `S01` scene, `P01` prop — and each shot references the ids it uses
  - **Motion continuity (v1.1)**: every shot carries an **action cut point** (action, 50% progress, next viewpoint, resume point) and a **start/end state chain** — `start_state` of shot *n+1* is the `end_state` of shot *n*, verbatim (posture, motion direction/speed, gaze, breath & fabric), so a 30-second piece continues second 29's movement instead of resetting from a statue every clip. `batch` chains both across segments automatically
  - **Snapshot chain (v1.3)**: every shot boundary is a named snapshot — shot *n* ends at `SNAP-{n:02d}`, shot *n+1* starts there, the tail frame names the final one, and `batch` carries the name across segments (`<slug>/SNAP-NN`). Continuity stops being a vibe and becomes a frame-by-frame checkable contract (see frame QC below)
  - **Exports**: Markdown, JSON, **SRT subtitles**, **CSV shot list**
- 🧍 **Character consistency sheets** — the #1 AI-video pain is a character drifting between shots. Generate a lock prompt once, plus 6 turnaround and 6 expression prompts, and paste it into every shot. **v1.1**: the lock is a three-part **identity lock** (@C01 token + itemised inherit list + do-not-inherit list + cross-shot clause) and carries an **action signature** — the character's unique way of moving (centre of gravity, force sequence, speed curve, dominant side, breath pattern, settle habit) — so shots share not just a face but a movement.
- 🛡️ **Agent Skill checker** — parses `SKILL.md` frontmatter and scans for hard-coded keys (OpenAI / GitHub / AWS / Google / Slack / JWT / private keys), destructive commands, pipe-to-shell installs, dynamic code execution and prompt-injection phrases. v0.3 (v1.7.1, learned from OpenClaw's skill model) adds name/folder consistency, declared-vs-actual requirements (binaries, env vars), a network egress inventory, binary/symlink payload detection, hidden-unicode detection, and unpinned download-and-run checks. Returns a **0–100 safety score with an A–F grade**, plus **SARIF** output for GitHub code scanning. **Read-only: it never executes the skill.** `--full` (v1.1) merges score + issues + a concrete fix per issue into one three-in-one output.
- 🎥 **Cinematic 5-stage prompt builder** — `promptforge cinematic "idea"` writes model-ready video prompts (Sora / Veo / Kling / Seedance / Runway) in the five-stage structure used by top AI-short-film creators: core-theme tags → character & scene with deliberate imperfections → real camera/lens anchoring (IMAX + Panavision C-series, ARRI Alexa 65, anamorphic, 16mm) → breath-like handheld camera rules → per-second storyboard beats with an empty ending, production-audio-only rule and no-readable-text guardrails. Thirty-two genre packs and four camera anchor cards, all data files (`src/promptforge/data/genres/`, `src/promptforge/data/cameras/`; v0.9 adds noir, cyberpunk, documentary, food and sports). **v1.1**: `--format json` emits the same prompt as structured keys (shot / subject / scene / cinematography, audio split into ambient/tempo/vocal_style, `dialogue.subtitles: false` as an explicit boolean) for Veo-style JSON workflows, `--shot N` emits a single shot with full stage context, genre packs carry **style-exclusion lists**, and non-final beats end on **50% action cut points** with chained start states. **v1.3**: beats name their **snapshots** (SNAP-00…SNAP-03, also in JSON), `--variant pov|talking-head` covers strict first-person and lens-facing lip-sync formats, `--dialogue` scripts spoken lines, and `--character` adds a **reference-scope declaration** (what the reference image may and may not contribute). **`promptforge lint-prompt`** scores any prompt (text or JSON) against the 18-item checklist — naive prompts score 2/18; a generated one self-checks at 18/18.
- 🔧 **Prompt auto-fix** — `promptforge fix-prompt "epic cinematic 4K video of a swordsman…"` rebuilds a naive prompt with the same five-stage machinery and reports the real lint scores on both sides (the bundled example: **2/18 → 18/18**). Genre auto-detects; vertical prompts stay vertical.
- 🌐 **HTML storyboard preview** — `promptforge preview "idea" -o plan.html` renders a storyboard as **one self-contained HTML page**: shot cards with timestamps, camera, full prompts and voiceover, inline CSS only, no external resources — opens offline, shares as a single file. Also renders an existing storyboard JSON (`--from-json`). Add `--share-card` for the fixed **1200×630 poster version** (title, stats, shot timeline, longest-shot spotlight) — screenshot it and post it. Add `--grid 6` or `--grid 9` for print-ready **panel pages** (3×2 / 3×3; each panel: description, camera, lighting, art direction, prompt, review badge — feed badges with `--review review.json`)
- 🎬 **Shot cards (v1.3)** — `promptforge shotcard "idea" --genre noir` builds a compositor's shot-card prompt in the order that makes AI images stop looking fake: character lock → **light list** (setting, key light, every point source named, no unnamed fill) → **imperfection list** (2–3 of the five defect families: light, lens, medium, focus, air) → blocking, plus a style-anchor line and a capture-clean/add-grain-in-post note. Thirty-two genre lighting rigs; `--defects`, `--key-light`, `--point`, `--character-json` overrides; `--quickref` maps an effect (halation, flare, bokeh…) to the light you must place first and the sentence to write. Lights come before defects because almost every defect is caused by light. Reference-prompt hunting grounds are mapped in [docs/PROMPT-SOURCES.md](docs/PROMPT-SOURCES.md).
- ✅ **Post-generation frame QC (v1.3)** — `promptforge qc board.json` turns a storyboard into a per-shot checklist generated from the plan itself: first frame vs start snapshot, last frame vs end snapshot + 50% cut point, identity assets, snapshot continuity, guardrails, voiceover. Fill in `pass`/`fail`/`na` observations (by eye or with a vision agent) and `--observations` scores them into a four-level verdict (**ready / post_fix / regenerate_segment / reject**) with the exact regenerate and post-fix lists; observations may carry notes, and every report lists what frame QC cannot verify (audio, lip-sync, motion smoothness); unfilled checks never pass silently, and a broken plan is reported before any frame is judged. Cinematic beats and JSON carry the same `SNAP-NN` ids.
- 💬 **Word-timed subtitles (v1.3)** — `promptforge subtitles transcript.json` consumes the **WhisperX output contract** (word-level timestamps from forced alignment, per-word confidence scores, `SPEAKER_00` diarization labels — WhisperX itself stays an external, optional upstream; nothing is imported) and regroups words into production cues: hard breaks on speaker changes, sentence ends and silences; soft limits on characters, duration and reading speed, breaking at commas first. Unalignable words are interpolated and flagged, low-confidence cues are marked, and `--format json` preserves the full word contract for karaoke highlights and word-snapped clip boundaries. Plain Whisper segment JSON degrades gracefully.
- 🎞️ **Motion catalog (v2.0)** — `promptforge motion match board.json` gives every shot a packaging plan: 24 original templates in six categories (hook titles, data charts, chapter cards, product UI, steps/proof, end CTA) matched by beat fit, bilingual keyword hits, genre affinity, duration window and first/last position rules, all under **one whole-film look** (13 presets: ember-dark, clean-light, neon-grid, paper-ink, cinema-warm, mono-minimal, sunset-pop, plus v2.3's line-boil, isometric-2-5d, hud-cyber, collage, grid-bauhaus and variety-caption, each with a four-segment style card — palette + type voice + motion feel; chosen from the board genre or pinned with `--look`). The match table says shot → template → look → reason → fields to fill; a shot with no template clearing the evidence floor gets its category fallback, flagged `fallback: true`, never a silent invention. `dry-run --motion table.json` re-validates the table (template exists, look never drifts mid-film, every shot covered) and blocks on any error. Catalog-matching structure studied from Yihui's Motion Skill write-up; templates and scoring are original. Browse with `motion list` / `motion looks`.
- 🪞 **Realism layer (v2.4)** — generated clips read as fake when the action has no real-world process behind it. Eight **process packs** (makeup, cooking, drinks, crafts, instruments, sports, gardening, painting) encode how the real activity actually goes — preparation, tool loading, contact pattern, gradual build, check-and-adjust, material behaviour — as prompt-ready staging sentences (the makeup pack knows a pressed-powder puff is matte: no powder cloud ever escapes it, colour builds over light pats and both cheeks get matched). Every Auto shot prompt carries the staging block, a **fake-tell screen** (`realism_score`, 0–100) penalises split panels, catalogue-perfect sets, instant transformations and painted-on patches, and a repair loop rewrites misses until the score clears 80. Frame QC gains **Gate R** plus `process_contact` / `fake_tells` checks. `promptforge realism "idea" [--prompt file]`; MCP `realism_check` (33 tools).
- ⏱️ **Motion design (v2.1)** — quantified timing for how things move: four personalities (playful 150–300 ms / ease-out-back / 10–20% overshoot; premium 350–600 ms / 0%; corporate 200–400 ms / 0–3%; energetic 100–250 ms / 15–30%), easing and spring tables, an emotion-to-motion map, and a Disney-quantified lint (linear-spatial ban, stagger ≤500 ms, overshoot budgets, secondary motion 30–50% at 50–100 ms, anticipation, follow-through, 1/3 rule, exits at 65–75% of entrances; v2.3 adds director warnings: beat-gap past 2.2 s without an internal beat, dead-stop holds, and transitions that don't name their carrier). Every storyboard carries its genre's personality: each shot gets a `motion_design` spec plus a quantified motion sentence in the prompt, continuations inherit the personality verbatim, `lint-prompt` warns on linear movement and timing-free motion text, and the vividness screen pays for quantified timing language. `promptforge motion design|apply|lint`; MCP `motion_spec`. Parameter system after LottieFiles' motion-design skill (MIT), dual-clock rule from hairline (MIT).
- 🔌 **MCP server** — 33 tools (`make_storyboard`, `storyboard_srt`, `make_character_sheet`, `check_skill`, `preview_storyboard`, `fix_prompt`, `qc_storyboard`, `make_subtitles`, `make_shot_card`, `share_card`, `auto_package`, `continue_storyboard`, `direct_voice`, `reference_qc`, `dub_plan`, `narrative_check`, `estimate_budget`, `list_backends`, `pipeline_info`, `check_assets`, `resume_plan`, plus v1.9 `list_cases`, `get_case`, `dry_run_check`, v2.0 `portrait_lock`, `build_ugc_matrix`, `route_genre`, `camera_moves`, v2.1 `motion_spec`, v2.5 `camera_spec`, `lottie_export`, and v2.6 `shot_spec`) over stdio JSON-RPC, ready for any MCP client. The repo ships a Registry-ready [`server.json`](server.json) (official MCP Registry schema) and per-host install guides in [docs/MCP.md](docs/MCP.md).
- 🎯 **Model dialect validation** — `--model-target seedance|kling|veo|sora|muse` on `storyboard` / `cinematic` validates output against the target model's *documented* limits (Seedance: 4–15 s generations, `@Image 1` reference roles, ≤9/≤3/≤3 reference files; Kling: 16:9/9:16/1:1 only, 2,500-char prompt cap, negatives in the separate `negative_prompt` field; Veo 3.1: discrete 4/6/8 s lengths, 16:9/9:16 only, negatives in the `negativePrompt` parameter; Sora 2: discrete 4/8/12/16/20 s `seconds` parameter, no negative field — steer positively). Violations print precise warnings; output is never silently rewritten. Dialect sheets live in `src/promptforge/data/dialects/`.
- 🏫 **Six-school Muse ceiling layer** (v2.0) — from a 205-prompt empirical study: `lint-prompt` warns on fake specs Muse ignores (720p/24fps/~10s ceiling), hidden reference-image dependence (+ ASCII filename preflight), >3 strong actions per 10s, missing sound layers in sensory prompts, and prompt lengths far outside the genre school's measured band; `promptforge route 带货` routes goals to schools/genres, `acts` splits boards into ≤10s acts with verbatim subject + visual symbol, and `verify-specs` ffprobe-checks claimed vs actual specs on real files.
- 🔒 **Portrait lock + UGC matrix** (v2.0) — `character --portrait-lock` emits an exhaustively locked portrait JSON prompt (every randomizable variable pinned to a concrete value, absences locked as "none", guidance 4 / steps 28 fixed) with a de-slop audit; `pipeline ugc` builds a hook×demo ad matrix (one shared demo, one locked face per hook so attribution stays clean, per-video cost via the budget guard). Quoted words inside action descriptions now raise a lint warning (they can render as literal on-screen text), and `voice-qc --expect-gender` adds an F0 gender sanity gate — transcription cannot tell male from female voices, so every QC report ends with a listen-test-required note.
- 🧪 **Regression evals** — `promptforge eval` runs the declarative case suite (119 cases over storyboard / cinematic / lint / fix / dialects / batch / qc / subtitles / shotcard / narrative / dryrun / case_ref / motion / motion_design: score ranges, required phrases, warning triggers, QC verdicts, cue regrouping, shot-card section order, narrative beat verdicts, dry-run release verdicts, case-technique injection, motion match arcs and fallbacks, motion personality application and quantified lint verdicts) and reports a pass rate; the cases ship inside the package, so it works right after `pip install` from any directory (a repo checkout's [`evals/cases.json`](evals/cases.json) takes precedence, and a sync test keeps the two copies identical); a failing case exits non-zero, and CI runs the suite on every push, so generator changes can't silently regress prompt quality.
- 🗂️ **Batch / project mode** — `promptforge batch project.json -o out/ --cinematic` turns a manifest (JSON or a Markdown list, per-item overrides after a `|` suffix) into a folder of storyboards: Markdown + JSON per item, optional cinematic prompts, an `index.html` browsing page and an `index.json` summary. One bad item is recorded and skipped; a malformed file stops the run. **v1.1**: segments chain — each segment's opening is generated from the previous segment's cut point and final end state, and broken state links are auto-repaired and recorded.
- ⚖️ **Compare** — `promptforge compare "idea"` puts the local storyboard and the cinematic prompt side by side (size, lint scores, what each carries, when to use which). Fully offline.
- 🧩 **Also an Agent Skill** — [`skills/promptforge/SKILL.md`](skills/promptforge/SKILL.md) plus `.claude-plugin/` manifests package PromptForge for Claude Code / agent hosts; the skill passes PromptForge's own checker at **100/100 (grade A)**.
- 🤖 **Multi-provider LLM enhancement (optional)** — `--provider grok|openai|claude|gemini|deepseek|openrouter|custom|auto` enhances storyboards with the model of your choice (see [Building with Grok](#building-with-grok) and [Multi-provider support](#multi-provider-support)). Off by default; automatic local fallback without a key.
- 📦 **Zero dependencies** — Python 3.10+ standard library only, including every provider API client (`urllib`).

## Quick start

```bash
pip install promptforge-video

# (from a source checkout instead: pip install -e .)

# 1) Storyboard (add --platform youtube, --format srt|csv|json as needed)
promptforge storyboard "一只小羊在海边看日落的治愈日常" --seconds 25 --shots 5

# 2) Character consistency sheet
promptforge character "Mooncurl" "cream-yellow lamb, two moon curls on head" "mint moon pajamas, orange scarf"

# 3) Check an Agent Skill before you install it
promptforge check-skill examples/demo-skill
promptforge check-skill ~/.claude/skills/some-skill-you-downloaded --format text

# 4) Run as an MCP server
promptforge mcp

# 5) Optional: enhance with an LLM provider (needs that provider's key, see above)
promptforge storyboard "a funny cat chef" --provider grok     # or openai / claude / gemini / …
promptforge storyboard "a funny cat chef" --provider auto     # first key found wins

# 6) Share the plan as one self-contained HTML page (or the 1200x630 poster)
promptforge preview "a funny cat chef" -o plan.html
promptforge preview "a funny cat chef" --share-card -o card.html

# 7) Rescue a naive prompt (prints before/after lint scores + the fixed prompt)
promptforge fix-prompt "epic cinematic 4K video of a cat chef, stunning"

# 8) Compare the two artefacts, and check a prompt against a model's real limits
promptforge compare "a funny cat chef"
promptforge cinematic "a swordsman in the rain" --duration 25 --model-target seedance   # warns: 25s > 15s per generation
promptforge cinematic "a lighthouse at dusk" --duration 5 --model-target veo            # warns: 5s is not a Veo length (4/6/8)

# 9) Run the regression eval suite (also runs in CI)
promptforge eval

# 10) Batch mode: a whole series from one manifest
promptforge batch project.json -o out/ --cinematic

# 11) Frame-check generated clips against the plan (snapshots SNAP-00..SNAP-NN)
promptforge storyboard "a funny cat chef" --format json > board.json
promptforge qc board.json                                  # the checklist
promptforge qc board.json --observations obs.json          # -> ready / post_fix / regenerate_segment / reject

# 12) Subtitle cues from a WhisperX transcript (word timings + speakers)
promptforge subtitles transcript.json --speaker-labels

# 13) A compositor shot card: lights first, then imperfections
promptforge shotcard "a swordsman in the rain" --genre noir
promptforge shotcard --quickref   # effect -> light to place -> sentence to write

# 14) Case technique library + compilation dry run (v1.9)
promptforge cases list
promptforge storyboard "a slow-motion milk wave product shot" --reference milk-wave-slow-motion --format json > board.json
promptforge dry-run board.json                       # board-only: lint advisory, errors block
promptforge auto "a slow-motion milk wave product shot" --reference milk-wave-slow-motion --dry-run-gate
promptforge dry-run promptforge-package/storyboard.json --prompts promptforge-package   # strict over compiled prompts
promptforge preview --from-json board.json --grid 9 -o grid.html   # print-ready panels + review badges
promptforge assets register --registry registry.json --type product --label "ivory milk wave hero" --reference-path refs/milk.png
promptforge assets check-refs board.json             # unregistered @ID mentions exit 1
```

Full guide: [docs/USAGE.md](docs/USAGE.md) · **Recipes: [docs/COOKBOOK.md](docs/COOKBOOK.md)** · MCP details: [docs/MCP.md](docs/MCP.md) · What's next: [docs/ROADMAP.md](docs/ROADMAP.md) · Guardrail governance: [docs/mechanism-retirement-review.md](docs/mechanism-retirement-review.md)

MCP client config:

```json
{
  "mcpServers": {
    "promptforge": { "command": "promptforge", "args": ["mcp"] }
  }
}
```

## Example output (abridged)

```text
# Storyboard: a funny cat chef
- Genre: comedy | Platform: short (9:16) | Total: 25s
| 1 | Hook | 0.0–5.0s | quick zoom-in |
## Shot 1 — Hook (5.0s)
- Prompt: `a funny cat chef, beat: hook, bright daylight, exaggerated expressions, quick cuts, ...`
- Negative: `extra fingers, deformed hands, face changing between shots, flicker, watermark, ...`

Skill check: Score: 100/100 (grade A) — OK
```

## Examples

Real runs, not mock-ups — every file in [examples/](examples/README.md) is actual CLI output, with the exact command that produced it:

- [storyboard-example.md](examples/storyboard-example.md) — a complete 5-shot storyboard (rain-soaked swordsman), now in the input → output → breakdown format, indexed in [examples/index.json](examples/index.json)
- [cinematic-example.txt](examples/cinematic-example.txt) — a complete five-stage cinematic prompt, self-check 18/18
- [preview-example.html](examples/preview-example.html) — the same storyboard as a self-contained HTML page (open it in a browser)
- [fix-prompt-example.md](examples/fix-prompt-example.md) — a naive prompt rebuilt by `fix-prompt`: lint 2/18 → 18/18

Ten end-to-end workflows built from these commands live in the [Cookbook](docs/COOKBOOK.md) — including the half-action cut (recipe 9) and the action-signature + state-chain recipe (recipe 10) for stitching long videos without the "reset" feel. Real failure modes — bad prompts, the exact lint/dialect findings and their repaired scores — are collected in the [failure → fix case library](docs/failure-cases.md).

## Safety & legality

- **Defensive and creative tooling only**: it generates prompts and *detects* risky patterns. No scraping, no account automation, no engagement manipulation, no voice/face cloning, no bypass of any platform rule. See [SECURITY.md](SECURITY.md).
- All sample content is original. MIT licensed — use it, fork it, ship it.

## Roadmap

- [x] Genre packs: product, education, travel, horror, kids, tech
- [x] Character consistency sheets
- [x] SRT / CSV export, SARIF output, safety scoring
- [x] Grok / xAI API integration: OpenAI-compatible endpoint (`https://api.x.ai/v1`) for richer, Grok-enhanced storyboards (bring your own `XAI_API_KEY`, off by default, local fallback)
- [x] Multi-provider support: OpenAI, Claude (Messages API), Gemini (generateContent), DeepSeek, OpenRouter and custom OpenAI-compatible endpoints, plus an `auto` mode that picks the first configured key
- [x] HTML storyboard preview page (`promptforge preview`), prompt auto-fix (`promptforge fix-prompt`), examples library and cookbook
- [x] Model dialect layer v1 (Seedance + Kling validation), `promptforge compare`, MCP `server.json` + per-host install guides, Agent Skill packaging (`skills/promptforge/` + `.claude-plugin/`)
- [x] PyPI release pipeline: full packaging metadata, a Trusted Publishing (OIDC, token-less) workflow that publishes on GitHub Release, and build/wheel smoke checks — see [docs/RELEASING.md](docs/RELEASING.md). *Live since v0.9.1: [pypi.org/project/promptforge-video](https://pypi.org/project/promptforge-video/) — `pip install promptforge-video`.*
- [x] Regression eval suite (`promptforge eval`, 22 declarative cases, wired into CI), dialect layer v2 (Veo + Sora), and genre packs as data files (`src/promptforge/data/genres/` + `index.json`)
- [x] Batch / project-file mode (`promptforge batch`), five more genre packs (noir, cyberpunk, documentary, food, sports — 15 total), a [failure → fix case library](docs/failure-cases.md) with tool-verified scores, and the eval suite grown to 31 cases including a batch kind

The forward backlog — v1.0 release criteria (PyPI listing, MCP Registry submission, shot recipe cards, check-skill spec checks) and long-term — lives in [docs/ROADMAP.md](docs/ROADMAP.md).

## Use it as an Agent Skill

```bash
/plugin marketplace add lis022892-dot/promptforge-ai   # in Claude Code
/plugin install promptforge@promptforge-ai
```

…or copy `skills/promptforge/` into your host's skills directory. The
skill teaches the agent every command above (and the key-safety rules:
keys only from the environment, never through chat).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Run the tests before you push (602 tests + 98 eval cases at v1.9):

```bash
python -m pytest tests/ -q
promptforge eval
```

## Changelog

See [CHANGELOG.md](CHANGELOG.md). Current version: **1.9.0**.

## License

MIT © 2026 PromptForge Contributors
