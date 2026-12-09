# Usage Guide

## 1. Storyboards

```bash
promptforge storyboard "一只小羊在海边看日落的治愈日常" --seconds 25 --shots 5
promptforge storyboard "new product ad for a smart lamp" --platform youtube --seconds 60 --shots 8
promptforge storyboard "a horror ghost story" --format srt     # subtitle file for your editor
promptforge storyboard "how to bake bread" --format csv        # shot list for a spreadsheet / editor
promptforge storyboard "travel vlog in Kyoto" --format json    # machine-readable
```

- **Genres auto-detected** (EN + 中文): healing 治愈, comedy 搞笑, epic 史诗, romance 爱情,
  product 产品/广告, education 教程/科普, travel 旅行, horror 恐怖, kids 儿童, tech 科技.
- **Platforms**: `short` / `douyin` / `tiktok` (9:16), `youtube` / `bilibili` (16:9), `square` (1:1).
  Each preset sets the aspect ratio and a platform-specific production note.
- **Beats**: shots follow Hook → Setup → Build → Turn → Escalation → Detail → Reaction →
  Payoff → Callback → Button, truncated to the shot count you ask for.
- **Assets (v1.1)**: every board numbers its assets once — `C01` character, `S01` scene,
  `P01` prop — and each shot lists the ids it uses (`asset_refs`). C01 is the same id the
  character sheet locks (token `@C01`).
- **Cut points (v1.1)**: every shot carries a `cut_point` — `{action, progress_pct,
  next_viewpoint, resume_point}`. The action is cut at 50% and the next shot opens from a
  different viewpoint and completes it (the half-action cut; see Cookbook recipe 9). The
  board's `tail_frame` is the last shot's cut point: the contract the next segment opens
  with, which `batch` injects automatically when chaining segments.
- **State chain (v1.1)**: every shot also carries `start_state` / `end_state` —
  `{posture, motion, gaze, breath_fabric, cut_progress_pct}` recorded at the cut point.
  The chain rule is absolute: `shots[i].start_state == shots[i-1].end_state`, verbatim;
  only the viewpoint changes, and shot 1 opens on a breathing character, never a frozen
  pose. `validate_state_chain()` (in `promptforge.core`) reports violations; `batch`
  passes the last end state into the next segment's first shot and auto-repairs any
  broken link instead of failing. See Cookbook recipe 10 for why this kills the
  "reset" feel of stitched clips.

Workflow that works well in practice:

1. Generate the character sheet first (below) and lock your character.
2. Generate the storyboard; paste the lock prompt into every shot prompt.
3. Generate each shot in your video tool, checking eyes / outfit / signature accessory per frame.
4. Export SRT from the same storyboard and drop it into your editor for captions.

### Optional: enhance a storyboard with an LLM provider

```bash
export XAI_API_KEY="xai-..."   # get a key at https://console.x.ai — env var only, never commit it
promptforge storyboard "a funny cat chef" --provider grok
promptforge storyboard "a funny cat chef" --provider grok --model grok-4.7 --format json
```

Supported providers (`--provider`), each implemented against the vendor's official
docs using only the standard library:

| Provider | Key env var(s) | Default model | Endpoint |
|---|---|---|---|
| `grok` | `XAI_API_KEY` | `grok-4.7` | `https://api.x.ai/v1/chat/completions` |
| `openai` | `OPENAI_API_KEY` | `gpt-6.2-astra` | `https://api.openai.com/v1/chat/completions` |
| `claude` | `ANTHROPIC_API_KEY` | `claude-opus-5-5` | `https://api.anthropic.com/v1/messages` (Messages API) |
| `gemini` | `GEMINI_API_KEY` or `GOOGLE_API_KEY` | `gemini-4-carbon` | `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` |
| `deepseek` | `DEEPSEEK_API_KEY` | `deepseek-chat` | `https://api.deepseek.com/chat/completions` |
| `openrouter` | `OPENROUTER_API_KEY` | `openai/gpt-4o` | `https://openrouter.ai/api/v1/chat/completions` |
| `custom` | `PROMPTFORGE_CUSTOM_API_KEY` | — | `PROMPTFORGE_CUSTOM_BASE_URL` + `/chat/completions` |

