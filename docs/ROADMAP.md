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

## v0.9.0 (shipped)

- [x] **Batch / project-file mode** — `promptforge batch <file> -o <dir>`: JSON or Markdown manifests, per-item storyboards (+ optional cinematic prompts), `index.html` + `index.json`, per-item failure recording, `--provider` / `--model-target` passthrough.
- [x] **Five more genre packs** — noir, cyberpunk, documentary, food, sports as data files (cinematic) and detection entries (storyboard): 15 genres total, each building a lint 10/10 prompt.
- [x] **failure→fix case library** — `docs/failure-cases.md`: six real failure modes with tool-verified scores and warnings (a test recomputes them, so the doc cannot drift).
- [x] **Eval suite 22 → 31** — new-pack cinematic cases, food/sports detection cases, and a `batch` eval kind.
- Carried over, still open: per-shot split plan (dialect warn + concrete plan), check-skill three-in-one (spec conformance), real provider output gallery (needs maintainer keys + spend approval).

## v1.0 criteria (shipped as v1.0.0)

v1.0 is a *release-quality* milestone, not a feature dump. It ships when all of the following are true:

**Maintainer steps (need the user's own accounts — cannot be automated away):**
1. **PyPI正式上架** — ✅ *done 2026-12-05*: account + 2FA + pending Trusted Publisher registered (project `promptforge-video` / owner `lis022892-dot` / repo `promptforge-ai` / workflow `publish.yml` / environment `pypi`, per docs/RELEASING.md); the v0.9.1 Publish workflow ran end-to-end green and the package is live at pypi.org/project/promptforge-video. (Distribution renamed in v0.9.1: `promptforge-ai` was already taken on PyPI by an unrelated project.)
2. **MCP Registry 提交完成** — code-side prep done 2026-12-06 (see [V1.0-CHECKLIST.md](V1.0-CHECKLIST.md)): `server.json` migrated to the current 2025-12-11 schema and passes `mcp-publisher validate`; the README carries the registry's `mcp-name:` ownership marker (effective on PyPI from the v1.0 upload — submission must follow the 1.0 release). Remaining: `mcp-publisher login github` with the maintainer's GitHub account + `publish`; then PR the server to awesome-mcp-servers / Glama.
3. **Grok for Builders 结果确认** — the v0.3-era application is still pending; a 1.0 announcement should state the outcome honestly, whichever way it lands.

**Code/content bar (agent can do, in this repo):**
4. Full suite green at the tag: unit tests (131 as of the 2026-12-06 prep round), eval suite (31), wheel build + `twine check`, clean-venv smoke over every command including `batch` — all re-run and recorded in [V1.0-CHECKLIST.md](V1.0-CHECKLIST.md).
5. Shot recipe cards and check-skill three-in-one — *decided in the prep round*: the camera anchor cards **landed** as data files (`src/promptforge/data/cameras/`, the last hard-coded content table in `cinematic.py`); `cinematic --shot <name>` named-move cards and the check-skill three-in-one (grouped scoring) are **explicitly deferred to v1.1** — the first is a new CLI surface and v1.0 is a release-quality milestone, the second changes scoring semantics mid-freeze. Full reasoning in the checklist.
6. README (EN + 中文版) and docs audited against the shipped CLI — ✅ *done 2026-12-06*: EN README gained PyPI badges, `pip install promptforge-video` and the registry marker; README.zh.md added as the full Chinese version; docs/MCP.md and docs/RELEASING.md status lines updated; every `--help` command documented and smoke-verified.

## v1.1.0 (shipped)

Built from the round-2 competitive study (12 more projects: the Seedance storyboard skill, awesome-seedance, Veo JSON prompt collections, fastmcp, langfuse, …) plus two production rules from the maintainer's own editing work (the half-action cut; the start/end state chain against the "reset" feel). Details in [CHANGELOG.md](../CHANGELOG.md).

- [x] **check-skill three-in-one** — shipped as `check-skill --full`: score + issues + a concrete fix per issue in one output (the spec-conformance variant considered in the checklist was *not* taken; the safety scan's semantics stay unchanged, and the merge the maintainer asked for is score/issues/fix).
- [x] **`cinematic --shot N`** — shipped as *shot-number* selection (the deferred item's named-move-card variant stays a candidate below): one beat as a standalone single-shot prompt, in text and JSON.
- [x] **Character identity lock, three-part + action signature** — token / inherit / do-not-inherit / cross-shot clause, plus the movement fingerprint (centre of gravity, force sequence, speed curve, dominant side, breath pattern, settle habit).
- [x] **`cinematic --format json`** — structured keys with split audio sub-keys and an explicit `dialogue.subtitles` boolean; lint accepts JSON input.
- [x] **Storyboard asset numbering (C/S/P) + action cut points + tail frame** — and the **start/end state chain** across shots and across batch segments, enforced by `validate_state_chain()`.
- [x] **lint-prompt 10 → 15 items** — named-element negatives, camera imperfections, style exclusions (new genre-pack field), end state + chained start state, action cut points; fix-prompt repairs the new items too.
- [x] **Examples in input → output → breakdown format + `examples/index.json`.**

Still open from the round-2 list (candidates, not scheduled): `docs` as `llms.txt`; version/checked metadata headers on dialect + genre data files; a shared `data/guardrails.md`; two defect-style camera cards (consumer DV, phone UGC); a cross-model prompt-translation command (needs a comparison set first); named shot-recipe cards for `cinematic --shot`.

## v1.3.0 (shipped)

Built from the sgwer73 eight-repo study (`promptforge-research/sgwer73-8repos-round.md`): a Muse video-pipeline post whose eight projects were each opened and verified. Theme: the plan becomes a *checkable contract* — named snapshots at every boundary, a frame-QC verdict loop, and word-timed subtitles from the WhisperX data contract.

- [x] **Snapshot chain** — `SNAP-NN` ids on every storyboard/cinematic boundary, `validate_snapshot_chain()`, batch carries `<slug>/SNAP-NN` across segments; preview cards show the chain.
- [x] **`promptforge qc`** — per-shot frame checklist generated from the board + observation scoring into ready/reshoot verdicts; MCP `qc_storyboard`.
- [x] **`promptforge subtitles`** — WhisperX/Whisper word-JSON contract (interpolation flags, confidence tiers, speaker labels) regrouped into cues; MCP `make_subtitles`; eval kinds `qc` + `subtitles` (39 cases).
- [x] **Skill references** — `skills/promptforge/references/` (continuity-and-qc, subtitles) loaded on demand; version surfaces synced to 1.3.0.

Next candidates from the same study (not scheduled): a code-video station spec for explainer pipelines (Remotion/Manim patterns, external renderers only); GSAP-style labelled-timeline edit decisions; ClipForge word-level cut snapping + speaker-change cut points.

## v2.1.0 (shipped)

Built from the 20-tool motion study (Jonnyhlkw's Muse motion-studio list, 2026-12-09): the motion-design parameter system studied from LottieFiles' motion-design skill (MIT) landed as quantified timing across the pipeline.

- [x] **Motion design layer** — four personalities, easing/spring tables, emotion map, Disney-quantified lint (`motion.*` warnings); storyboards carry per-shot `motion_design` specs + quantified prompt sentences; continuations inherit the personality.
- [x] **Wiring** — score-neutral motion warnings in `lint-prompt`; vividness motion bonus/penalty; CLI `motion design|apply|lint`; MCP `motion_spec` (29 tools); eval kind `motion_design` (115 cases, 763 tests).

## Long term (exploratory, not scheduled)

- **Template variable tables** — extend the genre data files with `{{variable}}` tables (hook/character/cliffhanger slots) on top of the current key/value packs, so packs read as fill-in templates.
- **failure→fix case library** — a `cases/` gallery (bad prompt → which lint items failed → fixed version → score change), doubling as eval material and teaching content.
- **Web UI** — a zero-dependency local web front-end over the same core. Design constraint: still no build step, still standard library only.
- **Video-generation API integration (evaluation only)** — assess whether storyboards should hand off directly to a video API or stay a planning tool. *Needs maintainer decision plus API keys and spend approval.*

## How to influence this list

Open an issue with the recipe you wish existed, or send a PR that moves an item from a candidate list into a shipped version — see [CONTRIBUTING.md](../CONTRIBUTING.md).
