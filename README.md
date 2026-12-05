# PromptForge AI 🔨

**Local-first AI video toolkit: storyboard generator, character consistency sheets, Agent Skill safety checker, and an MCP server — now with optional Grok (xAI) enhancement.**
Works fully offline with no API key; add a Grok API key and the same storyboards get enhanced by a Grok model. Pure Python standard library, zero dependencies either way.

把一句话想法，变成能直接喂给 AI 视频工具的分镜表；把角色定妆锁死不串样；顺手还能给 Agent Skill 做带评分的安全体检。

![CI](https://github.com/lis022892-dot/promptforge-ai/actions/workflows/ci.yml/badge.svg)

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

## Why this, why now (Dec 2026)

GitHub Trending in December 2026 is dominated by three things:

1. **Agent Skills** — reusable `SKILL.md` packs are the new extension format for coding agents.
2. **MCP servers** — one protocol so Claude Code, Cursor, Gemini CLI and Copilot can all call the same tools.
3. **AI short-video tooling** — local-first video creation tools are breakout hits.

PromptForge sits exactly at that intersection — and unlike most of them, it runs **fully offline with zero dependencies**, so you can read every line before you trust it.

## Features

- 🎬 **Storyboard generator** — one-line idea → shot list with visual prompt, negative prompt, camera move, timestamps, music direction and an English voiceover line per shot.
  - **10 genres**, bilingual detection (EN / 中文): healing 治愈 · comedy 搞笑 · epic 史诗 · romance 爱情 · product 产品广告 · education 教程科普 · travel 旅行 · horror 恐怖 · kids 儿童 · tech 科技
  - **Platform presets**: `short` / `douyin` / `tiktok` (9:16), `youtube` / `bilibili` (16:9), `square` (1:1), each with production notes
  - **10 story beats**: Hook → Setup → Build → Turn → Escalation → Detail → Reaction → Payoff → Callback → Button
  - **Exports**: Markdown, JSON, **SRT subtitles**, **CSV shot list**
- 🧍 **Character consistency sheets** — the #1 AI-video pain is a character drifting between shots. Generate a lock prompt once, plus 6 turnaround and 6 expression prompts, and paste it into every shot.
- 🛡️ **Agent Skill checker** — validates `SKILL.md` frontmatter and scans for hard-coded keys (OpenAI / GitHub / AWS / Google / Slack / JWT / private keys), destructive commands, pipe-to-shell installs, dynamic code execution and prompt-injection phrases. Returns a **0–100 safety score with an A–F grade**, plus **SARIF** output for GitHub code scanning. **Read-only: it never executes the skill.**
- 🎥 **Cinematic 5-stage prompt builder** — `promptforge cinematic "idea"` writes model-ready video prompts (Sora / Veo / Kling / Seedance / Runway) in the five-stage structure used by top AI-short-film creators: core-theme tags → character & scene with deliberate imperfections → real camera/lens anchoring (IMAX + Panavision C-series, ARRI Alexa 65, anamorphic, 16mm) → breath-like handheld camera rules → per-second storyboard beats with an empty ending, production-audio-only rule and no-readable-text guardrails. Ten genre packs. **`promptforge lint-prompt`** scores any prompt against the 10-item checklist — a naive "epic cinematic 4K stunning" prompt scores 3/10; a generated one self-checks at 10/10.
- 🔌 **MCP server** — 4 tools (`make_storyboard`, `storyboard_srt`, `make_character_sheet`, `check_skill`) over stdio JSON-RPC, ready for any MCP client.
- 🤖 **Grok provider (optional)** — `--provider grok` enhances storyboards with a Grok model via the xAI API (see [Building with Grok](#building-with-grok)). Off by default; automatic local fallback without a key.
- 📦 **Zero dependencies** — Python 3.10+ standard library only, including the Grok API client (`urllib`).

## Quick start

```bash
pip install -e .

# 1) Storyboard (add --platform youtube, --format srt|csv|json as needed)
promptforge storyboard "一只小羊在海边看日落的治愈日常" --seconds 25 --shots 5

# 2) Character consistency sheet
promptforge character "Mooncurl" "cream-yellow lamb, two moon curls on head" "mint moon pajamas, orange scarf"

# 3) Check an Agent Skill before you install it
promptforge check-skill examples/demo-skill
promptforge check-skill ~/.claude/skills/some-skill-you-downloaded --format text

# 4) Run as an MCP server
promptforge mcp

# 5) Optional: enhance with Grok (needs XAI_API_KEY, see "Building with Grok")
promptforge storyboard "a funny cat chef" --provider grok
```

Full guide: [docs/USAGE.md](docs/USAGE.md) · MCP details: [docs/MCP.md](docs/MCP.md)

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

## Safety & legality

- **Defensive and creative tooling only**: it generates prompts and *detects* risky patterns. No scraping, no account automation, no engagement manipulation, no voice/face cloning, no bypass of any platform rule. See [SECURITY.md](SECURITY.md).
- All sample content is original. MIT licensed — use it, fork it, ship it.

## Roadmap

- [x] Genre packs: product, education, travel, horror, kids, tech
- [x] Character consistency sheets
- [x] SRT / CSV export, SARIF output, safety scoring
- [x] Grok / xAI API integration: OpenAI-compatible endpoint (`https://api.x.ai/v1`) for richer, Grok-enhanced storyboards (bring your own `XAI_API_KEY`, off by default, local fallback)
- [ ] HTML storyboard preview page

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Run the tests before you push:

```bash
python -m pytest tests/ -q
```

## Changelog

See [CHANGELOG.md](CHANGELOG.md). Current version: **0.3.0**.

## License

MIT © 2026 PromptForge Contributors
