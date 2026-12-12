# Changelog

## 2.6.1 — 2026-12-12

Patch release from a full bug hunt (every defect reproduced
before fixing; 29 new regression tests, suite 864 → 893).

- **shotspec input validation** (`shotspec.py`): `seconds` and
  `bpm` now must be finite and bounded (seconds ≤ 3600,
  bpm ≤ 1000, beat map capped at 100k beats). Previously
  `--bpm inf` / `--seconds inf` hung forever, huge values
  OOM'd, and `--bpm nan` emitted invalid JSON — the MCP
  `shot_spec` tool could be hung the same way via an
  `Infinity` literal. All now raise `ValueError` (CLI exit 2,
  MCP error reply).
- **realism physics validation** (`realism.py`): gravity
  scale, friction and damping must be finite and ≥ 0;
  `nan`/negative values previously produced nonsense output
  such as "gravity xnan".
- **Graceful CLI errors** (`cli.py`): `lint-prompt`,
  `compare` and `realism --prompt` no longer dump raw
  tracebacks on missing paths or out-of-range values; they
  match the other subcommands (`promptforge: ...`, exit 2).

## 2.6.0 — 2026-12-12

The single-shot release. The storyboard layer always knew how
shots join; now it also specifies what happens *inside* one
continuous shot. A side-by-side study against a hand-written
second-by-second selfie prompt showed the gaps: no intra-shot
timeline, camera moves as labels instead of trajectories, no
beat map, generic negatives, no perception staging — plus two
template-fill defects on single-shot boards (Want/Need spine
fill, an exterior dusk rig on an indoor selfie). All six are
closed here; multi-shot boards are byte-for-byte unaffected in
behaviour.

- **Shot spec** (new `shotspec.py`): `shot_spec(idea, seconds,
  camera_path=, bpm=, elements=)` cuts one shot into 0.3–0.6s
  segments with timecodes; every segment states the frame
  content and a perception line (what the viewer feels first,
  what they recognise second). Five named camera trajectories
  (`selfie_whip_arc`, `push_orbit`, `dolly_reveal`,
  `whip_pan_settle`, `orbit_rise`) carry path-verb chains,
  roll/pitch travel, speed-following motion blur and near/far
  parallax sentences; auto-selection from idea cues is
  deterministic. `format_shot_spec` renders the paste-ready
  prompt text; `validate_shot_spec` self-checks coverage,
  segment band, beat arithmetic and turn alignment.
- **Beat map**: beat timestamps from BPM (`offset + k·60/BPM`),
  turn points aligned to the nearest beat, segment boundaries
  snapped onto the beat when the shift is ≤0.12s and both
  neighbours stay in band; `bpm=None` uses a marked assumed
  120 BPM grid.
- **Element-derived negatives**: eight elements
  (`window_frame`, `camera_roll`, `close_fabric`, `mirror`,
  `phone_selfie`, `water`, `text_surface`, `hands_closeup`)
  map to the concrete failure each invites; detection from
  idea cues plus trajectory defaults; generic negatives kept
  at the tail.
- **Light zones**: light written as zones the camera crosses
  (window side → crossing → interior), brightness and skin
  tone shifting gradually, never in a jump.
- **Storyboard integration**: single-shot boards carry
  `board["shot_spec"]`, render a Shot spec section, and use
  the element-derived negative. Two fill defects fixed on the
  single-shot path only: the Want/Need narrative fill is
  replaced by one honest shot-intent line (story sentence and
  opening/final images derived from the spec's first/last
  segments), and indoor ideas get a window-daylight rig
  instead of the genre fallback's exterior dusk.
- **CLI/MCP**: `promptforge shotspec "<idea>" [--seconds]
  [--bpm] [--trajectory] [--elements] [--format md|json]`;
  MCP `shot_spec` (33 tools total).
- **Evals/tests**: 3 shot-spec eval cases (136 total);
  `tests/test_shotspec.py` covers coverage, band, beat math,
  alignment, negative triggering/non-triggering, trajectory
  selection, single-shot integration and multi-shot
  regression. Version assertions updated (2.5.0 → 2.6.0,
  32 → 33 tools, 133 → 136 eval cases).

## 2.5.0 — 2026-12-12

The parameter release. Specs now carry numbers, not adjectives —
camera, timing and physics become quantified, lintable data
instead of prose. Parameter models after three.js, Motion,
hairline, anatomy and anatomy-reveal (MIT, adapted with
attribution); rapier, GSAP and Remotion contribute vocabulary
only, zero code. The 18 QC kinds are unchanged; every new check
is a lint/warning, and generated specs stay lint-clean.

- **Parametric camera** (`cameramoves.py` + `data/cameras/focal_table.json`):
  focal↔vertical-FOV bands 24/35/50/85mm (filmGauge=35, vertical
  convention), orbit/tilt, dolly vs zoom declared separately,
  inertia damping 0.05. `lint_camera` flags undeclared push-ins,
  near-pole tilts (±90° flip risk), dolly+zoom double-declaration
  and focal/FOV mismatches. The five-stage Camera rules line is
  parameterized from the lens anchor. CLI `promptforge camera
  table|spec|lint`; MCP `camera_spec`.
- **Frame timeline** (new `timeline.py`): shot frame windows
  chained end to end, beat sub-windows (overlap/overflow/gap),
  interpolate specs (clamp/extend/wrap/identity), analytic spring
  settle estimates with overrun lint, channel-key timelines
  (yaw/pitch/roll/log-zoom/apart; t=0 completeness; whip segments
  keep their length when retiming).
- **Motion vocabulary** (`motion.py`): duration+bounce springs
  (negative bounce = overdamped, same arrival moment),
  restDelta/restSpeed settle criteria, anticipate / backOut /
  lift easings, GSAP name alignment (power1–4, back overshoot
  1.70158, elastic(amplitude,period)), inertia cards
  (power 0.8, timeConstant 325ms), stagger specs with
  distance-order lint, discrete/continuous dual clocks, intensity
  triples. Generated shot specs now carry clock/spring/rest
  fields and stay lint-clean.
- **Physics vocabulary** (`realism.py` + `data/realism/physics.json`):
  gravityScale 1/0.16/0, restitution bands (0.1–0.3 wood/flesh,
  0.6–0.8 basketball), friction bands (0.1 ice, 0.5 wood floor,
  ≥1 rubber), damping feel table. Props get dynamic/fixed/
  kinematic body types checked across the state chain: a released
  prop that stays kinematic hovers (warning), a fixed prop that
  moves is an error. `promptforge realism --gravity ...`; MCP
  `realism_check` physics arguments.
- **Technique cards** (new `techniques.py` + `data/techniques.json`):
  product-reveal beats (tumble → 0.24s whip → macro → hold →
  explode → hero) with rhythm lint, exploded teardown order
  (outer-first, apart 0–1, no interpenetration), isometric
  section (45°/30°, four shades, 2:1 painter order), concept
  mapping, shared-element match morphs. Registered as five new
  cases, the `isometric-section` look and four motion templates,
  so the Studio catalog picks them up on rebuild.
- **QC upgrades** (`qc.py`): review sampling adds cut±1f reversal
  frames (mandatory picks survive the frame cap), a ≥60%
  spec-coverage anti-placeholder check, a readings single-source
  lint, and physics/spec warnings surfaced as `spec_warnings`
  (fixed-prop errors join structural problems). QC kind count
  stays 18.
- **Lottie export** (new `lottie.py`): motion specs to Lottie JSON
  — composition header, null/shape layers, ks keyframes with
  bezier easing handles, rect/ellipse primitives, springs sampled
  every 2–3 frames — plus structural validation. CLI
  `promptforge lottie`; MCP `lottie_export` (32 tools total).
- Eval grows to 133 cases (10 new `v25` cases); 24 new tests.

## 2.4.1 — 2026-12-11

- Realism penalty guard: the fake-tell screen's negation window
  now recognises "nothing" and "not" alongside "no"/"never"/
  "without", so the layer's own guardrail wording ("nothing is
  catalogue-perfect") is no longer penalised as a fake tell.
  Auto makeup packages now score realism 100 instead of 85.

## 2.4.0 — 2026-12-11

The realism release. Generated clips read as fake when the action
has no real-world process behind it — a powder puff that never
touches the cheek, blush appearing as a saturated patch, a set
arranged like a catalogue. Viewers who know how the real activity
works spot the missing mechanics instantly. This release encodes
real process mechanics into the prompt grammar and screens every
prompt for fake tells before generation.

- **Realism layer** (`realism.py`, new): eight process packs
  (makeup, cooking, drinks, crafts, instruments, sports,
  gardening, painting) carry the real activity's preparation,
  tool loading, contact pattern, gradual build, check-and-adjust
  loop and material behaviour as prompt-ready staging sentences,
  with a generic fallback chain. The makeup pack encodes the
  mechanics a makeup-literate viewer checks: hair tucked back,
  mirror in the free hand, excess tapped off the puff, quick
  light pats that build colour gradually, both cheeks matched,
  blush living under the skin like blood colour — and pressed
  powder is matte, so no powder cloud ever escapes a puff press.
- **`realism_score`**: a 0–100 fake-tell screen (prop contact,
  gradual build, check loop, material edges, symmetry, lived-in
  set, light discipline, motion weight) with hard penalties for
  split-screen wording, catalogue-perfect sets, instant
  transformations, painted-on patches and powder-cloud physics.
  Negated guardrails ("no split screen") are not penalised;
  inapplicable signals are named, never silently passed.
- **Auto pipeline**: every shot prompt now carries the real
  process staging block (compact form for Kling's character
  ceiling, placed early so the trim cannot eat it), a realism
  repair loop runs beside the vividness loop (threshold 80, max
  2 rounds), and the manifest/LEARN report records realism
  scores, packs and misses per shot. Negative prompts gain
  split-screen/panel/duplicated-figure/patch/instant-transform
  elements.
- **Gate R** joins the QC checklist: seven fake-tell acceptance
  items checked on dense frames (contact frames exist, result
  builds over repetitions, edges feather, process logic holds,
  set lived-in, single frame, motion weight). Frame QC gains
  `process_contact` and `fake_tells` checks; both regenerate
  the segment on failure.
- **Replication station** (`replicate` command): measure a
  reference clip (ffprobe, contact sheet, 10% grid coordinates,
  beat map, first-frame audit), emit dual-track prompt packs
  (micro-physiology / strong-verb) and white-model two-stage
  packs, with segment-tail merging and stitch QC.
- New CLI command `promptforge realism <idea> [--prompt file]`
  and MCP tool `realism_check` (30 tools). Eval suite grows
  119 → 123 cases (four realism cases).

Zero new dependencies, zero new network egress. All process
content is original; the fake-tell taxonomy comes from our own
production case cards.

## 2.3.0 — 2026-12-10

