# Roadmap

PromptForge is developed in small, shipped versions — each one tested, pushed and released before the next starts. This file is the backlog the next versions pick up, in priority order. Shipped history lives in [CHANGELOG.md](../CHANGELOG.md); this file only looks forward.

## v0.7.0 (shipped)

Built from the round-1 competitive study (11 similar projects: MCP official servers, anthropics/skills, superpowers, seedance2-skill, promptfoo, ai-shortfilm-prompts, video-shotcraft, …). The study's top three items, plus the compare candidate carried over from v0.6:

- [x] **MCP Registry package** — root `server.json` against the official Registry schema; `docs/MCP.md` split into per-host install guides (Claude Code / Claude Desktop / Cursor / VS Code / Gemini CLI) + Inspector debugging + the stdio "looks hung" note. *Actual submission is blocked on two maintainer steps, documented in docs/MCP.md: publish to PyPI first (registry verifies package ownership), then `mcp-publisher login github` with the maintainer's account.*
- [x] **Model dialect layer v1** — Seedance 2.0 + Kling documented limits as data sheets (`src/promptforge/data/dialects/`) + validation in `dialects.py`; `--model-target {none,seedance,kling}` on `storyboard` and `cinematic`, warn-only strategy.
- [x] **Agent Skill packaging** — `skills/promptforge/SKILL.md` (spec-compliant, passes own check-skill 100/100) + `.claude-plugin/` plugin & marketplace manifests.
- [x] **`promptforge compare`** — storyboard vs cinematic side-by-side table with both lint scores, offline.

## v0.8.0 (shipped)

- [x] **PyPI publishing preparation** — packaging metadata completed and verified (`python -m build` + `twine check` + clean-venv wheel smoke over every command); `.github/workflows/publish.yml` publishes on GitHub Release via Trusted Publishing (OIDC, no tokens). *One maintainer step remains, documented in docs/RELEASING.md: register on PyPI and add the pending Trusted Publisher (owner `lis022892-dot`, repo `promptforge-ai`, workflow `publish.yml`, environment `pypi`).* The moment the first release lands on PyPI: submit `server.json` via `mcp-publisher`, then PR the server to awesome-mcp-servers / Glama.
- [x] **Evals regression set** — `evals/cases.json` (22 declarative cases: lint score ranges, required phrases, dialect warning triggers) + `promptforge eval` runner with pass/fail summary and non-zero exit, wired into CI. It caught a real regression-shaped bug on day one (the 16 mm anchor scored 9/10 — fixed).
- [x] **Dialect layer v2** — Veo 3.1 and Sora 2 sheets + validation, including discrete-length checks (Veo 4/6/8 s; Sora 4/8/12/16/20 s) and per-model negative-field naming (`negativePrompt` vs `negative_prompt` vs none).
- [x] **Template assetisation (cinematic packs)** — the ten genre packs now live in `src/promptforge/data/genres/*.md` + `index.json`, loaded at import with byte-identical output; adding a pack is a file + index entry.

## v0.9 candidates (next up)

1. **Per-shot split plan** — when a storyboard exceeds a target's generation window, print the concrete per-shot generation plan (carried over from the v0.8 dialect item; warn-only becomes warn + plan).
2. **check-skill three-in-one** — add spec-conformance checks (frontmatter whitelist, name/directory match, description length, body-size discipline) next to the existing safety scan, with grouped scoring.
3. **failure→fix case library** — a `cases/` gallery (bad prompt → which lint items failed → fixed version → score change), doubling as eval material and teaching content.
4. **More genre packs** — sports, food, fashion, real-estate, wedding for both the storyboard genre table and the cinematic packs (now cheap: cinematic packs are data files), each with its own camera/imperfection banks.
5. **Real provider output gallery** — live provider outputs (same idea through Grok / OpenAI / Claude / Gemini) with the exact commands used. *Needs real API keys and a small spend budget — maintainer provides the key(s) and approves the spend.*
6. **Batch / project-file mode** — `promptforge batch ideas.txt` and a small project file (idea + platform + character sheet reference) that produces a whole folder of storyboards, previews and SRTs in one run.

## Long term (exploratory, not scheduled)

- **Template variable tables** — extend the genre data files with `{{variable}}` tables (hook/character/cliffhanger slots) on top of the current key/value packs, so packs read as fill-in templates.
- **failure→fix case library** — a `cases/` gallery (bad prompt → which lint items failed → fixed version → score change), doubling as eval material and teaching content.
- **check-skill three-in-one** — add spec-conformance checks (frontmatter whitelist, name/directory match, description length, body-size discipline) next to the existing safety scan, with grouped scoring.
- **Shot recipe cards** — a small pilot set of named camera-move cards (`templates/shots/`) that `cinematic --shot <name>` can reference.
- **Web UI** — a zero-dependency local web front-end over the same core. Design constraint: still no build step, still standard library only.
- **Video-generation API integration (evaluation only)** — assess whether storyboards should hand off directly to a video API or stay a planning tool. *Needs maintainer decision plus API keys and spend approval.*

## How to influence this list

Open an issue with the recipe you wish existed, or send a PR that moves an item from a candidate list into a shipped version — see [CONTRIBUTING.md](../CONTRIBUTING.md).