```bash
promptforge storyboard "a funny cat chef" --provider claude            # Anthropic
promptforge storyboard "a funny cat chef" --provider auto              # first key found wins
promptforge storyboard "a funny cat chef" --provider custom --model my-model
```

- **`auto` priority** (fixed): grok → openai → claude → gemini → deepseek → openrouter →
  custom (custom counts when `PROMPTFORGE_CUSTOM_BASE_URL` and a model are set). No key
  anywhere → plain local generation.
- **Model override**: `--model` wins, then `PROMPTFORGE_<PROVIDER>_MODEL`
  (e.g. `PROMPTFORGE_GROK_MODEL`, `PROMPTFORGE_OPENAI_MODEL`), then the default above.
  For `custom` there is no default model: pass `--model` or set `PROMPTFORGE_CUSTOM_MODEL`.
- The provider rewrites each shot's visual prompt and English voiceover line (and the
  music direction); shot count, beats, camera moves and timestamps stay exactly as
  generated locally.
- **Fallback**: no key, or any API/network error → the local offline storyboard is
  returned and a notice is printed to stderr. Keys are read only from environment
  variables and never appear in output or errors (error details are scrubbed).
- The board JSON then carries `provider`, `model`, and `enhanced: true|false`
  (plus `grok_enhanced` when the provider is Grok, for compatibility).

## 2. Character sheets

```bash
promptforge character "Mooncurl" "cream-yellow lamb, two moon curls on head, one ear up one ear down" "mint moon-print pajamas and an orange scarf" --personality "gentle and curious"
```

You get: a copy-paste lock prompt, 6 turnaround prompts (front / three-quarter / side /
back / full body / close-up) and 6 expression prompts, plus a Do / Don't checklist.