Director-layer rules from the okapi 18-repo study round
(@okapi_fukugyo's list, verified 2026-12-10). The 18-item QC
count is unchanged; every new rule is warning-level.

- **First frame is the thumbnail.** The `first_frame` QC check
  now also judges frame 1 frozen, at thumbnail size: subject
  unmistakable, hook already visible (big type, strong image,
  open conflict), readable without motion — an AI-gloss first
  frame fails even when the snapshot matches. The review
  sampling plan mandates two picks per shot: the exact t=0
  frame （首帧缩略图） and a mid-shot still for the pause-frame
  audit （暂停帧人作感 — melted hands and morphing props show
  when viewers pause), with matching review questions.
- **Three motion-lint warnings** (`lint_motion`, reading
  optional shot-context fields; generated specs stay clean):
  `motion.beat-gap` — a shot past 2.2 s with no internal beat
  marker (a new beat every 0.8–2.2 s; cinetic, MIT);
  `motion.dead-stop` — a spec calling for a freeze/static hold
  (always moving, never dead-stopped; cinetic, MIT; dead-frame
  gate G2, motionmaxxing, Apache-2.0);
  `motion.transition-carry` — a declared transition that does
  not name its carrier (the watched object carries the cut;
  cinetic, MIT).
- **Six style presets** join the look catalog (7 → 13):
  line-boil, isometric-2-5d, hud-cyber, collage, grid-bauhaus,
  variety-caption. Each carries a `style_card`: output spec /
  technique / creative seed / signature after mg-styles-15's
  template structure (MIT), plus params / motif motion /
  signature transition / weakness after huashu-art-motion's
  recipe cards (MIT). Structures studied; all card content is
  original. Genre-to-look picks for pre-existing genres are
  unchanged.
- Eval suite grows 115 → 119 cases (the three director rules
  plus a director-clean spec).

Sources: Leonxlnx/cinetic (MIT), Tejashmakwana/motionmaxxing
(Apache-2.0), Vincentwei1021/mg-styles-15 (MIT),
alchaincyf/huashu-art-motion (MIT) — studied via the okapi
18-repo list; methods adapted, no third-party code or template
content ships. Zero new dependencies, zero new network egress.

## 2.2.0 — 2026-12-10

Frame QC learns two post-production contracts. `safe_area`:
shots that declare a typography zone (explicitly or via prompt
keywords) get a per-shot check that subject, action and spray
stay out of it — with the fix route stated up front (reframe in
post, not blind regeneration; generators held a 26% typography
line in only 88/240 frames on our milk-wave commercial).
`upscale_plan`: when delivery resolution exceeds the generated
source, QC requires an upscale/restore pass before frame
interpolation plus a flicker re-check. Both failures classify as
post-fixable in the four-level verdict. 768 tests pass.

From the Karloeb0 15-repo study round (2026-12-10): the
safe-area rule is our own milk-wave production lesson; the
upscale station follows Real-ESRGAN's (BSD-3) place in that
stack. Zero new dependencies, zero new network egress.

## 2.1.0 — 2026-12-09

Motion design layer: movement gets quantified timing. Four
personality archetypes (playful / premium / corporate /
energetic — duration band, signature easing, overshoot range),
easing and spring tables, an emotion-to-motion map, and a
Disney-quantified lint with numeric budgets. Every storyboard
carries its genre's personality: per-shot `motion_design` specs
plus a quantified motion sentence in each prompt; continuations
inherit the personality verbatim. 763 tests pass; eval suite at
115 cases.

Parameter system after LottieFiles' motion-design skill (MIT,
studied 2026-12-09), with the dual-clock rule from hairline
(MIT, Lucas Marques) and the standard bezier / damping-200
no-bounce spring from Remotion's published guidance. Pure data
and pure functions in `motion.py`; zero new dependencies, zero
new network egress.

- **Tables** (`motion.py`): `PERSONALITIES` (playful 150–300 ms /
  ease-out-back / 10–20%; premium 350–600 / gentle-float / 0%;
  corporate 200–400 / md3-standard / 0–3%; energetic 100–250 /
  ease-out-expo / 15–30%), `EASINGS` (MD3 ×4, Apple HIG, Snappy,
  Gentle, Bounce, Elastic, Remotion standard (0.16,1,0.3,1),
  hairline discrete (0.32,0.72,0,1), sine, linear) with
  direction rules (enter ease-out / exit ease-in / on-screen
  ease-in-out / loop sine / linear only for rotation, progress,
  timers), `SPRINGS` (five stiffness/damping bands + Apple
  300/20 + hairline pointer k100·c18·m1 + Remotion damping 200),
  `EMOTIONS` (joy/calm/urgency/sadness/surprise/elegance/
  playfulness → path + easing + ms band), element durations,
  distance scale, overshoot budgets (success 5–10% / error 0% /
  feedback 2–5% / celebration 15–25% / premium 0%), stagger
  budgets (total ≤500 ms), material multipliers, dual clock.
- **API**: `personality()`, `easing()`, `spring()`,
  `emotion_motion()`, `personality_for_genre()` (all 32 genres
  mapped), `shot_motion_spec()` (beat-aware band + overshoot
  narrowed by context budget), `apply_personality()` (board
  copy with per-shot specs; re-applying re-times the prompt
  sentence), `lint_motion()` (`motion.*` warnings:
  linear-spatial, stagger-budget, overshoot-budget, secondary,
  anticipation, follow-through, third-rule, exit-ratio),
  `motion_text_warnings()` for prompt text.
- **Pipeline wiring**: `make_storyboard` stamps
  `motion_personality` on the board and `motion_design` on every
  shot, and appends the quantified motion sentence to each
  visual prompt (all dialects/exports inherit it);
  `make_continuation` inherits the personality across the seam.
  `lint_prompt` gains score-neutral motion warnings (linear
  spatial movement; movement with no timing language) — the
  18-item score and max are untouched. The auto vividness screen
  pays +5/+5 for easing and craft language and −10 for linear
  phrasing, and the vividness block now carries a motion-timing
  line so generated prompts earn it.
- **CLI**: `motion design` (tables / `--personality` /
  `--easing` / `--emotion`), `motion apply` (personality onto a
  board JSON), `motion lint` (spec or board; exit 1 on
  warnings). **MCP**: `motion_spec` tool (29 tools total).
- **Eval**: new `motion_design` kind + 7 cases (personality by
  genre, apply/re-time, lint hits, generated-spec cleanliness,
  emotion map) — 115/115.

## 2.0.0 — 2026-12-09

Motion catalog layer: storyboards now get a packaging plan, not
just generation prompts. UGC matrix layer: hook×demo ad production
with locked ordinary-person faces. Camera-move layer: a structured
move taxonomy with motion-seam continuity checks, plus an 8-gate
production SOP mapped into the pipeline presets. 747 tests pass;
eval suite at 108 cases.

Method note: the catalog-and-match structure — shots chosen from a
template catalog under one whole-film look, instead of packaging
being invented per film — follows the catalog-matching method
studied from Yihui's Motion Skill write-up (2026-12-09). The
structure is what we learned; every template, keyword set, look
preset and scoring rule is original PromptForge work written
against our own beats and genres. No third-party template content
ships; standard library only, zero new network egress.

- **Six-school Muse ceiling layer** (`schools.py`, `specs.py`):
  an empirical study of 205 viral Muse prompts + 8 real MP4s
  (LiEvancool, 2026-12) measured the native ceiling (720p /
  24fps / ~10s / no audio input), 19.5% fake-spec claims, 36.1%
  hidden reference dependence, the 5-action self-cut failure,
  and school-specific prompt lengths (401字 POV vs 3,758字
  long scripts). Encoded as: a `muse` dialect with dated
  capability card; warning-level lint family in `lint_prompt`
  (spec-honesty, reference-dependency + ASCII filename
  preflight, action-density cap 2-3/10s, sound-layer for
  sensory genres, per-genre length budgets from six schools);
  `split_board_into_acts` / `validate_act_consistency` /
  `plan_acts` multi-act discipline (≤10s acts, verbatim subject
  paragraph, visual symbol, snapshot chaining);
  `route_genre(goal, monetization)` goal routing （起号练手/
  带货/分成/接单/连载） via CLI `route` and MCP; UGC school
  rules in the matrix builder (English prompts for Western
  faces, neutral first frame, A/B-roll with 7-9s lines,
  product static, Chinese dialogue → silent + dub);
  `verify-specs` ffprobe claim-vs-actual verification. Study
  numbers are practitioner measurements, cited as such; all
  code is original.
- **Camera-move library + 8-gate SOP** (`cameramoves.py`,
  `data/moves/camera_moves.json`): 29 structured moves in four
  categories (basic, orbit/follow, impact/transition, focus/POV),
  each with subject-relative travel heading, pitch, speed/easing
  defaults, bilingual prompt sentences, cautions and genre fit;
  12 lighting setups, 12 emotion tags (push/pull direction rules)
  and 10 composition rules. `seam_warnings` encodes the Forge
  motion-continuity gate — consecutive headings within 30 degrees,
  reversals flagged for an occlusion/whip bridge, transition
  devices and stopped frames reset inertia (complements, and is
  distinct from, the coverage 30-degree rule). Shot cards accept
  `--move/--emotion/--composition/--lighting-setup`; CLI `moves
  list|seam` and MCP `camera_moves` expose the library.
  `route_model(task_kind)` routes agent work by tier (mechanical
  → fast, writing/judgment → strong; tiers only, no token claims).
  The ai-short-film pipeline maps the 8-gate SOP (brief → script
  → masters → keyframes → video → full review → publish-stop →
  review) into stage gates and success criteria.
  `qc.review_sampling_plan` picks first/cut-point/last frames per
  shot for semantic vision review feeding the existing QC
  contract. Methods distilled from Lonely__MH's camera-move
  tutorial and MIT one-person-video-studio SOP; all phrasing and
  code original.
- **Motion template catalog** (`data/motion/templates.json`): 24
  packaging-shot templates in six categories — hook-title,
  data-chart, chapter-card, product-ui, steps-proof, end-cta.
  Each declares the beats it fits, bilingual keyword hints, a
  duration window, aspect support, the fields a production must
  fill, an entrance/exit motion spec, and which looks it supports.
  Every category carries exactly one flagged fallback template.
- **Look presets** (`data/motion/looks.json`): 7 whole-film looks
  (ember-dark, clean-light, neon-grid, paper-ink, cinema-warm,
  mono-minimal, sunset-pop), each a palette + type voice + motion
  feel contract with genre affinity. One look is chosen per film —
  from the board genre, or pinned with `--look` — and every
  matched shot carries it, so packaging never drifts mid-film.
- **`promptforge motion match <board.json>`**: scores every
  template against every shot (beat fit, word-boundary keyword
  hits, genre affinity, duration fit, first/last position rules,
  look compatibility) and emits the match table — shot → template
  → look → reason → fields to fill. A shot with no template
  clearing the 45-point floor (a bare beat fit is not evidence)
  gets its category fallback, flagged `fallback: true` with the
  reason stated. `motion list` / `motion looks` browse the
  catalog. The table is validated before it prints; invalid
  tables exit 1.
