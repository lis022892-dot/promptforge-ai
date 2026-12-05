# PromptForge AI 🔨

**Local-first AI video toolkit: storyboard generator, character consistency sheets, Agent Skill safety checker, and an MCP server.**
No API key. No network. No model download. Pure Python standard library.

把一句话想法，变成能直接喂给 AI 视频工具的分镜表；把角色定妆锁死不串样；顺手还能给 Agent Skill 做带评分的安全体检。

![CI](https://github.com/lis022892-dot/promptforge-ai/actions/workflows/ci.yml/badge.svg)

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
- 🔌 **MCP server** — 4 tools (`make_storyboard`, `storyboard_srt`, `make_character_sheet`, `check_skill`) over stdio JSON-RPC, ready for any MCP client.
- 📦 **Zero dependencies** — Python 3.10+ standard library only.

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
- [ ] Optional OpenAI-compatible endpoint for richer storyboards (bring your own key, off by default)
- [ ] HTML storyboard preview page

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Run the tests before you push:

```bash
python -m pytest tests/ -q
```

## Changelog

See [CHANGELOG.md](CHANGELOG.md). Current version: **0.2.0**.

## License

MIT © 2026 PromptForge Contributors
