# Roadmap

PromptForge is developed in small, shipped versions — each one tested, pushed and released before the next starts. This file is the backlog the next versions pick up, in priority order. Shipped history lives in [CHANGELOG.md](../CHANGELOG.md); this file only looks forward.

## v0.7.0 (this version)

Built from the round-1 competitive study (11 similar projects: MCP official servers, anthropics/skills, superpowers, seedance2-skill, promptfoo, ai-shortfilm-prompts, video-shotcraft, …). The study's top three items, plus the compare candidate carried over from v0.6:

- [x] **MCP Registry package** — root `server.json` against the official Registry schema; `docs/MCP.md` split into per-host install guides (Claude Code / Claude Desktop / Cursor / VS Code / Gemini CLI) + Inspector debugging + the stdio "looks hung" note. *Actual submission is blocked on two maintainer steps, documented in docs/MCP.md: publish to PyPI first (registry verifies package ownership), then `mcp-publisher login github` with the maintainer's account.*
- [x] **Model dialect layer v1** — Seedance 2.0 + Kling documented limits as data sheets (`src/promptforge/data/dialects/`) + validation in `dialects.py`; `--model-target {none,seedance,kling}` on `storyboard` and `cinematic`, warn-only strategy.
- [x] **Agent Skill packaging** — `skills/promptforge/SKILL.md` (spec-compliant, passes own check-skill 100/100) + `.claude-plugin/` plugin & marketplace manifests.
- [x] **`promptforge compare`** — storyboard vs cinematic side-by-side table with both lint scores, offline.

## v0.8 candidates (next up, revised after v0.7)

1. **PyPI publishing** — now the critical path: it unblocks the MCP Registry submission above and the `uvx promptforge-ai` one-liner. Packaging audit, build check in CI, TestPyPI → PyPI. *Publishing needs the maintainer to create the PyPI account / token — maintainer's call.* Immediately after: submit `server.json` via `mcp-publisher`, and PR the server to awesome-mcp-servers / Glama.
2. **Evals regression set** (from the study, promptfoo's lesson, kept zero-dependency) — `evals/cases.json` with ≥20 cases and expected assertions (lint score ranges, required/forbidden phrases), a `promptforge eval` runner with a pass rate, wired into CI so prompt-builder changes can't silently regress.
3. **Dialect layer v2** — add Veo and Sora dialect sheets + validation; auto-suggest the per-shot split plan when a storyboard exceeds a target's generation window (instead of only warning).
4. **Real provider output gallery** — live provider outputs (same idea through Grok / OpenAI / Claude / Gemini) with the exact commands used. *Needs real API keys and a small spend budget — maintainer provides the key(s) and approves the spend.*
5. **More genre packs** — extend both the storyboard genre table and the cinematic packs (sports, food, fashion, real-estate, wedding), each with its own camera/imperfection banks.
6. **Batch / project-file mode** — `promptforge batch ideas.txt` and a small project file (idea + platform + character sheet reference) that produces a whole folder of storyboards, previews and SRTs in one run.

## Long term (exploratory, not scheduled)

- **Template asset files** — move the genre packs from code into `templates/*.md` with variable tables + a machine-readable `templates/index.json`, so the community can contribute packs by PR (the study's template-assetisation item).
- **failure→fix case library** — a `cases/` gallery (bad prompt → which lint items failed → fixed version → score change), doubling as eval material and teaching content.
- **check-skill three-in-one** — add spec-conformance checks (frontmatter whitelist, name/directory match, description length, body-size discipline) next to the existing safety scan, with grouped scoring.
- **Shot recipe cards** — a small pilot set of named camera-move cards (`templates/shots/`) that `cinematic --shot <name>` can reference.
- **Web UI** — a zero-dependency local web front-end over the same core. Design constraint: still no build step, still standard library only.
- **Video-generation API integration (evaluation only)** — assess whether storyboards should hand off directly to a video API or stay a planning tool. *Needs maintainer decision plus API keys and spend approval.*

## How to influence this list

Open an issue with the recipe you wish existed, or send a PR that moves an item from a candidate list into a shipped version — see [CONTRIBUTING.md](../CONTRIBUTING.md).