- **Dry-run integration**: `dry-run --motion table.json` (and
  `dry_run(..., motion=table)`) adds the `motion.*` rule group —
  template exists, category agrees with the catalog, required
  fields carried, one look across the film, the template supports
  that look, every board shot covered exactly once. Any error
  blocks, same semantics as the rest of the battery.
- **Evals**: 4 motion cases (hook-to-CTA arc under ember-dark,
  history → paper-ink, pinned look, unmatchable board falls back
  and still validates) — suite grows 98 → 102, all passing.
- **Portrait lock** (`character --portrait-lock`, MCP
  `portrait_lock`): an exhaustively locked portrait JSON prompt —
  every variable an image model could randomize pinned to one
  concrete value (degrees/cm/mm/hex/counts), absences locked as
  "none" and mirrored into `negative_prompt`, drift axes
  counter-steered via `critical_constraints`, de-slop negatives
  always present, guidance 4 / steps 28 fixed, post-processing
  matched to the capture medium; `portrait_deslop_check` audits
  vague values, missing absence locks, boosters and hex-less
  colors. Structure after agentara/skills portrait-clone (MIT);
  implementation our own. Method: leaf_sanren's TikTok UGC matrix
  study (2026-12-09) — realism comes from light, camera and
  fabric folds, never from added blemishes.
- **UGC matrix pipeline** (`pipeline ugc`, MCP `build_ugc_matrix`,
  preset `ugc-matrix`): one shared demo + N hooks, one locked
  face per hook enforced 1:1 so face-vs-hook attribution stays
  clean; hooks validated (unbelievable claim + "watch this"
  bridge, product name absent until the demo, every number
  achievable, ≤25 words); per-video cost via the budget guard
  (5-hook sample: $0.5074/video at registry planning prices);
  定妆→试样→铺量 gates and publish-to-inbox human final check
  encoded in the preset.
- **Quoted-action-text lint warning**: quoted words inside action
  descriptions can render as literal on-screen text on some video
  models (Gemini Omni observed); `lint_prompt` now returns
  `warnings` with a fix (strip quotes + "no text on screen")
  under the existing no-readable-text item — the checklist stays
  18. `fix_quoted_action_text` applies the fix. Two eval cases
  added (suite 102 → 104).
- **Voice gender gate** (`voice-qc --expect-gender`): F0 median
  checked against the expected gender/age pitch band — mismatch
  −40, borderline −10 — because transcription cannot tell male
  from female voices; every QC report now ends with a
  listen-test-required note （机器查台词，人耳查像不像）.
- **Safety**: the motion module reads no environment variables,
  spawns no subprocess, evaluates no code, and adds no network
  egress; the catalog loads strictly (a malformed catalog raises
  at import, mirroring the casebook). `verify-specs` shells out
  to ffprobe read-only (list-form argv, no shell, 60s timeout)
  and degrades gracefully when ffprobe is absent. Skill
  self-check stays 100/A, egress only github.com.

## 1.9.0 — 2026-12-09

Combined release: the 1.8 production layer and 32-genre expansion
ship together with the 1.9 technique library and pre-generation
gate as one version. 602 tests pass; eval suite at 98 cases.

Technique library + pre-generation gate: methods adapted from
LuoJiangYong/muse-video-skill (MIT — field structures and validation
discipline studied with attribution; all implementation is
PromptForge's own, standard library only, zero new network egress).
Case texts are written from our own production cards, not copied.

- **Case technique library** (`promptforge cases list|show`, MCP
  `list_cases` / `get_case`): six structured cases from real
  productions (milk-wave slow motion, watersleeve dance, Tibetan
  documentary/POV, cafe dialogue, mug continuity), each carrying six
  technique dimensions (camera / lighting / composition / motion /
  guardrails+negative / post), measured evidence, and
  applies_when / avoid_when. `--reference <id or free text>` injects
  a case into `storyboard`, `cinematic`, `shotcard` and `auto`
  (each consumer reads only the dimensions it owns); unknown
  references fail loudly instead of silently producing an
  un-referenced prompt.
- **Compilation dry run** (`promptforge dry-run`, MCP
  `dry_run_check`, `auto --dry-run-gate`): every validator in one
  battery with one release semantics — dialect limits, the 18-item
  lint, the static-word ban (negation-aware: "no still frame"
  instructs motion and does not flag), continuity contracts, N1–N5
  narrative, required fields, the asset ledger, orphan subtitles.
  Any error blocks generation (exit 1); board-only runs treat lint
  as advisory because storyboard visual_prompts are drafts, and say
  so. With `--dry-run-gate`, a blocked auto package withholds
  `shots/*.txt` and ships only the report.
- **Asset registry + reference chain** (`promptforge assets register
  | check-refs`, MCP `check_assets` with a board): typed asset ids
  (C/S/P/PRD/KF/REF) with reference path/scope, lock text and a
  canonical flag; `@ID` mentions in shot text resolve against the
  registry and an unregistered mention is a hard error.
  `storyboard --assets registry.json` pre-registers assets into a
  board; the license ledger's scaffold now back-links every entry
  to its registry id.
- **Panel-grid preview** (`preview --grid 6|9 [--review review.json]`,
  MCP `preview_storyboard` grid/review_json): print-ready 3×2 / 3×3
  pages; every panel carries description, camera, lighting, art
  direction, prompt and review sections with a review badge
  (unreviewed shots say so), plus keyframe slots from the registry.
- **Traceability + director gate**: boards, auto manifests and asset
  ledgers now carry a `_meta` stamp (stage, review round, source,
  director approval, version, UTC timestamp). Pipeline stages accept
  `director_gate` / `max_review_rounds` (1–2; more is a validation
  error) and checkpoints record director verdicts — a reject at
  round 2 blocks instead of looping, and round 3 does not exist.
- Eval suite grows to 98 cases (new `dryrun` and `case_ref` kinds);
  602 tests pass. New governance doc: [mechanism retirement
  review](docs/mechanism-retirement-review.md) — every guardrail is
  re-judged quarterly on effect evidence, cost and its retirement
  condition.

Genre expansion (from the 1.8 line, shipped in this release):
16 → 32 genres, chosen by creator-demand evidence
(short-drama volume on Douyin, pet/ASMR Shorts medians, history
long-form RPM, beauty/fitness/home commerce categories, and our own
三国 history series proving the history gap):

- Sixteen new packs, each production-grade across all five surfaces:
  storyboard genre (bilingual detection keys, style, cameras, music),
  cinematic pack (tags/flaws/mid/ending/style exclusions), narrative
  seed (value/goal/obstacle/need/stakes/turn), shot-card lighting
  rig, and grade mood — history, drama, pets, asmr, beauty, wuxia,
  fitness, knowledge, mystery, scifi, home, cars, music, nature,
  workplace, gaming. Deferred with reasons: finance and news
  (compliance/fact-check burden, overlap knowledge), parenting
  (overlaps kids), wedding (overlaps romance), real estate
  (overlaps home), rural (overlaps travel/food/documentary).
- Detection now scores key hits instead of first-match: a specific
  pack outranks a generic one （化妆教程 → beauty, not education;
  swordsman duel → wuxia, not epic). Single-hit ideas keep the
  historical behaviour; the auto cue table gains the new genres.
- nature and asmr join the kishotenketsu shapes; history/wuxia grade
  warm (nostalgic), mystery/scifi grade gritty, the rest fresh.
- 36 new eval cases and 51 new genre tests (release totals: 98
  eval cases, 602 tests):
  every new genre detects bilingually, builds a lint 18/18 prompt,
  and produces a valid storyboard with its own narrative seed.
- Docs synced: README EN/ZH genre lists and counts, eval counts,
  shot-card rig count, SKILL.md lint total (16 → 18).