Since v1.1 the lock prompt is a **three-part identity lock**: a stable token (`@C01`,
the storyboard's character asset id), an *inherit* list enumerated item by item
(identity, each appearance fragment, outfit, palette, personality), a *do-not-inherit*
list (the reference image's background, pose, composition, lighting and text must not
leak into the character), and a cross-shot clause restating the lock for the moments
faces break — head turns, looking down, speaking, a hand near the face. The JSON form
carries the same structure under `identity_lock`. `cinematic --character "..."` renders
the description as this @C01 lock.

The sheet also locks **how the character moves**: an *action signature* (centre of
gravity, force sequence, speed curve, dominant side, breath pattern, settle habit)
rendered into the lock prompt, so every shot generates the same *way* of moving, not
just the same face. Override single fields in code via
`make_character_sheet(..., action_signature={...})`, or from the CLI with
`--dominant-side` and `--tempo`.

## 3. Skill checking

```bash
promptforge check-skill examples/demo-skill                 # JSON report with score
promptforge check-skill ~/.claude/skills/some-skill --format text
promptforge check-skill ./a-skill --format sarif > report.sarif   # for GitHub code scanning
promptforge check-skill ./a-skill --full --format text      # three-in-one: score + issues + a fix per issue
```

`--full` (v1.1) merges the three things you used to assemble by hand — the score, the
issue list, and a concrete remediation for each issue — into one output (JSON or text).
The atomic report (score/issues only) is unchanged and stays the default.

Scoring: start at 100, −25 per error (secrets, missing SKILL.md, bad frontmatter),
−8 per warning (risky commands, injection phrases). Grades: A ≥ 90, B ≥ 75, C ≥ 60, D ≥ 40, else F.
Exit code is 0 only when there are no errors, so it drops straight into CI.

## 4. Cinematic prompts, lint and fix

```bash
# Five-stage cinematic prompt (see README feature list for the structure)
promptforge cinematic "a lone swordsman in the rain at night" --genre epic --camera imax --self-check

# Structured JSON instead of prose (v1.1): shot / subject / scene /
# cinematography keys, audio split into ambient/tempo/vocal_style,
# dialogue.subtitles as an explicit boolean — for Veo-style JSON workflows
promptforge cinematic "a lone swordsman in the rain at night" --format json

# Just one shot (v1.1): shot N as a standalone single-shot prompt,
# with the full stage context around that beat
promptforge cinematic "a lone swordsman in the rain at night" --shot 2

# Score any prompt file against the 18-item checklist (exit code 1 below 13/18).
# The file may be plain text or a JSON prompt (e.g. --format json output).
# v1.1 items: negatives named as elements (not "don't…" instructions),
# camera imperfections present, style exclusions listed, an explicit end
# state, and action cut points on the non-final beats.
promptforge lint-prompt my-prompt.txt

# Rebuild a naive prompt into a five-stage one, with real before/after scores.
# Genre auto-detects from the text; aspect defaults to 9:16 when the prompt
# says vertical/9:16, else 16:9. The input can also come from --file.
promptforge fix-prompt "epic cinematic 4K video of a swordsman, stunning"
# fix-prompt: 2/18 -> 18/18 (genre: epic, aspect: 16:9, camera: imax) + the fixed prompt
promptforge fix-prompt --file my-prompt.txt --genre product --camera alexa
```

## 4b. Model targets and compare

```bash
# Validate against a video model's documented limits (dialect layer).
# Warnings print to stderr; the output itself is never silently rewritten.
promptforge cinematic "a swordsman in the rain" --duration 25 --model-target seedance
# -> warning: 25s exceeds Seedance's 15s single-generation maximum — split per shot
promptforge storyboard "a cat chef" --seconds 25 --model-target kling

# Side-by-side: the storyboard and the cinematic prompt for one idea,
# both scored by the same lint. --full also prints both complete outputs.
promptforge compare "a funny cat chef"
```

Dialect sheets (limits, reference syntax, negative rules, sources):
`src/promptforge/data/dialects/{seedance,kling,veo,sora,muse}.md`. Veo and
Sora additionally validate *discrete* documented lengths — Veo
generations are 4/6/8 s, Sora's `seconds` parameter is 4/8/12/16/20 —
so an in-range but unlisted length (5 s for Veo, 10 s for Sora) warns
too. Veo negatives belong in the `negativePrompt` parameter; Sora has
no negative field at all, so nothing is flagged there.

## 4c. Regression evals

```bash
# Declarative case suite (evals/cases.json): score ranges, required
# phrases and warning triggers asserted against the real generators.
# Exits non-zero when a case fails; CI runs it on every push.
promptforge eval
promptforge eval --file evals/cases.json --format json
```

## 4d. Batch / project-file mode

One command is fine for one video; a series needs a manifest.
`promptforge batch` reads a project file and writes a folder: one
Markdown + JSON storyboard per item, an optional cinematic prompt per
item (`--cinematic`), an `index.html` browsing page and an
`index.json` summary. `--provider` / `--model` / `--model-target`
apply to every item (dialect warnings land in `index.json` and on
stderr). A malformed project file is a hard error (exit 2, nothing
written); a single bad item is recorded as failed in the summary and
the rest still run (exit 1).

```bash
promptforge batch project.json -o out/ --cinematic
promptforge batch ideas.md -o out/
```

JSON format — an object with an optional `title` and an `items` list
(a bare list also works). Each item needs an `idea`; the rest are
optional overrides:

```json
{"title": "Rainy city series",
 "items": [{"idea": "a detective in the rain", "genre": "noir"},
           {"idea": "a street-food stall at night",
            "platform": "douyin", "seconds": 20, "shots": 4}]}
```

Markdown format — one item per line (`#` first heading = title, list
markers stripped), with an optional `| key=value, key=value` suffix:

```markdown
# Rainy city series
- a detective in the rain | genre=noir
- a street-food stall at night | platform=douyin, seconds=20, shots=4
```

Recognised item keys: `idea`, `seconds`, `shots`, `platform`
(storyboard) and `genre`, `duration`, `aspect`, `camera` (cinematic).
Worked failure examples — bad prompts, the exact lint/dialect findings
and their repaired scores — live in [failure-cases.md](failure-cases.md).

## 4e. Frame QC (check generated clips against the plan)

Every storyboard shot boundary is a named snapshot: shot *n* ends
at `SNAP-{n:02d}`, shot *n+1* starts there (shot 1 starts at
`SNAP-00`); cinematic beats and JSON carry the same ids. `qc`
turns that contract into a checklist:

```bash
promptforge storyboard "a funny cat chef" --format json > board.json
promptforge qc board.json            # per-shot checklist (md; --format json for tooling)
```

Per shot: first frame vs start snapshot + start state, last frame
vs end snapshot + the 50% cut point, identity assets, continuity
with the previous shot, guardrails (no readable text, hands,
aspect), voiceover. Extract each generated clip's first and last
frames, judge every check `pass` / `fail` / `na`, then score:

```bash
echo '{"shots": {"2": {"last_frame": "fail"}}}' > obs.json
promptforge qc board.json --observations obs.json
# verdict: regenerate_segment · regenerate shots: [2] · exit 1
```

Unfilled checks count as `unchecked` (verdict `incomplete`),
never as passes. If the board's own state/snapshot chain is
broken, the report lists the structural problems first. Unknown
shot/check ids and verdicts other than pass/fail/na are rejected
(exit 2). Worked example: [examples/qc-example.md](../examples/qc-example.md).

## 4f. Subtitles from word timings (WhisperX contract)

`subtitles` consumes timed transcripts — WhisperX output
(word-level `start`/`end`/`score`/`speaker`), plain Whisper word
JSON, or segment-only JSON — and regroups words into cues.
WhisperX itself is an external upstream; PromptForge imports
nothing and runs no model.

```bash
promptforge subtitles transcript.json                    # SRT
promptforge subtitles transcript.json --format json      # cues + word contract
promptforge subtitles transcript.json --max-chars 20 --max-cps 9   # CJK
promptforge subtitles transcript.json --speaker-labels -o out.srt
```

Hard breaks: speaker change, sentence end, silence over `--gap`
(0.6 s). Soft limits: `--max-chars` (42), `--max-seconds` (7.0),
`--max-cps` reading speed (20) — soft breaks prefer commas and
conjunctions. Words without timestamps are interpolated and
flagged `timing_source: "interpolated"`; words scoring under 0.4
are text-only, and cues containing them are marked
`low_confidence` in JSON output. Keep the JSON form as the
source of truth and render SRT last. Worked example:
[examples/subtitles-example.md](../examples/subtitles-example.md).

## 4g. Shot cards (light first, then imperfections)

```bash
# A compositor shot-card prompt for one shot. Section order is the
# method: character lock -> light list -> imperfection list ->
# blocking. Every light is named (setting, key, point sources, no
# unnamed fill) BEFORE any defect is written, because almost every
# defect is caused by light.
promptforge shotcard "a swordsman in the rain" --genre noir

# Pick 2-3 of the five defect families yourself, lock a character
# sheet's @C01, override the key light
promptforge shotcard "a duel at dawn" --defects air,focus \
  --character-json lily.json --key-light "low sun from frame-left, hard"

# Structured output, and the effect -> light -> sentence table
promptforge shotcard "a duel at dawn" --format json
promptforge shotcard --quickref
# film halation: place neon signs, warning lights, street lamps -> write "..."
```

Fifteen genre rigs ship in the box (epic, noir, cyberpunk, horror,
romance, healing, comedy, kids, education, travel, product, tech,
food, sports, documentary). The card ends with a style-anchor line
(a camera/lens name as direction only — the light and defect
sentences do the work) and a post note: capture clean, add grain
(per-frame, stronger in shadows), halation and vignette in post.
Reference prompts to adapt from are mapped in
[PROMPT-SOURCES.md](PROMPT-SOURCES.md).

## 4h. Narrative check (does anything change?)

Every storyboard carries a narrative beat layer (v1.7): a story
spine (story sentence, shape, want/need/obstacle/stakes/turn,
opening/final mirror, hook contract) and per-shot beat roles with
value charges and causal links. Five deterministic rules score it:

```bash
promptforge narrative-check board.json        # md report; exit 1 when blocked
promptforge narrative-check pkg/ --format json  # an auto package directory works too
```

N1 spine completeness · N2 single turn at 40–75% with a value flip ·
N3 dead shots + opening/final mirror · N4 hook gate (open loop
closed by a payoff, first micro-reward ≤3s) · N5 causality &
payoff discipline (therefore+but ≥60%, no unearned rescues).
Atmosphere/healing films take the kishotenketsu shape (a reframe
instead of an obstacle). Boards built before v1.7 return a
`no_narrative` verdict with guidance instead of crashing.

## 5. HTML preview pages

```bash
# One self-contained HTML page per storyboard: shot cards with timestamps,
# camera, full prompts, voiceover and notes. Inline CSS only — no external
# resources, opens offline, share it as a single file.
promptforge preview "a lone swordsman in the rain at night" -o swordsman.html
promptforge preview "a lone swordsman in the rain at night" --provider auto -o enhanced.html

# Or render a storyboard JSON you exported earlier
promptforge storyboard "a lone swordsman in the rain at night" --format json > board.json
promptforge preview --from-json board.json -o swordsman.html

# The 1200x630 share card instead of the full page: title, stats,
# proportional shot timeline, longest-shot spotlight — screenshot
# it and post it. Same inputs, same -o handling.
promptforge preview "a lone swordsman in the rain at night" --share-card -o card.html
```

Without `-o`, the HTML is printed to stdout. A ready-made sample:
[examples/preview-example.html](../examples/preview-example.html).
End-to-end recipes for all commands: [COOKBOOK.md](COOKBOOK.md).

## 6. Auto: one line -> a complete production package (v1.4)

```bash
# The whole pipeline in one command. Writes ./promptforge-package/
promptforge auto "a boy rides a bicycle carrying a girl along the sea in Japan"

# Target a model (dialect adaptation + capability card in the MANIFEST),
# pick a length/aspect, or switch the whole package to anime craft
promptforge auto "a swordsman duels in the rain" --model seedance --seconds 20
promptforge auto "a girl cycles past the sea" --style anime --aspect 9:16
promptforge auto "two students greet each other and talk" --out campus-pkg
```

The package contains: `storyboard.json/.md` (state chain, 50% cut
points, SNAP chain, @C01 lock), `shots/shot-NN.txt` (one generation
prompt per shot, each repaired by a lint loop to 18/18, with
shot-card lights/defects, calm-expression discipline, a vividness
layer — breathing, catchlights, secondary motion, six-field action
signature — and a beauty close-up on the emotion-peak shot),
`shotcards.md`, `edit-decisions.json` (cuts, seams, J/L bridges,
two-pass loudness, grade by genre mood: fresh genres stay neutral
6500K), `audio-plan.md` (dialogue shots generate native synced
speech with a young voice), `qc-checklist.md` (four-level verdict),
`preview.html`, `share-card.html`, `MANIFEST.md` + `manifest.json`
(every score and known limit), and `LEARN.md` (the package's
self-review).

Dialect adaptation is real, not just warnings: generation durations
snap to the model's capability card (Veo <= 8s, Sora to 4/8/12/16/20),
Seedance prompts carry `@Image 1/@Image 2` reference roles, Kling
prompts use a compact single-shot form under its 2500-char ceiling,
and Kling/Veo packages include `shot-NN.negative.txt` for their
separate negative fields.

```bash
# Learn from past packages: recurring repairs, vividness misses,
# dialect warnings -> generator-improvement suggestions
promptforge learn promptforge-package campus-pkg
```

## 6b. Casebook, dry run, asset registry, panel grid (v1.9)

Six structured cases from real productions live in the casebook.
Each carries six technique dimensions (camera / lighting /
composition / motion / guardrails+negative / post), measured
evidence, and applicability hints. `--reference` injects a case
into `storyboard`, `cinematic`, `shotcard` and `auto`; each
consumer reads only the dimensions it owns.

```bash
promptforge cases list
promptforge cases show milk-wave-slow-motion
promptforge storyboard "a slow-motion milk wave product shot" \
  --reference milk-wave-slow-motion --format json > board.json
promptforge cinematic "a slow-motion milk wave product shot" \
  --genre product --reference "参考牛奶浪"
```

The compilation dry run is the pre-generation gate: dialect
limits, the 18-item lint, the static-word ban (negation-aware),
continuity contracts, N1–N5 narrative, required fields, the asset
ledger and orphan subtitles in one verdict. Any error exits 1.
Board-only runs treat lint as advisory (storyboard
`visual_prompt`s are drafts) and say so; compiled prompts are
linted strictly.

```bash
promptforge dry-run board.json                       # advisory lint
promptforge dry-run board.json --strict              # draft prompts must hit 18/18
promptforge dry-run pkg/storyboard.json --prompts pkg --target seedance
promptforge dry-run --idea "a lighthouse keeper watches a storm" --shots 3
promptforge auto "a slow-motion milk wave product shot" \
  --reference milk-wave-slow-motion --dry-run-gate   # blocked => no shots/*.txt, exit 1
```

Assets are a typed registry (`C01/S01/P01/PRD01/KF01/REF01`).
`@ID` mentions in shot text resolve against it; an unregistered
mention is a hard error. Boards, manifests and ledgers carry a
`_meta` stamp (stage, director review round, approval) — a reject
at review round 2 blocks instead of looping.

```bash
promptforge assets register --registry registry.json --type product \
  --label "ivory milk wave hero" --reference-path refs/milk.png \
  --reference-scope identity --lock-text "ivory milk wave"
promptforge storyboard "a slow-motion milk wave product shot" \
  --assets registry.json --format json > board.json
promptforge assets check-refs board.json             # exit 1 on broken refs
promptforge assets scaffold --board board.json -o ledger.json
promptforge dry-run board.json --ledger ledger.json
```

Print-ready panel pages for review:

```bash
promptforge preview --from-json board.json --grid 9 -o grid.html
promptforge preview --from-json board.json --grid 6 --review review.json -o grid6.html
```

## 6c. Motion design: quantified timing (v2.1)

Every storyboard now carries a **motion personality** — playful
(150–300 ms, ease-out-back, 10–20% overshoot), premium (350–600 ms,
gentle-float, 0%), corporate (200–400 ms, md3-standard, 0–3%) or
energetic (100–250 ms, ease-out-expo, 15–30%) — chosen from the
genre (comedy→playful, product→premium, history→corporate,
gaming→energetic) and inherited verbatim by continuations. Each
shot gets a `motion_design` spec and a quantified sentence in its
prompt ("Motion design: playful personality — ease-out-back
entrances (150–225 ms), 10–20% overshoot, secondary motion
trailing 50–100 ms at 30–50% amplitude, …"), so generated movement
has timing, not just direction. Parameter system after
LottieFiles' motion-design skill (MIT).

```bash
promptforge motion design                       # all tables
promptforge motion design --personality premium --format json
promptforge motion design --emotion joy
promptforge motion apply board.json --personality energetic --out board2.json
promptforge motion lint board2.json             # exit 1 on warnings
promptforge motion lint spec.json               # or lint one spec
```

`lint-prompt` also warns (score-neutral) on linear spatial
movement and on movement described with no timing language; the
auto vividness screen pays up to +10 for quantified timing
language and −10 for linear phrasing.

## 7. MCP server

See [MCP.md](MCP.md). The MCP server exposes the same pipeline as
the `auto_package` tool (returns the MANIFEST plus every shot prompt
as text).
