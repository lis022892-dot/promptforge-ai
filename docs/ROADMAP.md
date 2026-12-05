# Roadmap

PromptForge is developed in small, shipped versions — each one tested, pushed and released before the next starts. This file is the backlog the next versions pick up, in priority order. Shipped history lives in [CHANGELOG.md](../CHANGELOG.md); this file only looks forward.

## v0.6.0 (this version)

- [x] `promptforge preview` — storyboard → one self-contained HTML page
- [x] `promptforge fix-prompt` — naive prompt → five-stage cinematic prompt, with real before/after lint scores
- [x] Examples library: real-run storyboard / cinematic / preview / fix-prompt outputs
- [x] Cookbook: eight end-to-end recipes
- [x] MCP grows to 6 tools (`preview_storyboard`, `fix_prompt`); the original four are unchanged
- [x] This roadmap

## v0.7 candidates (next up)

1. **`promptforge compare`** — side-by-side comparison for one idea: the local template storyboard vs the cinematic five-stage prompt (and, when a key is configured, a provider-enhanced variant), as a compact table with lint scores. Fully offline for the local pair.
2. **PyPI release preparation** — packaging metadata audit, `sdist`/`wheel` build check in CI, long-description rendering check, and a test install from the built wheel in a clean venv, so `pip install promptforge-ai` is a one-liner when the account step is done. *Publishing itself needs the maintainer to create the PyPI account / token — maintainer's call.*
3. **MCP Registry submission materials** — a ready-to-submit `server.json` (name, description, tool list, install config) plus a short submission checklist for the official MCP Registry and community directories, so listing the server is a paste-and-submit job. *Submitting needs the maintainer's registry account — maintainer's call.*

## v0.8 candidates

1. **Real provider output gallery** — the examples library grows a section of *live* provider outputs (same idea through Grok / OpenAI / Claude / Gemini) with the exact commands used. *Needs real API keys and a small spend budget — maintainer provides the key(s) and approves the spend.*
2. **More genre packs** — extend both the storyboard genre table and the cinematic packs (e.g. sports, food, fashion, real-estate, wedding), each with its own camera/imperfection banks.
3. **Batch / project-file mode** — `promptforge batch ideas.txt` and a small project file (idea + platform + character sheet reference) that produces a whole folder of storyboards, previews and SRTs in one run.

## Long term (exploratory, not scheduled)

- **Web UI** — a zero-dependency local web front-end over the same core (generate in the browser, download HTML/SRT/CSV). Design constraint: still no build step, still standard library only.
- **Video-generation API integration (evaluation only)** — assess whether storyboards should hand off directly to a video API (e.g. Grok Imagine / Veo / Runway class services) or stay a planning tool. *Needs maintainer decision plus API keys and spend approval; cost and terms vary too much to commit blind.*
- **Provider cost/latency notes** — document observed per-call cost and latency per provider once real-key runs exist (depends on v0.8 item 1).

## How to influence this list

Open an issue with the recipe you wish existed, or send a PR that moves an item from a candidate list into a shipped version — see [CONTRIBUTING.md](../CONTRIBUTING.md).