Production layer (methods adapted from OpenMontage's budget
governance, pipeline manifests and checkpoint discipline,
AGPL-3.0 — method studied, no code copied; all implementation is
PromptForge's own, zero-dependency, no new network egress):

- **Backend registry** (`promptforge backends`, MCP `list_backends`):
  one declarative table for video/image/TTS/music/stock/render
  backends — capabilities, dialect binding, cost model, free flag,
  license note. Every price is a planning default that states its
  basis and date; projects override per backend. Dialect capability
  cards now read their cost model from the same registry.
- **Budget guard** (`promptforge budget`, MCP `estimate_budget`):
  estimate -> reserve -> reconcile -> refund over a JSON cost
  ledger. Three gates: single-action approval threshold (default
  $0.50), first-paid-use approval per backend, project cap minus a
  10% reserve holdback (default $10); observe/warn/cap modes.
  Board estimation itemizes per shot with a 1.3x retry buffer, a
  low-high range and a first-two-shots sample cost; blocked actions
  exit non-zero with the reason in plain language. `budget summary`
  emits the cost line for the publish package.
- **Pipeline presets** (`promptforge pipeline`, MCP `pipeline_info`):
  five production flows as JSON data — ai-short-film,
  stock-documentary, clip-factory (planning layer; cutting executes
  via ClipForge), podcast-clips, localize-dub. Stages declare
  inputs/outputs, backends, checkpoint + human-gate flags, review
  focus, success criteria and retry caps. `pipeline validate`
  checks artifact-chain continuity, registry backend names, budget
  and gate sanity before any spend.
- **Asset license ledger** (`promptforge assets`, MCP
  `check_assets`): per-asset source/provider/license/original-URL/
  usage/cost. Stock, licensed and public-domain assets without
  license evidence are errors — the project is not publishable
  until provenance is complete. `assets scaffold` builds the
  ledger skeleton from a storyboard.
- **Segment checkpoints** (`promptforge checkpoint`, MCP
  `resume_plan`): per-segment state with artifact SHA-256s. A
  segment is done only while its artifact verifies; resume runs
  only unfinished, missing or stale segments, at most 3 attempts
  each (the Forge reshoot cap, made executable). The Forge
  timeline station reads/writes the same state format per clip.
- 25 new tests for the production layer (registry, guard gates,
  pipeline validation, ledger provenance, checkpoint resume,
  CLI + MCP surface).

## 1.7.1 — 2026-12-08

Skill safety checker v0.3 (learned from OpenClaw's skill model, MIT —
structures adapted with attribution, no code copied):

- Real frontmatter parsing (zero-dependency): unclosed frontmatter is
  now an error; `name` must be a lowercase slug and must match the
  skill folder name, so a skill cannot silently shadow another.
- Declared-vs-actual requirements: binaries and environment variables
  the skill actually uses are detected and reported; using them
  without declaring them in frontmatter metadata is a warning.
- Network egress inventory: every outbound host is listed in the
  report; raw-IP and URL-shortener hosts warn.
- Payload inventory: binary files, executable non-scripts, files over
  5 MB, and symlinks escaping the skill folder are flagged.
- Hidden-unicode detection: zero-width and bidi control characters in
  markdown (an error in SKILL.md).
- Unpinned download-and-run checks: pip/npm installs from URLs,
  clone-and-run chains, download-then-chmod+x, credential-path
  access, and env-reading files that also make network calls.
- 12 new tests (404 total). Report gains `egress` and `requirements`
  fields; scoring and the `check_skill` contract are unchanged.

## 1.7.0 — 2026-12-07

Narrative beat layer (strengthening research round, direction 2 —
the "only pictures, no change" root cause gets a tool):

- Every storyboard carries a `narrative` block: one retellable
  story sentence (≤60 units), a shape chosen by material and
  duration (spine / story_circle / kishotenketsu for atmosphere &
  healing films / single_reversal), want / need / obstacle (or
  reframe) / stakes / turn, an opening/final image mirror pair,
  and a hook contract (type, open loop, close beat, mid-action
  first frame). Generation works backwards — final image and turn
  are fixed first, beats derived from them.
- Per-shot narrative fields: `beat_role` (hook/setup/want/attempt/
  obstacle/turn/payoff/final_image), McKee value charge
  (`value_name` + `value_before/after` in +|-|0), `causal_link`
  (therefore/but/and_then), `info_gap` + `open_question`,
  `setup_ref`/`payoff_ref`, `micro_reward` + reward times. Shot
  prompts carry one narrative line so the model shoots the beat,
  not just the picture.
- Five deterministic rules, scored 0–100 over four dimensions next
  to the 18-item prompt lint: **N1** spine completeness (fields
  non-empty, pairwise similarity <0.8), **N2** single turn at
  40–75% with a value flip, **N3** dead-shot check (≥2 blocks;
  opening/final mirror must share a subject word and flip),
  **N4** hook gate (open loop closed by a payoff, first
  micro-reward ≤3s), **N5** causality & payoff discipline
  (therefore+but ≥60%, orphan setups warn, unearned payoffs block,
  obstacle by 25%, reward gaps ≤6s). Error findings block auto
  delivery (MANIFEST + summary flag them; the package still
  writes so the plan can be fixed, not lost).
- Two-segment 15 s standard split at the Gap: seg1 =
  setup+want+obstacle+attempt ending on the expectation failing,
  seg2 = turn+payoff+final_image. Continuations inherit the spine
  and the planted setups, so segment 2's payoff is earned.
- The SNAP state chain carries `value_charge`, `want_progress`
  and `open_loop` alongside posture/motion — the story state
  crosses seams bit-identically with the body state.
- New surfaces: CLI `promptforge narrative-check <board.json|pkg/>`
  (exit 1 when blocked), MCP `narrative_check`, eval kind
  `narrative` (4 cases incl. the seaside "pictures without change"
  counterexample, caught by N3/N4). Pre-v1.7 boards return a
  `no_narrative` verdict with guidance instead of crashing.
- 390 tests, eval 58/58.

## 1.6.3 — 2026-12-07

zahT3《China》learning round (studied the open-source replication of a
24 s / 36-shot hard-cut viral film; the tools and method checked out,
its headline statistics were working records, not open data — so we
took the tools, not the numbers):

- Two new lint rules, checklist 16 → 18 items:
  - Composition anchor must be the subject's own shape — the checker
    now flags prompts that mould every subject into one uniform
    silhouette (the "everything becomes a dome" fake look).
  - Material-motion rule — fire, smoke, steam, water and hands in
    motion must keep moving, and no still shot may exceed 0.6 s in
    fast-cut passages.
- The lint → repair loop, `fix-prompt` and `auto` carry the new rules
  end to end; generated prompts self-check at 18/18, naive prompts
  now score 2/18 (the two new rules pass vacuously when nothing is
  anchored and nothing moves).
- `voice-qc` / `voice-ref-qc` now read float32 WAV files (the format
  Chatterbox and Qwen3-TTS actually write); previously the stdlib
  `wave` module rejected them.
- Docs and examples regenerated from real current output: failure-case
  scores, missing-item lists and fixed prompts, the cinematic and
  fix-prompt examples, and every checklist count in README / USAGE /
  COOKBOOK / MCP docs.
- 328 tests, eval 54/54.

## 1.6.2 — 2026-12-07

VoiceStudio learning round (studied the viral local voice studio and
its license traps; the default engine's CC-BY-NC weights are exactly
the kind of red line that must surface before generation, not after
delivery):

- `promptforge voice-ref-qc <file.wav>`: grades a voice-cloning
  reference before you clone from it — duration, speech seconds,
  silence ratio, clipped samples, peak/RMS loudness, noise-floor
  SNR estimate, DC offset, best 3–15 s window — with a
  ready/fixable/unusable verdict and concrete fixes. MCP:
  `reference_qc`.
- Voice-design spec layer: every directed line now carries a
  structured, engine-agnostic spec (age band, gender presentation,
  pitch range Hz, pace, accent, emotion arc) rendered into each
  engine's dialect, so director intent survives an engine switch.
  `voice-direct --design` prints it; MCP `direct_voice` includes it.
- Engine license registry + commercial-use guard
  (`promptforge voice-engines`): Chatterbox/Qwen3-TTS/CosyVoice 3/
  Dia/Kokoro cleared; OmniVoice and F5-TTS (CC-BY-NC weights) and
  ChatTTS (AGPL) blocked for commercial use; IndexTTS caution.
  `voice-direct`/`voice-scene --engine X --use commercial|personal`
  warn explicitly and name a cleared alternative.
- MCP `dub_plan`: plan a dubbing pass over timed segments —
  required pace, pause budget, fits/tight/overfull verdicts with
  concrete trims, license-guarded engine suggestions, and the QC
  gates each take must pass. Planning only, no audio processing.
- 319 tests, eval 54/54.

## 1.6.1 — 2026-12-07

Voice engine matrix round (researched Dia, Qwen3-TTS, CosyVoice,
CSM, LatentSync against our Chatterbox stack; report in the repo
research notes):

- `voice-direct` now also renders per-engine markup: a Dia
  [S1]/[S2] transcript fragment with sparse nonverbal tags, a
  Qwen3-TTS natural-language instruct (voice design + emotion), and
  a CosyVoice instruct — one direction, every engine's dialect.
- New `promptforge voice-scene "female:..." "male:..."`: directs a
  whole dialogue scene (speaker-change reaction gaps 0.75 s,
  same-speaker breaths 0.3 s) and emits the Dia transcript for
  dialogue-native generation in one pass.
- voice-qc v2 metrics: loudness dynamics (dB spread; flat takes are
  loudness-flat too) and terminal-rise detection (questions must
  rise at the end), both scored.
- 296 tests, eval 54/54.

## 1.6.0 — 2026-12-07

Voice direction and take QC for dialogue films. Generated speech was
flat because prompts said "bright young voice" and nothing else; now
every dialogue line is directed.

- `voice.py`: `direct_line` turns a line + beat into a directed spec
  (emotion arc, stress word, pauses, pace) with Chatterbox parameters
  for the local-GPU route; `voice_spec` renders it prompt-ready.
- `promptforge voice-direct "line" --beat Turn` prints the direction;
  MCP gains `direct_voice` (13 tools).
- `promptforge voice-qc take1.wav take2.wav --line "..."` measures
  takes with pure-stdlib WAV analysis (pitch movement in semitones,
  pause structure, speech rate) and ranks them; flat intonation
  (< 2 semitones) is penalised hardest. Zero dependencies kept.
- `auto` dialogue prompts now carry the directed spec per line, and
  audio-plan.md gains a per-line voice plan with the 3-take + QC
  protocol (gates: >= 3.5 semitones, 2.2-3.4 wps, 0.6-0.9 s gaps).
- 293 tests, eval 53/53.

## 1.5.0 — 2026-12-07

The locks release: props get a state chain, asset references get a
consistency validator, the force sequence becomes overridable,
Python continuations reach parity with the Studio seam fix, and
dance becomes the sixteenth genre pack — choreography counted in
bars of eight, every cut on a musical accent.

- **Prop state chain**: the signature prop (@P01) now carries
  structured state (position / holder / condition) shot to shot,
  exactly like the character start/end state chain. Movable props
  follow a planned action arc (hook rest → turn pick-up → payoff
  put-back); a fixed prop (`--prop-fixed`, the fixed-mug proof)
  holds one state for the whole film. Every shot prompt carries its
  prop lock line, the cut contract carries the chained state, and
  `validate_prop_chain` machine-checks the contract: no teleporting
  across cuts, no state change without a declared on-screen action,
  fixed props never move. Born from a measured failure: the
  fixed-mug sample's mug had no structured state at all.
- **asset_refs consistency validation**: generation now derives
  `asset_refs` from the same `named_asset_ids` rule the validator
  uses, so the two cannot drift. `validate_asset_refs` catches the
  exact bug class the mug sample shipped (shot names P01 in its cut
  contract, `asset_refs` omits it) plus unknown asset ids.
- **Force-sequence override**: the action signature's force
  sequence is selectable per character — `ground` (feet first),
  `wrist` (swordsman), `breath`, `hips` (dancer), or `custom` free
  text — via `promptforge auto/cinematic/character
  --force-sequence`. Continuations inherit the previous segment's
  signature verbatim; the cross-segment validator flags a change.
- **Continuation parity**: Python `continue` / `auto --from-board`
  now mirror the Studio seam fix shipped 2026-12-06. The character
  lock is inherited even when no character was ever filled in
  (segment 1 locks the idea itself), the light list carries over
  verbatim (a time skip keeps the key direction), continuation
  prompts carry the tail-frame reference-frame instruction
  (generate image-to-video from the previous segment's final
  frame), and `validate_continuation` checks character-lock, light,
  prop-state, prop-lock, action-signature and dance-identity
  equality across the seam. Pre-v1.5 boards still continue cleanly.
- **Dance genre pack** (16th pack, data file like the others):
  four styles — ballet-modern (elegant default), classical Chinese
  dance, K-pop stage, Latin — × three tempo feels. Per-shot
  choreography (bar/phrase in counts of eight), `musical_accent` on
  every cut (accent time = shot end), a dance action signature
  (hips lead, arms lag the torso, turns on the ball of the foot),
  dance camera grammar (slow orbit → low tracking → accent push-in
  beauty close-up), per-style costume-motion lines, and mechanics
  guardrails (complete limbs, five fingers, feet never reversed, no
  floating) plus beauty skin guardrails. The validator catches
  off-accent cuts, missing choreography, bar jumps and a peak shot
  that misses the downbeat; continuations inherit style, tempo and
  bar count. Kling's 2500-character ceiling keeps 16/16 via compact
  lock wording and a repair-budget trim.
- 284 tests (26 new), eval suite grown to 52 cases. Provider tests
  remain all mocks — no real paid API calls, no real keys.

## 1.4.1 — 2026-12-06

The seams release: storyboard grammar v2 plus film continuation —
build long films segment by segment with the context carried across
every seam, instead of restarting every ten seconds.

- **Storyboard grammar v2**: the storyboard planner now sequences
  shots like a film, not a metronome. Beat plans per shot count give
  a tightening size arc (wide establishes geography, sizes close in
  as energy rises, the beauty close-up sits on the peak beat), an
  energy-curve duration allocation (hook change within 3s on
  shorts, payoff held longest, no three near-equal shots in a row),
  and a scene axis declaration (camera side, screen positions,
  travel direction, opposed eyelines) inherited by every shot so
  independently generated segments cannot flip left/right. Every
  seam carries a motivated cut reason, a typed transition (J-cut
  0.5s default, L-cut into reactions, graphic match into inserts,
  dissolve only for time passage), a concrete seam action extracted
  from the idea, a 33-50% cut placement with 60-80% shared action
  phase, size-jump semantics (default/burst/impact/settle) and
  prop-state continuity. Each shot gains a sealed camera-move spec
  (move/start/end/speed/invariant), a verb task and a rhythm label;
  each board gains a situation tag and a spare insert as seam
  insurance. `validate_storyboard_grammar` machine-checks the whole
  board (30-degree/2-band rule, axis lock, metronome pacing, beauty
  close-up placement, transition legality); edit decisions now
  carry the board's planned transitions. Rules parameterised from
  film-school canon (Arijon, Murch, StudioBinder continuity rules)
  and measured pacing data.
- **Continuation segments** (`promptforge continue board.json
  "next line"`, `promptforge auto --from-board`, MCP
  `continue_storyboard`): the next segment inherits the previous
  segment's final end state verbatim, continues SNAP numbering
  (SNAP-03 -> SNAP-06), keeps the axis, travel direction, asset
  locks and genre, and resumes the tail frame's cut action at its
  recorded percentage from a new viewpoint — entering on a J-cut,
  or a dissolve with `--time-skip`. `validate_continuation`
  machine-checks the cross-segment contract (state, snapshots,
  axis, assets); `continuation_suggestions` offers three
  genre-grown next lines when you have no next line yet.
- Cut-point phrasing aligned across cinematic/auto prompts to the
  grammar v2 window (33-50%, per-shot percentage); the Kling
  compact prompt keeps its state/cut line inside the 2500-char trim.

## 1.4.0 — 2026-12-06

The Auto release: one line in, a shootable, machine-checked
production package out. Every discipline the project learned from
real productions and high-star studies is now folded into one
deterministic pipeline instead of living in separate commands and
checklists. Sources credited inline: the compositor shot-card
method (lights before defects, five imperfection families), the
five-stage cinematic template, the SNAP/state-chain contracts and
QC verdict loop from the eight-repository study, the aesthetics
research (filler blacklist, Tier-0 heuristics, grade chain), and
production lessons from our own rejected cuts (full-frame grins,
yellow casts, stiff characters).

- **`promptforge auto "one line"`** (new `auto.py`): genre resolution
  (explicit > detected > cue table > healing), storyboard with @C01
  lock + state/SNAP chains + 50% cut points, one generation prompt
  per shot repaired by a lint loop to 16/16 (max 3 rounds, shortfalls
  reported), shot cards, `edit-decisions.json` (cut 0.3–0.5s after
  the climax, seam tiers, J/L bridges, two-pass loudness −14 LUFS /
  −1.5 dBTP, grade by genre mood — fresh genres neutral 6500K),
  audio plan (native synced speech for dialogue), QC checklist,
  preview + share card, MANIFEST with every score and known limit.
  Fully offline and deterministic: same input, byte-identical files.
- **Vividness layer**: every shot carries signs of life (breathing,
  blinking, catchlights, hair/cloth secondary motion, skin light
  reaction, micro-movements) plus the six-field action signature;
  a six-signal vividness score is recorded per shot and repaired
  below 80. Static wording ("standing still", "frozen pose") is
  temporalized into living motion. A **beauty close-up** (85mm
  f/1.4, generated at close framing) is placed on the emotion-peak
  shot of every film.
- **Dialect adaptation**: generation durations snap to capability
  cards (Veo ≤8s, Sora 4/8/12/16/20), Seedance prompts carry
  reference roles, Kling uses a compact form under its 2500-char
  ceiling, Kling/Veo packages include separate negative-prompt
  files; remaining warnings stay in the MANIFEST, honestly.
- **`--style anime`**: the whole package switches to anime craft —
  cel shading, clean line art, two-tone hard shadows, anime eye
  highlights, flowing hair locks — with guardrails and vividness
  checks switched to match.
- **Learning loop**: each package writes `LEARN.md` (its own
  repairs, weak shots, next-time suggestions) and `manifest.json`;
  new `promptforge learn` aggregates packages into
  generator-improvement suggestions.
- **MCP**: new `auto_package` tool (11 tools total).
- **Examples**: `examples/auto-example/` — the seaside-bicycle idea
  as real live + anime packages (subset shown, full regeneration
  command documented).
- **Tests**: 219 → 242; eval 41 → 45 cases (auto kind added:
  seaside package, Kling dialect, native-speech dialogue, anime
  style).

## 1.3.1 — 2026-12-06

Clean-install fix, found by smoke-testing the published 1.3.0 wheel
from PyPI in a fresh venv: `promptforge eval` failed outside a repo
checkout because its default cases path (`evals/cases.json`) was
repo-relative and the cases were not packaged.

- **Eval cases ship inside the package**
  (`src/promptforge/data/evals/cases.json`, added to package-data).
  `promptforge eval` now resolves its cases in order: explicit
  `--file`, then a checkout's `evals/cases.json`, then the packaged
  copy — so it works immediately after `pip install` from any
  working directory. A sync test keeps the repo and packaged copies
  byte-identical.
- **Tests**: 214 → 219 (packaged-cases sync, packaged suite passes,
  resolver precedence ×3). Verified end-to-end: wheel built, clean
  venv install, `promptforge eval` run from an unrelated directory
  passes 41/41.

## 1.3.0 — 2026-12-06

The checkable-contract release, built from an eight-repository
study of a Muse video-pipeline post (muse-video-prompt-skill,
WhisperX, GSAP, Manim, Three.js, FFmpeg, remotion-dev/skills,
Remotion — each opened and verified; full report in
`promptforge-research/sgwer73-8repos-round.md`). Theme: a plan you
cannot verify frame-by-frame is a wish — so every shot boundary
now has a name, generated clips get a verdict loop, and subtitle
timing comes from measured word timestamps instead of estimates.
All learnings were reimplemented in PromptForge's own code and
wording; no third-party code or prompt text was copied (sources
credited per feature below).

- **Snapshot chain** (`core.py`, `cinematic.py`, `batch.py`,
  `preview.py`) — every shot boundary is a named snapshot: shot
  *n* ends at `SNAP-{n:02d}`, shot *n+1* starts there, shot 1
  starts at `SNAP-00`, and the tail frame names the final one.
  `validate_snapshot_chain()` enforces the ids, their uniqueness,
  the tail-frame link and asset-reference resolution; `batch`
  carries the chain across segments as `<slug>/SNAP-NN` and
  auto-repairs broken links (recorded, never fatal). Cinematic
  beats state their snapshots in prose and `--format json`
  exposes `start_snapshot_id` / `end_snapshot_id` per timeline
  entry; preview cards show the chain. *(Structure learned from
  masonmosen/muse-video-prompt-skill's snapshot-ID continuity;
  reimplemented over the existing state chain.)*
- **`promptforge qc`** (`qc.py`, new) — post-generation frame QC.
  `qc board.json` generates a per-shot checklist from the board
  itself (first frame vs start snapshot, last frame vs end
  snapshot + 50% cut point, identity assets, snapshot continuity,
  guardrails, voiceover) plus the exact ffmpeg commands to
  extract first/last/seam frames (text only — PromptForge still
  executes nothing); `--observations obs.json` scores
  pass/fail/na judgements into a **ready / reshoot** verdict with
  the exact reshoot list. Unfilled checks count as `unchecked`,
  never as passes; structural plan problems are reported before
  frames are judged; unknown shots/checks/verdicts are rejected.
  Exit 0 ready, 1 reshoot/incomplete, 2 bad input. MCP gains
  `qc_storyboard`. *(Post-generation frame-check loop learned
  from muse-video-prompt-skill; checklist generated from our
  own contract fields.)*
- **Cinematic variants + dialogue + reference scope**
  (`cinematic.py`) — `--variant pov|talking-head` (strict
  first-person with the person barred from frame except
  hands/forearms; or lens-facing lip-sync framing with no
  visible camera/phone), `--dialogue LINE` (repeatable; quoted
  lip-sync lines in text, `dialogue.lines` + `lip_sync` in
  JSON), and a reference-scope declaration whenever
  `--character` locks an identity (reference identity/outfit/
  hairstyle only; ignore the reference's background/pose/
  lighting; ASCII filenames). All variants still self-check
  16/16. *(Field structure learned from the six-part template
  and its variants in muse-video-prompt-skill, MIT; wording is
  our own.)*
- **`promptforge subtitles`** (`transcript.py`, new) — the
  WhisperX data contract, landed as data support only (WhisperX
  itself stays an external upstream; nothing is imported).
  Parses WhisperX JSON (word `start`/`end`/`score`/`speaker`),
  plain Whisper word JSON, and segment-only JSON; unalignable
  words are interpolated and flagged, sub-0.4-confidence words
  are text-only, word-level speakers win over segment-level.
  Words regroup into cues on speaker/sentence/silence hard
  breaks with character/duration/reading-speed soft limits;
  output SRT or JSON (word contract preserved), plus
  `speaker_change_points()` for word-snapped clip boundaries.
  MCP gains `make_subtitles`. *(WhisperX is BSD-2-Clause; only
  its output format is consumed.)*
- **Skill references** (`skills/promptforge/references/`) — the
  single SKILL.md now loads two on-demand references
  (continuity-and-qc, subtitles) instead of growing the main
  file; the skill still passes its own checker at 100/100.
  *(Progressive-disclosure packaging pattern learned from
  remotion-dev/skills; content is our own.)*
- **`promptforge shotcard`** (`shotcard.py`, new) — the
  compositor's shot card as a generator: character lock → light
  list (setting, key, named point sources, no unnamed fill) →
  imperfection list (2–3 of the five defect families: light /
  lens / medium / focus / air) → blocking, with a style-anchor
  line and a capture-clean/add-grain-in-post note. Fifteen genre
  lighting rigs, `--defects` / `--key-light` / `--point` /
  `--character-json` overrides, `--quickref` (effect → light to
  place → sentence to write), text or JSON output. Lights are
  placed before defects because almost every defect is caused by
  light. MCP gains `make_shot_card`. *(Method learned from
  @caravfxaigc's shot-card breakdown; rigs and wording are our
  own.)*
- **Share cards** (`sharecard.py`, new) — `promptforge preview
  --share-card` renders the storyboard as a fixed 1200×630
  poster page (title, stats, proportional shot timeline,
  longest-shot spotlight) in the same self-contained design
  system; screenshot it and post it. MCP gains `share_card`
  (10 tools total).
- **Prompt sources map** (`docs/PROMPT-SOURCES.md`, new) — a
  curated index of 16 public prompt libraries with house rules
  (reference don't transplant, credit structure sources, licence
  discipline, lint everything adapted).
- **Title truncation fix** (`core.py`) — storyboard titles (and
  the prop label / voiceover subject) were cut with a raw
  `subject[:60]`, which could end mid-word ("…on w"). They now
  truncate at a word boundary with an ellipsis; CJK subjects
  hard-cut cleanly. Eval suite grows to 41 cases with a
  shotcard section-order case.
- **Version surfaces synced** — package, `server.json`, plugin
  and marketplace manifests and SKILL.md metadata all report
  1.3.0 (a test pins them together); README's stale version line
  and the skill's stale lint count (15 → 16) fixed.
- **Evals 34 → 39** — new `qc` and `subtitles` eval kinds;
  snapshot-rendering cases for storyboard and cinematic.
- **Examples** — `qc-example.md` and `subtitles-example.md`
  (with `whisperx-sample.json`) in the input → output →
  breakdown format, all real runs; storyboard/cinematic/preview
  examples regenerated with snapshot lines; Cookbook recipes
  #11 (frame-check before stitching) and #12 (word-timed
  subtitles).
- **QC verdicts**: four levels — `ready` / `post_fix` (guardrails or
  voiceover only: repair in post, exit 0) / `regenerate_segment`
  (identity, frame or continuity failure) / `reject` (broken plan).
  Observations may carry a `note` (what the frame actually shows,
  kept separate from the expectation); every report lists what frame
  QC cannot verify (audio, lip-sync, motion smoothness) for human
  final check; `--case-card` files a dated experiment card whose
  lessons feed back into restrictions and lint. Extraction commands
  add three midpoint frames per shot.
- **Restrictions as data**: every shot carries a structured
  `restrictions` list (failure taxonomy: interpenetration, morphing,
  skin smoothing, extra fingers, readable text, flicker) that QC
  checks item by item; character sheets gain an explicit
  `ref_scope` (what a reference image may donate, ASCII filename
  rule).
- **Capability cards**: each model dialect gains a dated capability
  card (hard limits, failure modes, upgrade route); a prompt
  demanding strict face-lock on Veo/Sora now warns and routes to
  Seedance's role-assigned references.
- **Skill packaging**: `agents/openai.yaml`, MUST/SHOULD/MAY rule
  strengths, a `references/cases/` experiment library (index +
  template), and tests that keep skill links, version lockstep and
  the examples index honest.
- **Tests**: 167 → 194, including snapshot-chain construction
  and break detection, batch cross-segment snapshot hand-off,
  QC checklist coverage, verdict scoring and rejection paths,
  frame-extraction commands, cinematic variants/dialogue/
  reference scope, WhisperX parsing/interpolation/confidence
  tiers, cue regrouping (speaker/sentence/CJK/segment-only),
  speaker-change points, Remotion-shaped millisecond cue
  fields, and CLI/MCP wiring for both new commands. Zero new
  dependencies; no network calls added.

## 1.2.0 — 2026-12-06

The design release. Two studies fed it: a high-star aesthetics round
(scoring models, color science, subtitle typography) and a design-skills
round that opened ten top design-skill repositories (Hallmark, Taste,
UI/UX Pro Max, jakubkrehel's craft skills, diagram-design, Archify,
Stitch and others) and extracted their rules at parameter level. Theme:
the tool's own face and its prompt vocabulary now follow measured
design rules instead of habits.

- **Preview UI rebuilt on a design system** (`preview.py`) — OKLCH
  design tokens (every literal color lives in `:root` only; all
  text/background pairs measured >= 4.5:1, body text >= 7:1 — the old
  footer measured 3.90:1 and failed), a five-step type scale, a fixed
  spacing scale, concentric radii (card 20 / padding 16 / code 4),
  white-ring surfaces, a conclusion-first summary, a proportional
  shot timeline with semantic shot-type tags (main / transition /
  effect / dialogue), span-tiered cards, click-to-select code blocks
  (zero scripts), focus-visible rings, reduced-motion and print
  rules. Still one self-contained offline HTML file.
- **lint-prompt 15 -> 16 items** — new item: *no empty aesthetic
  filler words*. Bare "cinematic", "epic", "stunning", "8K",
  "hyper-realistic", "beautiful lighting", "dynamic camera", render
  -engine names and numeric weight syntax name no camera, light,
  color or motion behaviour; two independent high-star prompt
  ecosystems ban the same list. Pass threshold scales (exit 1 below
  13/16). `fix-prompt` now strips filler words from the rebuilt
  prompt instead of carrying them into its beats (bundled example
  still 0/16 -> 16/16).
- **Genre-tiered skin rule** (`cinematic.py`) — pleasant genres
  (romance, healing, comedy, kids, education, travel, food, product,
  tech, sports) now model clean smooth skin with explicit guardrails
  (no acne, no pimples, no blemishes, no enlarged pores...). Skin-flaw
  wording such as "visible pores" is amplified by generators into
  acne-covered faces; realism in these genres comes from soft light
  and natural skin-tone transitions. Gritty genres keep environmental
  wear through their flaw banks. The imperfections lint item now also
  recognises the environmental flaw vocabulary (chipped, scuffed,
  dust, crooked...), so beauty-genre prompts pass honestly.
- **DESIGN.md** — the preview design tokens and rules recorded as the
  single source of truth for future preview revisions.
- **Tests**: 166 -> 167 (token discipline: no literal colors outside
  `:root`, inline styles carry data-driven values only).

## 1.1.0 — 2026-12-06

The continuity release, built from the round-2 competitive study
(`promptforge-research/round2-learning.md`: 12 more projects opened,
including the Seedance storyboard skill, awesome-seedance's 1,100+
case library and the Veo JSON prompt collections) plus two production
rules the maintainer brought from real editing work. Theme: a video
longer than one generation only works if the *motion* is continuous —
so characters now lock how they move, shots hand their exact end
state to the next shot, and cuts land mid-action.

- **Character identity lock, three-part** (`character.py`) — the lock prompt is now a structured identity lock: a stable token (`@C01`, the same C01 the storyboard asset list uses), an *inherit* list enumerated item by item (identity, each appearance fragment, outfit, palette, personality), a *do-not-inherit* list (the reference image's background, pose, composition, lighting, text — plus no cloning/duplicates/feature averaging), and a cross-shot clause for head turns, looking down, speaking and hands near the face. The sheet JSON carries the same structure under `identity_lock`, and `cinematic --character` renders its description as this @C01 lock.
- **Action signature** (`character.py`, new) — identity is not only a face: each sheet now locks the character's unique *way of moving* — centre of gravity, force sequence (ground → hips → torso → limbs), speed curve, dominant side, breath pattern, settle habit — rendered into the lock prompt so every shot generates the same movement, not just the same face. Fields can be overridden per character (`action_signature={...}` in code; `--dominant-side` / `--tempo` on the CLI); unknown fields are rejected.
- **Storyboard asset numbering + tail frame** (`core.py`) — every board numbers its assets once (`C01` character / `S01` scene / `P01` prop, the C/S/P scheme) and each shot lists its `asset_refs`. The board's `tail_frame` is no longer a static poster frame: it is the last shot's **action cut point** (see below).
- **Action cut points** (`core.py`, `cinematic.py`) — from real production practice: a cut lands *mid-action*, at 50% progress, and the next shot opens from a different viewpoint and completes the same action (a punch thrown in one shot is caught from the receiver's viewpoint in the next). Every storyboard shot carries `cut_point {action, progress_pct, next_viewpoint, resume_point}`; cinematic beats state the same rule in prose, and only the final beat resolves and freezes.
- **Start/end state chain** (`core.py`, `batch.py`) — every shot records a full `end_state` at its cut point — posture, motion direction/speed, gaze point, breath & fabric dynamics — and the next shot's `start_state` is that end state, verbatim; only the viewpoint changes. Shot 1 opens on a breathing character, never a frozen pose. `validate_state_chain()` enforces the chain; `batch` passes the final end state across segments (second 31 continues second 30's movement) and auto-repairs broken links, recording the repair instead of failing the item.
- **`cinematic --format json`** — the same prompt as structured JSON: `shot / subject / scene / visual_details / cinematography` split into named keys, `audio` split into mode/ambient/score/`tempo`/`vocal_style`, `dialogue.subtitles` as an explicit boolean `false`, plus `style_exclusions`, `quality`, `constraints` and `guardrails` — the shape Veo-style JSON workflows consume. Text and JSON are rendered from one shared parts builder, so they cannot drift. `lint-prompt` accepts JSON prompts too.
- **`cinematic --shot N`** (ROADMAP v1.1 item) — output only shot N (1-based) as a standalone single-shot prompt with the full stage context; out-of-range values exit 2. Works in both text and JSON formats.
- **lint-prompt 10 → 15 items** — the original ten plus five structure checks: negatives must be *named elements*, not instruction sentences (`don't show…` is flagged); camera-side imperfections must be present (focus breathing, exposure drift, highlight roll-off — not only subject flaws); a style-exclusion list must exist (genre packs gained a `style_exclusions` field: the adjacent styles each pack must not drift into); an explicit end state *chained* to a start state; and action cut points on the non-final beats. The pass threshold scales with the list (exit 1 below 12/15). `fix-prompt` rebuilds with the same builder, so it now repairs the new items too (bundled example: 0/15 → 15/15).
- **check-skill three-in-one** (ROADMAP v1.1 item) — `check-skill --full` merges the safety score, the full issue list and a concrete remediation for each issue into one output (JSON or text; SARIF still available). The atomic report is unchanged and remains the default.
- **Examples, rebuilt as teaching material** — every example now follows input （原稿） → output （成品） → breakdown （为什么： why it works, swappable slots, common pitfalls), and `examples/index.json` indexes them machine-readably. All outputs regenerated from real runs.
- **Docs** — Cookbook grows to ten recipes: #9 *the half-action cut* and #10 *action signature + the state chain* (both credited as real production practice, not project inventions); USAGE documents the new fields and flags; the failure→fix library was regenerated against the 15-item lint (its quoted scores are still recomputed by tests: naive 0/15, missing-aspect 10/15, no-camera-anchor 8/15, missing-guardrail 10/15, every fix 15/15).
- **Evals 31 → 34 cases** — new lint cases for imperative negatives and missing cut points, a storyboard case pinning the rendered asset/cut-point sections; cinematic and batch lint minimums now pin the full 15.
- **Tests**: 131 → 166, including the identity-lock structure, action-signature defaults/overrides/validation, JSON format shape and text/JSON beat agreement, `--shot` range handling, the five new lint items firing and not firing, the state chain holding by construction and being detected when broken, and batch cross-segment cut-point + end-state hand-off.

## 1.0.0 — 2026-12-06

The 1.0 milestone: the same local-first, zero-dependency toolkit,
now formally published and distribution-ready.

- **On PyPI** — `pip install promptforge-video` (distribution renamed in v0.9.1 because `promptforge-ai` was taken by an unrelated project; the GitHub repo, the `promptforge` import package and the `promptforge` command are unchanged). Releases publish automatically via Trusted Publishing (OIDC, no stored tokens) from the GitHub Release workflow.
- **MCP Registry ready** — `server.json` migrated to the current 2025-12-11 schema and validated with the official `mcp-publisher` (`server.json is valid`); the README carries the `mcp-name: io.github.lis022892-dot/promptforge` ownership marker the registry verifies against the published PyPI README. Submission itself is the maintainer step that follows this release (it must run against the 1.0.0 package, whose README carries the marker).
- **Model dialect layer, 4 targets** — Seedance, Kling, Veo and Sora rule packs as data files; `cinematic`/`storyboard --model-target` warns (never silently rewrites) on duration, aspect, character-limit and negative-field violations.
- **15 genre packs + camera anchor cards as data** — genres (epic … sports) and the four camera anchors live in `src/promptforge/data/` with index files and byte-pinned tests; adding one is a file + index entry, no code change.
- **Batch / project-file mode** — one JSON or Markdown manifest in, a folder of storyboards (+ optional cinematic prompts, index page and summary) out, with a per-item failure policy.
- **Evals + failure library** — 31 declarative eval cases run in CI (`promptforge eval`), and `docs/failure-cases.md` documents six real failure modes whose quoted scores are recomputed by tests so they cannot drift.
- **Bilingual docs** — English README plus a full Chinese version (`README.zh.md`), audited against the shipped CLI.
- **Security posture** — a full-repo audit (2026-12-05) found 0 high / 0 medium issues: zero runtime dependencies, a single network egress point (the provider layer, official endpoints only, keys read only from environment variables and scrubbed from error messages), no command execution, no telemetry. See `docs/V1.0-CHECKLIST.md` for the release-standard self-audit.
- **Honest status note** — the Grok for Builders application (submitted 2026-12-05) is still under review with no outcome at the time of this release; nothing in 1.0 depends on it.

## 0.9.1 — 2026-12-05

Distribution rename only — no functional changes.

- **PyPI distribution renamed `promptforge-ai` → `promptforge-video`** — the name `promptforge-ai` turned out to be already taken on PyPI by an unrelated project, so the pending Trusted Publisher registration and the first upload could not use it. The distribution name is now `promptforge-video` (`pip install promptforge-video`, `uvx promptforge-video mcp`, <https://pypi.org/project/promptforge-video/>). Updated everywhere the distribution name appears: `pyproject.toml`, the `server.json` package identifier, `docs/MCP.md`, `docs/RELEASING.md` (maintainer checklist), `docs/ROADMAP.md`, and the pinning test in `tests/test_skill_pack.py`.
- **Unchanged**: the GitHub repository (`lis022892-dot/promptforge-ai`), the import package (`promptforge`), the `promptforge` command, and the MCP registry name (`io.github.lis022892-dot/promptforge`).

## 0.9.0 — 2026-12-05

The series-production release: one manifest in, a folder of plans
out; five more genre packs; and a failure library whose scores are
recomputed by tests so it cannot drift from the tools.

- **Batch / project-file mode** (`src/promptforge/batch.py`, new `promptforge batch <file> -o <dir> [--cinematic] [--provider …] [--model …] [--model-target …]`) — reads a project manifest in either of two boring formats: JSON (`{"title": …, "items": [{"idea": …, "genre": "noir", "platform": "douyin", "seconds": 20, "shots": 4}]}`) or a Markdown list (one idea per line, first `#` heading = title, optional `| key=value, key=value` overrides). Writes per item a Markdown + JSON storyboard and (with `--cinematic`) a five-stage cinematic prompt with its real lint score, plus an `index.html` browsing page and an `index.json` summary (provider notices and per-item dialect warnings included). Failure policy: a malformed file is a hard error (exit 2, nothing written); one bad item is recorded as failed and the batch continues (exit 1). Recognised item keys: `idea`, `seconds`, `shots`, `platform`, `genre`, `duration`, `aspect`, `camera`; unknown keys are rejected, not ignored.
- **Five new genre packs** — noir, cyberpunk, documentary, food, sports, added the v0.8 way: one data file each in `src/promptforge/data/genres/` (tags/flaws/mid/ending) + an `index.json` entry, no code change in the loader. The storyboard genre table in `core.py` gains the same five (bilingual detection keys), so both generators now cover **15 genres**. Every new pack builds a lint **10/10** prompt, pinned by tests and evals.
- **Failure → fix case library** (`docs/failure-cases.md`) — six real failure modes in the ai-shortfilm evals/failure style: the naive one-liner (**0/10**), a missing aspect declaration (**9/10**), no camera/lens/focal anchor (**7/10**), a missing readable-text guardrail (**9/10**), negatives buried in the prompt body (Kling dialect warning, verbatim), and a 25 s plan submitted to Veo (over its 8 s single-generation maximum, warning verbatim). Each case quotes the bad text, the exact lint items / dialect warning it triggered, and the repaired result (fix-prompt **10/10** for the lint cases; **0 warnings** for the dialect cases). A dedicated test recomputes every quoted score and warning against the tools, so the document cannot silently go stale.
- **Eval suite 22 → 31 cases** — five cinematic cases pinning the new packs (required pack phrases + lint 10), two storyboard detection cases (food, sports), and a new `batch` eval kind (the runner executes a manifest into a temp dir and asserts ok/failed counts and per-item cinematic lint), including a bad-item-is-not-fatal case. All 31 pass; CI runs the suite as before.
- **Tests**: 109 → 127, including batch loading (JSON object / bare list / Markdown with overrides), six malformed-manifest rejections, per-item outputs and index contents, failure policy, model-target warning capture, provider passthrough fallback, CLI exit codes (0/1/2), the genre-asset integrity set grown to 15 packs, and the failure-library honesty tests.

## 0.8.0 — 2026-12-05

The distribution-and-regression release: everything needed to publish
on PyPI is in place (one maintainer step remains, documented, not
papered over), the generators gain a declarative regression suite, the
dialect layer doubles, and the genre packs become data.

- **PyPI publishing, prepared to the last maintainer step** — `pyproject.toml` metadata completed and verified (project URLs, expanded classifiers/keywords, license/readme rendering), and a new `.github/workflows/publish.yml` publishes to PyPI on GitHub Release via **Trusted Publishing (OIDC, `id-token: write`)** — the token-less flow PyPI recommends; no API token exists in the repo. Local verification: `python -m build` produces sdist + wheel, `twine check` passes both, and the wheel was installed into a clean virtualenv and smoke-tested across every command (`storyboard`, `cinematic`, `lint-prompt`, `fix-prompt`, `compare`, `preview`, `check-skill`, `--model-target` validation, MCP `initialize`/`tools/list` — server reports 0.8.0, 6 tools). `docs/RELEASING.md` documents the pipeline and the **one remaining maintainer step**: register on PyPI and add a (pending) Trusted Publisher with owner `lis022892-dot`, repository `promptforge-ai`, workflow `publish.yml`, environment `pypi`. The package is *not* on PyPI yet — that step needs the maintainer's own account. `server.json` version bumped in step (tests pin it to the package version).
- **Regression eval suite** (`src/promptforge/evals.py` + `evals/cases.json`, new `promptforge eval [--file] [--format text|json]`) — promptfoo's declarative lesson, kept zero-dependency (JSON cases, stdlib runner): **22 cases** across all five generators (lint score ranges, cinematic required phrases, storyboard genre/aspect/shape assertions, fix-prompt score lift, dialect warning triggers), each reported PASS/FAIL with reasons; any failure exits non-zero, and CI now runs `promptforge eval` on every push. The suite immediately earned its keep: it caught the 16 mm camera anchor scoring 9/10 (no lens named) — the anchor now names its Kern Switar lens, and the lint checklist recognises the brand.
- **Dialect layer v2: Veo + Sora** (`data/dialects/{veo,sora}.md`, from Google Cloud's Veo 3.1 model page + Vertex AI API reference and OpenAI's official Sora 2 prompting guide) — Veo 3.1: discrete **4/6/8 s** lengths, 16:9/9:16 only, ≤3 asset reference images, negatives in the separate `negativePrompt` parameter. Sora 2: discrete **4/8/12/16/20 s** `seconds` parameter, 16:9/9:16 sizes, ≤2 uploaded characters, dialogue in its own block, **no** negative-prompt field. The `Dialect` record gains `allowed_durations` (discrete-length validation: an in-range but unlisted length now warns) and `negative_field` (warnings name the right field per model). `--model-target` choices on `storyboard`/`cinematic` now come from the dialect registry: `{none,seedance,kling,veo,sora}`.
- **Genre packs are data files now** — the ten cinematic packs moved from a hard-coded dict in `cinematic.py` to `src/promptforge/data/genres/<name>.md` (four `key: value` lines per pack: tags/flaws/mid/ending) plus a machine-readable `index.json`; `GENRE_PACKS` is loaded from them at import, byte-for-byte identical (pinned by tests), and ships as package data. Adding a pack is now a file + an index entry — no code change.
- **Tests**: 86 → 109, including Veo/Sora limit matrices and discrete-duration validation, per-model negative-field naming, the eval runner (shipped suite all-pass, plus deliberately-wrong / crashing / unknown-kind cases proving the suite can fail), CLI eval wiring, and genre-asset integrity (index ↔ files ↔ loaded packs, original values, every pack still builds a 10/10 prompt).

## 0.7.0 — 2026-12-05

First release built from the round-1 competitive study (`promptforge-research/round1-similar-projects.md`): what the leading MCP servers, skill packs and single-model prompt projects do that PromptForge didn't — registry metadata, model dialects, and a skill distribution surface.

- **MCP Registry package** — new repo-root `server.json` written against the official MCP Registry schema (2025-09-29): name `io.github.lis022892-dot/promptforge`, description within the registry's 100-character cap, repository block, and a PyPI package entry (`promptforge-ai`, `uvx` runtime hint, stdio transport, `mcp` package argument) with the four headline provider keys declared as optional secret environment variables. `docs/MCP.md` is restructured around it: per-host install sections (Claude Code, Claude Desktop, Cursor, VS Code — including its `servers` vs `mcpServers` difference — Gemini CLI), MCP Inspector debugging, the "stdio server looks hung; it isn't" note, and the submission checklist. **Submission itself is prepared, not done**: the registry verifies PyPI package ownership (the package is not on PyPI yet) and `mcp-publisher login github` needs the maintainer's own account. Both blockers are documented in `docs/MCP.md`, not papered over.
- **Model dialect layer v1** (`src/promptforge/dialects.py` + `src/promptforge/data/dialects/{seedance,kling}.md`) — per-model documented rules, summarised from the vendors' official documentation (BytePlus ModelArk's Seedance 2.0 tutorial/prompt guide; Kling's official prompt guides and published API input schemas): Seedance 2.0 (4–15 s generations; ≤9 images / ≤3 videos / ≤3 audio, ≤12 files; `@Image 1`-style references that must each be assigned a role; seven aspect ratios; inline negatives) and Kling (3–15 s; 16:9 / 9:16 / 1:1 only; 2,500-character prompt cap; negatives belong in the separate `negative_prompt` field). `storyboard` and `cinematic` gain `--model-target {none,seedance,kling}`: violations (over-long duration, unsupported aspect, over-cap prompt, inline negatives for Kling, role-less reference talk for Seedance) print precise warnings to stderr. **Strategy: warn, never silently rewrite** — output and reported lint scores stay honest. Dialect sheets ship as package data (`pyproject` package-data added).
- **Agent Skill packaging** — new `skills/promptforge/SKILL.md` (Agent Skills spec: `name` matches its directory, description within 1–1024 chars, body well under the 500-line progressive-disclosure discipline) teaching an agent every PromptForge command, the dialect warnings, and the key-safety rules; plus `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` so the repo doubles as a Claude Code plugin marketplace. Dogfooding: the skill passes PromptForge's own `check-skill` at **100/100, grade A**, and a test keeps it that way.
- **`promptforge compare`** (the ROADMAP's v0.7 candidate #1) — one idea, both artefacts, one table: artefact type, shots/stages, character and word counts, both sides scored by the same cinematic lint (bundled example: storyboard 2/10 vs cinematic 10/10), what each carries and when to use which. `--full` appends both complete outputs. Fully offline.
- **Tests**: 65 → 86, including dialect limit/validation matrices (duration, aspect, char cap, negative-field and reference-role rules), board-level split warnings, CLI wiring with clean-stdout assertions, compare structure/format/CLI, and artefact tests pinning the `server.json` schema constraints, the SKILL.md spec constraints, manifest agreement, and the own-skill check-skill result.

## 0.6.0 — 2026-12-05

- **New: `promptforge preview`** (`src/promptforge/preview.py`) — renders a storyboard as **one self-contained HTML page**: shot cards with beat, timestamps, camera, full visual/negative prompts, English voiceover and beat notes, plus genre/platform/aspect chips and the consistency lock. Inline CSS only — no external resources, no scripts — so the file opens offline and can be shared as-is. Input is either a fresh idea (same `--seconds/--shots/--platform/--provider/--model` options as `storyboard`) or an existing storyboard JSON via `--from-json`; output goes to `-o file` or stdout. This ships the roadmap's long-standing "HTML storyboard preview page" item.
- **New: `promptforge fix-prompt`** (`src/promptforge/fixprompt.py`) — rebuilds a naive video prompt into a five-stage cinematic prompt by reusing the *same* machinery as `cinematic` (genre packs, camera anchoring, imperfection banks, handheld rule, beats, guardrails) and scores both sides with the *same* `lint_prompt`, so the comparison is honest: the bundled example goes **0/10 → 10/10**. Genre auto-detects from the prompt text (override with `--genre`); aspect defaults to 9:16 when the prompt says vertical/9:16, else 16:9. Input is a text argument or `--file`.
- **MCP: 4 → 6 tools** — new `preview_storyboard` (returns the HTML page) and `fix_prompt` (returns the before/after report). The original four tools are unchanged.
- **Examples library** (`examples/`) — four new files, all real CLI output (commands listed in `examples/README.md`): a complete storyboard, a complete cinematic prompt with its 10/10 self-check, the matching HTML preview page, and a fix-prompt before/after report.
- **Cookbook** (`docs/COOKBOOK.md`) — eight end-to-end recipes with complete commands: vertical-short workflow, character consistency, Grok enhancement, Skill vetting, `auto` provider mode, MCP client setup, HTML sharing pages, and one-command prompt rescue. Linked from the README and the usage guide, which also gains preview/fix sections.
- **Roadmap doc** (`docs/ROADMAP.md`) — the forward backlog in one place: v0.7 candidates (`compare` command, PyPI release preparation, MCP Registry submission materials), v0.8 candidates (real provider output gallery, more genre packs, batch/project-file mode) and long-term exploration (Web UI, video-generation API evaluation), with the items that need maintainer keys or decisions marked as such.
- **Tests**: 51 → 65, including HTML structure/field/escaping/self-containment tests, JSON round-trip and rejection, CLI preview from idea and from JSON, fix-prompt score lift (naive ≤3 → fixed ≥9), genre auto-detect/override, aspect detection, and MCP coverage for the two new tools plus the original four.

## 0.5.0 — 2026-12-05

- **Multi-provider LLM enhancement** (new, `src/promptforge/providers.py`): the v0.3.0 Grok-only client is generalised into one provider layer. New providers, each verified against the vendor's official docs: **OpenAI** (`https://api.openai.com/v1/chat/completions`, Bearer `OPENAI_API_KEY`, default `gpt-6.2-astra`), **Claude** (Anthropic Messages API `https://api.anthropic.com/v1/messages`, `x-api-key` + `anthropic-version: 2023-06-01`, native `system`/`max_tokens` format and `content[]` reply parsing, default `claude-opus-5-5`), **Gemini** (`https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`, `x-goog-api-key` from `GEMINI_API_KEY` or `GOOGLE_API_KEY`, native `contents/parts` format and `candidates[]` reply parsing, default `gemini-4-carbon`), **DeepSeek** (OpenAI-compatible `https://api.deepseek.com/chat/completions`, default `deepseek-chat`), **OpenRouter** (OpenAI-compatible `https://openrouter.ai/api/v1/chat/completions`, default `openai/gpt-4o`), and **custom** (any OpenAI-compatible endpoint via `PROMPTFORGE_CUSTOM_BASE_URL` / `PROMPTFORGE_CUSTOM_API_KEY` / `PROMPTFORGE_CUSTOM_MODEL`). Grok behaviour is unchanged; `promptforge.grok` remains as a backward-compatible shim.
- **`--provider auto`**: picks the first provider with credentials in the environment, in the fixed priority **grok → openai → claude → gemini → deepseek → openrouter → custom**; with no key anywhere it is plain local generation. Per-provider model overrides follow one pattern: `--model`, then `PROMPTFORGE_<PROVIDER>_MODEL`, then the built-in default.
- **CLI / MCP**: `storyboard --provider` now accepts `{local,grok,openai,claude,gemini,deepseek,openrouter,custom,auto}`; MCP `make_storyboard` / `storyboard_srt` accept the same provider list (defaults unchanged). Board JSON now carries a generic `enhanced: true|false` flag (`grok_enhanced` is still set for Grok, for compatibility).
- **Key safety (unchanged, now enforced for all providers)**: keys are read only from environment variables, never hard-coded, written to a file, or printed; server error details are scrubbed of the key before they can reach a notice. Tests assert a fake key never appears in any notice — including when a mock server echoes the key back in its error message.
- **Fallback (unchanged)**: no key, HTTP error, network error or unusable reply → local offline storyboard plus a clear notice, for every provider.
- **Docs**: README gains a multi-provider comparison table, an `auto` / `custom` guide, and keeps the "Building with Grok" chapter; USAGE and MCP guides updated. Note: no real API keys were available during development, so every provider is covered by mocked-network tests only — no live API call has been made.
- **Tests**: 29 → 51, including per-provider request construction (URL / auth header / model / body), Anthropic and Gemini native-format request *and* response parsing, no-key and error fallbacks for every provider, key-leak assertions, and `auto` priority tests.
- Also in this release line: the skill checker's SARIF tool version now follows the package `__version__` instead of a hard-coded string.

## 0.4.0 — 2026-12-05

- **New: cinematic 5-stage prompt builder** (`promptforge cinematic`) —
  generates model-ready video prompts in the five-stage structure used by
  top AI-short-film creators: core-theme tags, character & scene with
  deliberate imperfections, real camera/lens anchoring (IMAX + Panavision,
  ARRI Alexa 65, anamorphic, 16mm), breath-like handheld camera rules,
  per-second storyboard beats, an empty ending, production-audio-only
  rule and no-readable-text guardrails. Ten genre packs.
- **New: `promptforge lint-prompt`** — scores any video prompt against a
  10-item cinematic checklist (camera body, lens, focal/aperture,
  imperfections, beats, camera rule, quiet ending, audio rule,
  guardrails, aspect). Generated prompts self-check at 10/10; a naive
  "epic cinematic 4K" prompt scores 3/10.
- 29 tests.


## 0.3.0 — 2026-12-05

- **Grok / xAI provider** (new, `src/promptforge/grok.py`): optional storyboard enhancement with a Grok model via xAI's OpenAI-compatible API (`https://api.x.ai/v1`, `/chat/completions`), implemented with the standard library only (`urllib`) — still zero dependencies. Default model `grok-4.7` (per the official xAI docs), overridable via `--model` or `PROMPTFORGE_GROK_MODEL`.
- **Key safety**: the API key is read only from the `XAI_API_KEY` environment variable; it is never hard-coded, written to a file, or included in any notice or error message.
- **Fallback**: with `--provider grok` but no key, or on any API/network error, generation falls back to the local offline storyboard and prints a clear notice (stderr on the CLI, a note in MCP Markdown output).
- **CLI**: `storyboard` gains `--provider {local,grok}` and `--model`.
- **MCP**: `make_storyboard` and `storyboard_srt` accept optional `provider` / `model` arguments (defaults unchanged, fully backward compatible); server version now reports the package version.
- **Docs**: new "Building with Grok" README section (setup, examples, fallback behaviour); the roadmap's "Optional OpenAI-compatible endpoint" item is now shipped as the Grok/xAI integration; usage guide updated.
- **Tests**: 13 → 22, including mocked-network Grok tests (request construction with the env key, no-key fallback, HTTP-error fallback without key leakage, network-error fallback, unusable-reply fallback).

## 0.2.0 — 2026-12-05

- **Genres**: 4 → 10 (added product, education, travel, horror, kids, tech), bilingual EN/中文 detection.
- **Platforms**: presets for short / douyin / tiktok / youtube / bilibili / square with aspect ratios and production notes.
- **Beats**: extended from 5 to 10 story beats; shots now carry start/end timestamps.
- **Character sheets** (new): consistency lock prompt, 6 turnaround prompts, 6 expression prompts, Do/Don't checklist. CLI `character` + MCP tool `make_character_sheet`.
- **Exporters** (new): SRT subtitles and CSV shot lists from any storyboard. CLI `--format srt|csv`, MCP tool `storyboard_srt`.
- **Skill checker**: more secret patterns (GitHub PAT, Google API key, Slack token, JWT), more risk patterns (base64 decode pipe, chmod 777, sudo, shell=True, eval/exec, hidden-behaviour instructions), a 0–100 safety score with A–F grade, text report, and SARIF output for GitHub code scanning.
- **Docs**: full usage guide, MCP guide, contributing guide, security policy.
- **Tests**: 6 → 13.

## 0.1.0 — 2026-12-05

- Initial release: storyboard generator (4 genres), Agent Skill validator, MCP server with 2 tools, CLI, CI, MIT license.
