"""CLI: promptforge storyboard | character | check-skill | cinematic | shotcard | lint-prompt | fix-prompt | preview | compare | batch | eval | qc | subtitles | auto | cases | dry-run | assets | motion | moves | camera | lottie | realism | mcp"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .character import character_to_markdown, make_character_sheet
from .core import PLATFORMS, make_storyboard, to_markdown
from .dialects import TARGETS as MODEL_TARGETS
from .exporters import to_csv, to_srt
from .shotcard import GENRE_RIGS
from .skillcheck import check_skill, to_sarif


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="promptforge", description="PromptForge AI — local-first storyboard + character sheets + Agent Skill checker")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("storyboard", help="one-line idea -> storyboard")
    s.add_argument("idea")
    s.add_argument("--seconds", type=int, default=25)
    s.add_argument("--shots", type=int, default=5)
    s.add_argument("--platform", choices=sorted(PLATFORMS), default="short")
    s.add_argument("--segment", choices=["full", "seg1"], default="full",
                   help="narrative segment role: full (complete arc) or seg1 (first half of a two-segment film — opens the Gap, turn/payoff deferred to the continuation)")
    s.add_argument("--format", choices=["md", "json", "srt", "csv"], default="md")
    s.add_argument("--provider", choices=["local", "grok", "openai", "claude", "gemini", "deepseek", "openrouter", "custom", "auto"], default="local",
                   help="local (default, offline), a provider name (grok/openai/claude/gemini/deepseek/openrouter/custom — enhance via that API, needs its *_API_KEY env var, falls back to local without one), or auto (first key found, priority grok > openai > claude > gemini > deepseek > openrouter > custom)")
    s.add_argument("--model", default=None,
                   help="model for the chosen provider (default: PROMPTFORGE_<PROVIDER>_MODEL env var, else the provider's built-in default)")
    s.add_argument("--model-target", choices=MODEL_TARGETS, default="none",
                   help="validate the storyboard against a video model's documented limits (dialect layer: seedance / kling / veo / sora); warnings go to stderr, output is never silently rewritten")
    s.add_argument("--reference", default=None,
                   help="casebook reference case (id or free text, e.g. milk-wave-slow-motion or '参考牛奶浪'): injects its camera/lighting/motion technique into the board (see: promptforge cases list)")
    s.add_argument("--assets", default=None, metavar="JSON",
                   help="asset registry JSON file (a list of register_asset entries, or {\"assets\": [...]}): pre-registered assets join the board registry; an entry matching C01/S01/P01 enriches it")

    ch = sub.add_parser("character", help="build a character consistency sheet")
    ch.add_argument("name")
    ch.add_argument("appearance")
    ch.add_argument("outfit")
    ch.add_argument("--palette", default="warm pastel")
    ch.add_argument("--personality", default="gentle and curious")
    ch.add_argument("--dominant-side", choices=["right", "left"], default=None,
                    help="action signature: which side leads the character's movements (default: right)")
    ch.add_argument("--tempo", default=None,
                    help="action signature: override the speed-curve line (e.g. 'everything slow and heavy, no quick moves')")
    ch.add_argument("--force-sequence", choices=["ground", "wrist", "breath", "hips", "custom"], default="ground",
                    help="action signature: where power starts (ground=feet first, wrist=swordsman, breath, hips=dancer; custom takes --force-sequence-text)")
    ch.add_argument("--force-sequence-text", default="", help="custom force-sequence sentence (with --force-sequence custom)")
    ch.add_argument("--portrait-lock", action="store_true", help="emit an exhaustively locked portrait JSON prompt instead of the sheet: every variable an image model could randomize is pinned (concrete values, absence locked as 'none', de-slop negatives, fixed guidance 4 / steps 28); structure after agentara/skills portrait-clone (MIT)")
    ch.add_argument("--spec", default=None, help="portrait-lock spec JSON file (nested sections mirroring the schema, plus name/medium/deviations); with --portrait-lock, overrides the positional appearance/outfit")
    ch.add_argument("--medium", default="phone photo", help="portrait-lock capture medium: 'phone photo', 'phone selfie video frame grab', 'video still', 'film scan', 'DSLR still' (drives post-processing)")
    ch.add_argument("--version", type=int, default=1, help="portrait-lock prompt_id version suffix")
    ch.add_argument("--format", choices=["md", "json"], default="md")

    c = sub.add_parser("check-skill", help="validate an Agent Skill folder (read-only)")
    c.add_argument("path")
    c.add_argument("--format", choices=["json", "text", "sarif"], default="json")
    c.add_argument("--full", action="store_true",
                   help="three-in-one report: score + issues + a concrete fix suggestion per issue, in one output")

    ci = sub.add_parser("cinematic", help="build a cinematic 5-stage video prompt")
    ci.add_argument("idea")
    ci.add_argument("--genre", default="epic")
    ci.add_argument("--duration", type=int, default=10)
    ci.add_argument("--aspect", choices=["16:9", "9:16"], default="16:9")
    ci.add_argument("--camera", choices=["imax", "alexa", "anamorphic", "16mm"], default="imax")
    ci.add_argument("--character", default=None, help="character description to lock across shots (rendered as the @C01 identity lock, with a reference-scope declaration)")
    ci.add_argument("--variant", choices=["none", "pov", "talking-head"], default="none",
                    help="pov: strict first-person (person never appears except hands/forearms at the frame edge); talking-head: subject faces the lens, lip-sync dialogue, no visible camera/phone")
    ci.add_argument("--dialogue", action="append", default=None, metavar="LINE",
                    help="a spoken line to script into the prompt (repeatable); rendered quoted with a lip-sync note, and as dialogue.lines in JSON")
    ci.add_argument("--format", choices=["text", "json"], default="text",
                    help="text (default): the five-stage prompt as prose; json: structured keys (shot/subject/scene/cinematography/audio/dialogue, subtitles as an explicit boolean) for Veo-style JSON workflows")
    ci.add_argument("--shot", type=int, default=None,
                    help="output only shot N (1-based) as a standalone single-shot prompt, with the full stage context")
    ci.add_argument("--prop", default=None, help="signature prop label for @P01 (gets a state chain across the beats: rest -> pick-up -> put-back)")
    ci.add_argument("--prop-fixed", action="store_true", help="the prop never moves (one state for the whole film)")
    ci.add_argument("--force-sequence", choices=["ground", "wrist", "breath", "hips", "custom"], default="ground",
                    help="where the character's power starts (ground=feet first, wrist=swordsman, breath, hips=dancer; custom takes --force-sequence-text)")
    ci.add_argument("--force-sequence-text", default="", help="custom force-sequence sentence (with --force-sequence custom)")
    ci.add_argument("--dance-style", choices=["ballet", "classical", "kpop", "latin"], default=None,
                    help="with --genre dance: choreography style (default ballet-modern); cuts land on musical accents")
    ci.add_argument("--tempo", choices=["slow", "mid", "fast"], default=None, help="dance tempo feel (default: the style's own)")
    ci.add_argument("--self-check", action="store_true", help="append the 18-item lint score")
    ci.add_argument("--model-target", choices=MODEL_TARGETS, default="none",
                    help="validate the prompt against a video model's documented limits (dialect layer: seedance / kling / veo / sora); warnings go to stderr, the prompt is never silently rewritten")
    ci.add_argument("--reference", default=None,
                    help="casebook reference case (id or free text): injects its camera/lighting/composition/motion technique and guardrails (see: promptforge cases list)")

    sc = sub.add_parser("shotcard", help="build a compositor shot-card prompt: character lock -> light list -> imperfection list -> blocking (lights are placed before defects, because almost every defect is caused by light)")
    sc.add_argument("idea", nargs="?", help="the shot idea (not needed with --quickref)")
    sc.add_argument("--genre", choices=sorted(GENRE_RIGS), default="epic", help="genre lighting rig (default: epic)")
    sc.add_argument("--character", default=None, help="character description to lock (@C01 identity lock, written once, never re-described)")
    sc.add_argument("--character-json", default=None, help="character sheet JSON file (promptforge character --format json) to reuse its @C01 lock instead of --character")
    sc.add_argument("--defects", default=None, help="comma-separated 2-3 defect families from light,lens,medium,focus,air (default: the genre rig's picks)")
    sc.add_argument("--action", default=None, help="the one clear action for the blocking section (default: derived from the idea)")
    sc.add_argument("--dialogue", default=None, help="a spoken line for the blocking section")
    sc.add_argument("--setting", default=None, help="override the light list's setting line")
    sc.add_argument("--key-light", default=None, help="override the key light description")
    sc.add_argument("--point", action="append", default=None, metavar="SOURCE", help="a named point light source (repeatable; overrides the rig's point sources)")
    sc.add_argument("--aspect", choices=["16:9", "9:16", "1:1", "2.39:1"], default="16:9")
    sc.add_argument("--format", choices=["text", "json"], default="text")
    sc.add_argument("--quickref", action="store_true", help="print the defect quick reference (effect -> light to place -> sentence to write) instead of a card")
    sc.add_argument("--move", default=None, help="camera move from the move library (see: promptforge moves list), e.g. slow_push, half_orbit, fpv_dive")
    sc.add_argument("--emotion", default=None, help="emotion tag (tension, loneliness, longing, awe, ...): suggests a move when --move is absent")
    sc.add_argument("--composition", default=None, help="composition rule (scale_contrast, delayed_reveal, negative_space, ...)")
    sc.add_argument("--lighting-setup", default=None, help="named lighting setup (sweep_light, practical_pool, golden_hour, ...) replacing the rig key light")
    sc.add_argument("--reference", default=None,
                    help="casebook reference case (id or free text): its lighting technique feeds the key light (explicit --key-light wins; see: promptforge cases list)")

    lp = sub.add_parser("lint-prompt", help="score any video prompt against the 18-item cinematic checklist (camera/lens/focal anchors, imperfections, beats, movement, quiet ending, audio rule, text guardrail, aspect — plus v1.1: named-element negatives, camera imperfections, style exclusions, explicit end state + chained start state, action cut points — plus v1.2: no empty aesthetic filler words — plus v1.7: subject-native composition anchor, material-motion rule). Accepts a JSON prompt file too.")
    lp.add_argument("path", help="text file containing the prompt (plain text or JSON)")
    lp.add_argument("--dialect", choices=MODEL_TARGETS, default=None,
                    help="model dialect for spec-honesty warnings (default: muse ceiling rules)")
    lp.add_argument("--genre", default=None,
                    help="genre for sound-layer and length-budget warnings (default: auto-detect)")
    lp.add_argument("--seconds", type=float, default=None,
                    help="segment seconds for the action-density cap (default 10)")
    lp.add_argument("--has-refs", action=argparse.BooleanOptionalAction, default=None,
                    help="whether reference images are attached (default: unverifiable)")

    rl = sub.add_parser("realism", help="realism layer (v2.4): detect the real-world process pack for an idea (makeup/cooking/drinks/crafts/instrument/sports/gardening/painting), print its process staging block, and optionally score a prompt file for fake tells (prop contact, gradual build, check-and-adjust, material edges, set perfection, light discipline, split panels); exit 1 when the score is below threshold")
    rl.add_argument("idea", help="the one-line idea the process is detected from")
    rl.add_argument("--prompt", default=None,
                    help="optional prompt text file to score for fake tells")
    rl.add_argument("--style", choices=["live", "anime"], default="live",
                    help="visual style for the staging block (default live)")
    rl.add_argument("--compact", action="store_true",
                    help="print the compact block used for char-limited dialects")
    rl.add_argument("--gravity", default=None,
                    help="physics vocabulary (v2.5): gravity earth/moon/space or a scale number; appends the quantified physics sentence")
    rl.add_argument("--restitution", type=float, default=0.2,
                    help="bounce coefficient 0-1 (0.1-0.3 wood/flesh, 0.6-0.8 basketball)")
    rl.add_argument("--friction", type=float, default=0.5,
                    help="friction coefficient (0.1 ice, 0.5 wood floor, >=1 rubber)")
    rl.add_argument("--damping", type=float, default=0.1,
                    help="linear damping (0 vacuum, 0.5 water drag)")

    ss = sub.add_parser("shotspec", help="single-shot spec (v2.6): cut one continuous shot into a second-by-second timeline (0.3-0.6s segments with timecodes and perception order), a physical camera trajectory (path verbs, roll, blur, near/far parallax), a BPM beat map with turn points aligned to the nearest beat, element-derived negatives (window frame -> no bent frames, roll -> no auto-leveled horizon), and light-zone transitions; prints paste-ready prompt text or JSON")
    ss.add_argument("idea", help="the one-line idea for the single shot")
    ss.add_argument("--seconds", type=float, default=8.0,
                    help="shot duration in seconds (default 8)")
    ss.add_argument("--bpm", type=float, default=None,
                    help="music tempo for the beat map (default: assumed 120 BPM grid)")
    ss.add_argument("--trajectory", default=None,
                    help="camera trajectory template: selfie_whip_arc / push_orbit / dolly_reveal / whip_pan_settle / orbit_rise (default: auto-selected from the idea)")
    ss.add_argument("--elements", default=None,
                    help="comma-separated shot elements for negative derivation: window_frame,camera_roll,close_fabric,mirror,phone_selfie,water,text_surface,hands_closeup (default: detected from the idea)")
    ss.add_argument("--format", choices=["md", "json"], default="md",
                    help="md prints the paste-ready prompt text; json prints the spec dict")

    rt = sub.add_parser("route", help="goal-first genre routing over the six Muse schools: 起号练手/带货/分成/接单/连载 -> ranked schools + genres with budget bands and red lines")
    rt.add_argument("goal", help="creator goal: 起号练手, 带货, 分成, 接单 or 连载 (aliases accepted)")
    rt.add_argument("--monetization", default=None, help="money path filter that re-ranks routes (e.g. 分成, 带货, 会员订阅)")
    rt.add_argument("--format", choices=["text", "json"], default="text")

    vs = sub.add_parser("verify-specs", help="verify claimed media specs against the real file (ffprobe): reports every spec the model ignored (e.g. claimed 15s 4K 30fps, actual 10.11s 720p 24fps); exit 1 when any claim is ignored")
    vs.add_argument("path", help="media file to probe")
    vs.add_argument("--claimed", required=True, help="claim string, e.g. \"15s 4K 30fps\" or \"15秒 超高清 30帧\"")
    vs.add_argument("--format", choices=["text", "json"], default="text")

    ac = sub.add_parser("acts", help="split a storyboard JSON into ≤10s acts (Muse multi-act discipline): verbatim subject paragraph + visual symbol per act, chained via resume_from_snapshot_id; exit 1 when the act contract fails")
    ac.add_argument("--from-json", required=True, help="storyboard JSON file")
    ac.add_argument("--max-seconds", type=float, default=10.0)
    ac.add_argument("--format", choices=["text", "json"], default="text")

    mv = sub.add_parser("moves", help="camera-move library: 29 structured moves with headings, speeds and cautions; seam-check a storyboard's motion continuity (30-degree rule)")
    mv_sub = mv.add_subparsers(dest="moves_cmd", required=True)
    mvl = mv_sub.add_parser("list", help="list moves, optionally by category or genre")
    mvl.add_argument("--category", default=None, help="basic, orbit_follow, impact_transition or focus_pov")
    mvl.add_argument("--genre", default=None, help="only moves suited to this genre")
    mvl.add_argument("--format", choices=["text", "json"], default="text")
    mvs = mv_sub.add_parser("seam", help="check a storyboard JSON (or comma-separated move names) for motion-heading breaks over 30 degrees; exit 1 on warnings")
    mvs.add_argument("source", help="storyboard JSON path, or comma-separated move names like slow_push,follow_front")
    mvs.add_argument("--format", choices=["text", "json"], default="text")

    cam = sub.add_parser("camera", help="parametric camera specs (v2.5): focal<->vertical-FOV bands (24/35/50/85mm, filmGauge=35), orbit/tilt, dolly vs zoom declaration, inertia damping; lint catches undeclared push-ins and near-pole tilts")
    cam_sub = cam.add_subparsers(dest="camera_cmd", required=True)
    cam_sub.add_parser("table", help="print the focal band table")
    cams = cam_sub.add_parser("spec", help="build a camera spec from flags; prints JSON + the prompt sentence")
    cams.add_argument("--focal", type=float, default=35, help="focal length mm (default 35)")
    cams.add_argument("--orbit", type=float, default=0, help="orbit travel degrees (azimuth)")
    cams.add_argument("--tilt", type=float, default=0, help="tilt degrees from level (+ down)")
    cams.add_argument("--dolly", default=None, metavar="FROM,TO", help="dolly distances in metres, e.g. 3,1.5")
    cams.add_argument("--zoom", default=None, metavar="FROM,TO", help="zoom factors, e.g. 1,2.5 (declare dolly OR zoom)")
    cams.add_argument("--pan", default=None, help="pan phrase, e.g. 'left to right'")
    cams.add_argument("--damping", action="store_true", help="inertia damping settle (factor 0.05)")
    caml = cam_sub.add_parser("lint", help="lint a camera/shot spec JSON (push-undeclared, tilt-pole, focal-fov-mismatch); exit 1 on warnings")
    caml.add_argument("spec", help="camera spec JSON file (or shot dict with move/text + camera fields)")
    caml.add_argument("--format", choices=["text", "json"], default="text")

    lo = sub.add_parser("lottie", help="export a motion spec to Lottie JSON (v2.5): composition header, null/shape layers, ks keyframes with bezier handles, springs sampled every 2-3 frames; validates before writing")
    lo.add_argument("--spec", default=None, metavar="JSON", help="motion spec JSON file (layers/keyframes/shape); omit for a personality demo")
    lo.add_argument("--personality", default="playful", help="demo personality when --spec is omitted (playful/premium/corporate/energetic)")
    lo.add_argument("--out", default=None, metavar="JSON", help="write the Lottie JSON to this file (default: print)")
    lo.add_argument("--check", default=None, metavar="JSON", help="validate an existing Lottie JSON file instead; exit 1 on errors")

    fp = sub.add_parser("fix-prompt", help="rebuild a naive video prompt as a five-stage cinematic prompt, with before/after lint scores")
    fp.add_argument("prompt", nargs="?", help="the naive prompt text (or use --file)")
    fp.add_argument("--file", default=None, help="read the prompt from a text file instead")
    fp.add_argument("--genre", default=None, help="genre pack to use (default: auto-detect from the prompt, else epic)")
    fp.add_argument("--duration", type=int, default=10)
    fp.add_argument("--aspect", choices=["16:9", "9:16"], default=None, help="default: 9:16 if the prompt says vertical/9:16, else 16:9")
    fp.add_argument("--camera", choices=["imax", "alexa", "anamorphic", "16mm"], default="imax")

    pv = sub.add_parser("preview", help="render a storyboard as one self-contained HTML page (shot cards, timestamps, prompts, voiceover)")
    pv.add_argument("idea", nargs="?", help="one-line idea (or use --from-json)")
    pv.add_argument("--from-json", default=None, help="load an existing storyboard JSON file (promptforge storyboard ... --format json) instead of generating")
    pv.add_argument("--seconds", type=int, default=25)
    pv.add_argument("--shots", type=int, default=5)
    pv.add_argument("--platform", choices=sorted(PLATFORMS), default="short")
    pv.add_argument("--provider", choices=["local", "grok", "openai", "claude", "gemini", "deepseek", "openrouter", "custom", "auto"], default="local",
                    help="same provider options as storyboard (ignored with --from-json)")
    pv.add_argument("--model", default=None, help="model for the chosen provider")
    pv.add_argument("--share-card", action="store_true", help="render the 1200x630 share card (poster layout: title, stats, shot timeline, longest-shot spotlight) instead of the full preview page — screenshot it and post it")
    pv.add_argument("--grid", type=int, choices=[6, 9], default=None,
                    help="render the print-ready panel grid instead: 6 = 3x2 pages, 9 = 3x3 pages; each panel carries description/camera/lighting/art direction/prompt/review sections with a review badge")
    pv.add_argument("--review", default=None, metavar="JSON",
                    help="with --grid: per-shot review JSON (dict keyed by shot index, or a list aligned with the shots; entries may carry score/max/findings/missing/beat_role) feeding the review badges; shots without an entry read unreviewed")
    pv.add_argument("-o", "--output", default=None, help="write the HTML to this file (default: print to stdout)")

    cp = sub.add_parser("compare", help="side-by-side: local storyboard vs cinematic prompt for one idea (offline)")
    cp.add_argument("idea")
    cp.add_argument("--seconds", type=int, default=25)
    cp.add_argument("--shots", type=int, default=5)
    cp.add_argument("--platform", choices=sorted(PLATFORMS), default="short")
    cp.add_argument("--genre", default="epic", help="cinematic genre pack")
    cp.add_argument("--duration", type=int, default=10, help="cinematic duration")
    cp.add_argument("--aspect", choices=["16:9", "9:16"], default="16:9")
    cp.add_argument("--camera", choices=["imax", "alexa", "anamorphic", "16mm"], default="imax")
    cp.add_argument("--full", action="store_true", help="also print both full outputs after the table")

    bt = sub.add_parser("batch", help="project-file mode: many ideas (JSON or Markdown list) -> a folder of storyboards (+ optional cinematic prompts), index.html and index.json")
    bt.add_argument("file", help="project file: .json ({\"items\": [{\"idea\": …}]}) or a Markdown list (one idea per line, optional | key=value overrides)")
    bt.add_argument("-o", "--out", default="batch-out", help="output directory (default: batch-out)")
    bt.add_argument("--cinematic", action="store_true", help="also write a five-stage cinematic prompt per item")
    bt.add_argument("--provider", choices=["local", "grok", "openai", "claude", "gemini", "deepseek", "openrouter", "custom", "auto"], default="local",
                    help="same provider options as storyboard, applied to every item")
    bt.add_argument("--model", default=None, help="model for the chosen provider")
    bt.add_argument("--model-target", choices=MODEL_TARGETS, default="none",
                    help="validate every storyboard against a video model's documented limits; warnings land in index.json and on stderr")

    ev = sub.add_parser("eval", help="run the declarative regression eval suite and report the pass rate (cases ship inside the package; a repo checkout's evals/cases.json takes precedence)")
    ev.add_argument("--file", default=None, help="path to the eval cases JSON (default: ./evals/cases.json in a repo checkout, else the packaged copy)")
    ev.add_argument("--format", choices=["text", "json"], default="text")

    qc = sub.add_parser("qc", help="post-generation frame QC: turn a storyboard JSON into a per-shot snapshot checklist, or score filled-in observations into a pass/reshoot verdict")
    qc.add_argument("board", help="storyboard JSON file (promptforge storyboard ... --format json)")
    qc.add_argument("--observations", default=None,
                    help="JSON observations file {\"shots\": {\"1\": {\"first_frame\": \"pass\", ...}}} — values pass/fail/na; scores the checklist instead of just printing it")
    qc.add_argument("--format", choices=["md", "json"], default="md")
    qc.add_argument("--case-card", default=None,
                    help="also write a dated experiment case card (prompt points, deviations, lessons slot) to this Markdown path")

    nc = sub.add_parser("narrative-check", help="run the N1-N5 narrative beat rules over a storyboard JSON or an auto package directory: spine completeness, single turn at 40-75%% with a value flip, dead shots + opening/final mirror, hook gate, causality & payoff discipline — scored 0-100 next to the 18-item prompt lint; exit 1 when blocked")
    nc.add_argument("path", help="storyboard JSON file (promptforge storyboard ... --format json) or an auto package directory containing storyboard.json")
    nc.add_argument("--format", choices=["md", "json"], default="md")

    st = sub.add_parser("subtitles", help="WhisperX / Whisper word-level JSON -> production subtitle cues (SRT or JSON), regrouped on speaker/sentence/silence breaks with reading-speed limits")
    st.add_argument("input", help="transcript JSON file (WhisperX output, Whisper word JSON, or segment JSON)")
    st.add_argument("--format", choices=["srt", "json"], default="srt")
    st.add_argument("--max-chars", type=int, default=42, help="max characters per cue (default 42; try 20 for CJK)")
    st.add_argument("--max-seconds", type=float, default=7.0, help="max seconds per cue (default 7.0)")
    st.add_argument("--min-seconds", type=float, default=0.8, help="min seconds per cue (default 0.8)")
    st.add_argument("--gap", type=float, default=0.6, help="silence longer than this (seconds) forces a cue break (default 0.6)")
    st.add_argument("--max-cps", type=float, default=20.0, help="max reading speed, characters per second (default 20)")
    st.add_argument("--speaker-labels", action="store_true", help="prefix cues with [SPEAKER_00] in SRT output")
    st.add_argument("-o", "--output", default=None, help="write to this file (default: stdout)")

    au = sub.add_parser("auto", help="one line in, a complete production package out: storyboard with state/SNAP chains, per-shot lint-checked prompts (18/18), shot cards, edit decisions, audio plan, QC checklist, preview + share card, MANIFEST with every score")
    au.add_argument("idea", help="one-line idea for the film")
    au.add_argument("--model", choices=["generic", "seedance", "kling", "veo", "sora"], default="generic",
                    help="target video model: dialect adaptation (duration snapping, reference roles, negative-prompt files) + capability card in MANIFEST")
    au.add_argument("--seconds", type=int, default=30, help="total film length in seconds (default 30)")
    au.add_argument("--aspect", choices=["16:9", "9:16", "1:1", "2.39:1"], default="16:9")
    au.add_argument("--genre", default=None, help="genre pack (default: auto-detected from the idea)")
    au.add_argument("--style", choices=["live", "anime"], default="live",
                    help="live (default): photoreal people, beauty from light and skin translucency; anime: cel shading, clean line art, two-tone hard shadows, anime eye highlights, flowing hair locks")
    au.add_argument("--out", default=None, help="output directory (default: ./promptforge-package)")
    au.add_argument("--from-board", default=None, help="continue from a previous segment's storyboard JSON (inherits state/SNAP/axis/assets)")
    au.add_argument("--segment", choices=["full", "seg1"], default="full",
                    help="narrative segment role: seg1 builds the first half of a two-segment film (Gap open at the tail); continue it later with --from-board")
    au.add_argument("--time-skip", action="store_true", help="with --from-board: time has passed between segments")
    au.add_argument("--character", default=None, help="character lock text for @C01 (default: the idea itself; continuations inherit the previous lock)")
    au.add_argument("--prop", default=None, help="signature prop label for @P01 (e.g. 'the red mug'); the prop gets a state chain: rest -> pick-up -> put-back")
    au.add_argument("--prop-fixed", action="store_true", help="the prop never moves (fixed-mug proof: one state for the whole film)")
    au.add_argument("--force-sequence", choices=["ground", "wrist", "breath", "hips", "custom"], default="ground",
                    help="where the character's power starts (ground=feet first, wrist=swordsman, breath, hips=dancer; custom takes --force-sequence-text)")
    au.add_argument("--force-sequence-text", default="", help="custom force-sequence sentence (with --force-sequence custom)")
    au.add_argument("--dance-style", choices=["ballet", "classical", "kpop", "latin"], default=None,
                    help="dance genre style (default ballet-modern); choreography counted in bars of eight, cuts on musical accents")
    au.add_argument("--tempo", choices=["slow", "mid", "fast"], default=None, help="dance tempo feel (default: the style's own)")
    au.add_argument("--reference", default=None,
                    help="casebook reference case (id or free text): its technique is injected into the board, shot prompts and shot cards (see: promptforge cases list)")
    au.add_argument("--dry-run-gate", action="store_true",
                    help="run the compilation dry run over the board + compiled prompts before writing; a blocked verdict withholds shots/*.txt (only the dry-run report ships) and exits 1")

    ct = sub.add_parser("continue", help="continue a film from a previous storyboard JSON: the next segment inherits the end state, SNAP numbering, axis and asset locks, and resumes the tail cut action — build long films segment by segment without restarting")
    ct.add_argument("board", help="previous segment's storyboard JSON file")
    ct.add_argument("idea", nargs="?", default=None, help="one-line idea for the next segment (omit to print continuation suggestions)")
    ct.add_argument("--seconds", type=int, default=15, help="segment length in seconds (default 15)")
    ct.add_argument("--shots", type=int, default=3, help="shots in this segment (default 3)")
    ct.add_argument("--time-skip", action="store_true", help="time has passed between segments (enter on a dissolve and re-establish geography)")
    ct.add_argument("--format", choices=["json", "md"], default="md")
    ct.add_argument("--out", default=None, help="write the continuation board JSON to this file")

    vq = sub.add_parser("voice-qc", help="measure dialogue takes (pitch movement in semitones, pauses, speech rate) and rank them — flat intonation is the main failure this catches; pure-stdlib WAV analysis")
    vq.add_argument("takes", nargs="+", help="WAV take files to compare")
    vq.add_argument("--line", default="", help="the dialogue line the takes should say (enables pace + breath checks)")
    vq.add_argument("--expect-gender", choices=["female", "male"], default="", help="expected speaker gender: adds an F0 gender sanity gate (transcription cannot tell male from female voices; a mismatch costs 40 points)")
    vq.add_argument("--age-band", default="young adult", help="age band for the gender gate's pitch band (child/teen/young adult/adult/middle-aged/senior)")
    vq.add_argument("--json", action="store_true", help="machine-readable output")

    vd = sub.add_parser("voice-direct", help="direct one dialogue line: emotion, stress word, pauses, pace, prompt-ready voice spec and Chatterbox parameters")
    vd.add_argument("line", help="the dialogue line")
    vd.add_argument("--beat", default="", help="storyboard beat (Hook/Build/Detail/Turn/Payoff/Callback/Button/Reaction)")
    vd.add_argument("--speaker", default="", help="speaker profile text, e.g. 'young woman, early twenties'")
    vd.add_argument("--engine", default=None, help="target voice engine (chatterbox/qwen3-tts/cosyvoice3/dia/kokoro/omnivoice/f5-tts/chattts/indextts); adds a license guard verdict")
    vd.add_argument("--use", default="commercial", choices=["commercial", "personal"], help="intended use for the license guard (default commercial: paid orders / monetized channels)")
    vd.add_argument("--design", action="store_true", help="print the structured voice-design spec (age band, pitch range, accent, emotion arc + per-engine renderings) as JSON")
    vd.add_argument("--json", action="store_true", help="machine-readable output")

    vs = sub.add_parser("voice-scene", help="direct a whole dialogue scene: per-turn emotion/stress/gaps plus a Dia [S1]/[S2] transcript for dialogue-native engines")
    vs.add_argument("turns", nargs="+", help='turns as "speaker:line", e.g. "female:So, did you read the ending?" "male:Twice."')
    vs.add_argument("--engine", default=None, help="target voice engine; adds a license guard verdict")
    vs.add_argument("--use", default="commercial", choices=["commercial", "personal"], help="intended use for the license guard (default commercial)")
    vs.add_argument("--json", action="store_true", help="machine-readable output")

    vr = sub.add_parser("voice-ref-qc", help="grade a voice-cloning reference WAV (duration, silence, clipping, SNR estimate, best 3-15 s window) with a ready/fixable/unusable verdict; pure-stdlib WAV analysis")
    vr.add_argument("reference", help="reference WAV file to grade")
    vr.add_argument("--json", action="store_true", help="machine-readable output")

    ve = sub.add_parser("voice-engines", help="list voice engines with licenses and the commercial-use guard verdict for each")
    ve.add_argument("--use", default="commercial", choices=["commercial", "personal"], help="intended use (default commercial)")

    ln = sub.add_parser("learn", help="aggregate past auto packages (manifest.json) into generator-improvement suggestions: recurring lint repairs, vividness/aesthetic misses, dialect warnings")
    ln.add_argument("paths", nargs="+", help="package directories or manifest.json files")

    bk = sub.add_parser("backends", help="list the backend registry: generation/render backends with capabilities, dialect bindings and planning cost models (prices are planning defaults, overridable per project)")
    bk.add_argument("--kind", choices=["video", "image", "tts", "music", "stock", "render"], default=None)
    bk.add_argument("--format", choices=["text", "json"], default="text")

    bg = sub.add_parser("budget", help="budget guard: estimate a storyboard's generation cost, reserve/reconcile spend against a project cap with an approval threshold, and keep the cost ledger (exit 1 when the guard blocks)")
    bg_sub = bg.add_subparsers(dest="budget_cmd", required=True)
    bge = bg_sub.add_parser("estimate", help="estimate a storyboard JSON's generation cost per shot, with retry buffer and low-high range")
    bge.add_argument("board", help="storyboard JSON file")
    bge.add_argument("--backend", default="generic-video", help="video backend name from the registry (default generic-video)")
    bge.add_argument("--attempts", type=float, default=1.3, help="attempts per shot incl. rejected takes (default 1.3)")
    bge.add_argument("--images-per-shot", type=float, default=1.0, help="anchor stills per shot (default 1; 0 disables)")
    bge.add_argument("--total", type=float, default=10.0, help="project budget cap in USD (default 10)")
    bge.add_argument("--threshold", type=float, default=0.50, help="single-action approval threshold in USD (default 0.50)")
    bge.add_argument("--mode", choices=["observe", "warn", "cap"], default="cap")
    bge.add_argument("--format", choices=["text", "json"], default="text")
    bgc = bg_sub.add_parser("check", help="preflight one paid action against the guard without reserving")
    bgc.add_argument("--ledger", required=True, help="cost ledger JSON (created on first reserve)")
    bgc.add_argument("--backend", required=True)
    bgc.add_argument("--operation", default="")
    bgc.add_argument("--seconds", type=float, default=0.0)
    bgc.add_argument("--count", type=float, default=0.0)
    bgc.add_argument("--total", type=float, default=10.0)
    bgc.add_argument("--threshold", type=float, default=0.50)
    bgc.add_argument("--mode", choices=["observe", "warn", "cap"], default="cap")
    bgr = bg_sub.add_parser("reserve", help="estimate + reserve one paid action (refuses over threshold/cap unless --approved covers the threshold)")
    bgr.add_argument("--ledger", required=True)
    bgr.add_argument("--backend", required=True)
    bgr.add_argument("--operation", default="")
    bgr.add_argument("--seconds", type=float, default=0.0)
    bgr.add_argument("--count", type=float, default=0.0)
    bgr.add_argument("--approved", action="store_true", help="a human approved this action (covers threshold + first-paid-use gates, never the cap)")
    bgr.add_argument("--total", type=float, default=10.0)
    bgr.add_argument("--threshold", type=float, default=0.50)
    bgr.add_argument("--mode", choices=["observe", "warn", "cap"], default="cap")
    bgre = bg_sub.add_parser("reconcile", help="close a reservation with actual spend")
    bgre.add_argument("--ledger", required=True)
    bgre.add_argument("--entry", required=True)
    bgre.add_argument("--actual", type=float, required=True)
    bgre.add_argument("--failed", action="store_true", help="the action failed (spend still counts)")
    bgf = bg_sub.add_parser("refund", help="cancel a reservation that will not execute")
    bgf.add_argument("--ledger", required=True)
    bgf.add_argument("--entry", required=True)
    bgs = bg_sub.add_parser("summary", help="ledger totals + the publishable cost line")
    bgs.add_argument("--ledger", required=True)
    bgs.add_argument("--format", choices=["text", "json"], default="text")

    pl = sub.add_parser("pipeline", help="declarative production pipeline presets: stages, artifact contracts, gates, review focus and success criteria as data")
    pl_sub = pl.add_subparsers(dest="pipeline_cmd", required=True)
    pl_sub.add_parser("list", help="list built-in pipeline presets")
    pls = pl_sub.add_parser("show", help="show one pipeline preset (name or JSON path)")
    pls.add_argument("name")
    pls.add_argument("--format", choices=["text", "json"], default="text")
    plv = pl_sub.add_parser("validate", help="validate a pipeline definition (artifact chain, backends, gates); exit 1 on errors")
    plv.add_argument("name", help="preset name or JSON path")
    plv.add_argument("--format", choices=["text", "json"], default="text")
    plu = pl_sub.add_parser("ugc", help="build a UGC hook×demo matrix: one shared demo + N hooks, one face per hook (attribution stays clean), per-video cost via the budget guard")
    plu.add_argument("--demo", required=True, help="demo spec JSON file ({\"title\", \"product_name\", \"seconds\", ...})")
    plu.add_argument("--hooks", required=True, help="hooks JSON file (list of {id, text, claim, bridge, numbers})")
    plu.add_argument("--faces", required=True, help="faces JSON file (list of {id, ...}; paired 1:1 with hooks)")
    plu.add_argument("--budget", type=float, default=15.0, help="matrix budget cap USD for the cost verdict")
    plu.add_argument("--format", choices=["md", "json"], default="md")

    ast = sub.add_parser("assets", help="asset license ledger: provenance for every asset (provider, license, original URL, usage); missing license evidence blocks publishing")
    ast_sub = ast.add_subparsers(dest="assets_cmd", required=True)
    asv = ast_sub.add_parser("validate", help="validate a ledger JSON; exit 1 when not publishable")
    asv.add_argument("ledger")
    asv.add_argument("--format", choices=["text", "json"], default="text")
    ass = ast_sub.add_parser("summary", help="ledger totals by source/license + publishable verdict")
    ass.add_argument("ledger")
    ass.add_argument("--format", choices=["text", "json"], default="text")
    asc = ast_sub.add_parser("scaffold", help="build a ledger skeleton from a storyboard JSON (one generated entry per shot)")
    asc.add_argument("--board", required=True)
    asc.add_argument("--provider", default="")
    asc.add_argument("--model", default="")
    asc.add_argument("-o", "--output", default=None, help="write to this file (default: stdout)")
    asr = ast_sub.add_parser("register", help="register one asset into a registry JSON file (typed id auto-numbered: C/S/P/PRD/KF/REF + two digits; the file is created when missing)")
    asr.add_argument("--registry", required=True, help="registry JSON file (a list of asset entries, or {\"assets\": [...]})")
    asr.add_argument("--type", required=True, choices=["character", "scene", "prop", "product", "keyframe", "reference"], help="asset type (drives the id prefix)")
    asr.add_argument("--label", required=True, help="human-readable asset name/description")
    asr.add_argument("--id", default=None, help="explicit asset id (default: next free number for the type)")
    asr.add_argument("--reference-path", default="", help="reference image/file path anchoring this asset")
    asr.add_argument("--reference-scope", default="", help="what the reference anchors (e.g. identity, scene, prop)")
    asr.add_argument("--lock-text", default="", help="identity wording pasted into prompts for this asset")
    asr.add_argument("--canonical", action=argparse.BooleanOptionalAction, default=None, help="mark as the authoritative version (default: true for a reference asset with a path, else false)")
    asr.add_argument("--snapshot-id", default=None, help="keyframes only: the SNAP id this keyframe freezes")
    asr.add_argument("--first-shot", type=int, default=None, help="first shot index referencing this asset")
    asr.add_argument("--shots", default=None, help="comma-separated shot indices referencing this asset")
    ascr = ast_sub.add_parser("check-refs", help="check a storyboard's asset reference chain against its registry: unregistered @ID mentions and missing references are errors (exit 1), registered-but-unreferenced assets are warnings")
    ascr.add_argument("board", help="storyboard JSON file")
    ascr.add_argument("--registry", default=None, help="registry JSON file to check against (default: the board's own assets)")
    ascr.add_argument("--ledger", default=None, help="asset ledger JSON: its registry_id entries form the registry to check against (ignored when --registry is given)")
    ascr.add_argument("--format", choices=["text", "json"], default="text")

    ck = sub.add_parser("checkpoint", help="segment checkpoints: per-segment state with artifact checksums; resume runs only unfinished or stale segments (max attempts per segment, default 3)")
    ck_sub = ck.add_subparsers(dest="checkpoint_cmd", required=True)
    cki = ck_sub.add_parser("init", help="create/refresh checkpoint state from a storyboard or a segment list")
    cki.add_argument("--state", required=True, help="checkpoint state JSON path")
    cki.add_argument("--board", default=None, help="storyboard JSON (segments = one per shot)")
    cki.add_argument("--segments", default=None, help="comma-separated segment ids")
    cki.add_argument("--project", default="")
    cki.add_argument("--max-attempts", type=int, default=3)
    cks = ck_sub.add_parser("status", help="show per-segment state (done only when the artifact checksum verifies)")
    cks.add_argument("--state", required=True)
    cks.add_argument("--format", choices=["text", "json"], default="text")
    ckr = ck_sub.add_parser("resume", help="print the resume plan: segments to run, blocked segments, next segment")
    ckr.add_argument("--state", required=True)
    ckr.add_argument("--format", choices=["text", "json"], default="text")
    ckst = ck_sub.add_parser("start", help="mark a segment in progress (counts an attempt)")
    ckst.add_argument("--state", required=True)
    ckst.add_argument("segment")
    ckd = ck_sub.add_parser("done", help="mark a segment done with its artifact (checksum recorded)")
    ckd.add_argument("--state", required=True)
    ckd.add_argument("segment")
    ckd.add_argument("--artifact", required=True)
    ckf = ck_sub.add_parser("fail", help="mark a segment failed with an error note")
    ckf.add_argument("--state", required=True)
    ckf.add_argument("segment")
    ckf.add_argument("--error", default="")
    ckrs = ck_sub.add_parser("reset", help="send a segment back to pending")
    ckrs.add_argument("--state", required=True)
    ckrs.add_argument("segment")

    cs = sub.add_parser("cases", help="case technique library: structured lessons from real productions, injectable via --reference on storyboard/cinematic/shotcard/auto")
    cs_sub = cs.add_subparsers(dest="cases_cmd", required=True)
    csl = cs_sub.add_parser("list", help="list casebook cases (id, title, genres, tags)")
    csl.add_argument("--genre", default=None, help="only cases tagged with this genre key")
    csl.add_argument("--format", choices=["text", "json"], default="text")
    css = cs_sub.add_parser("show", help="show one case in full (technique dimensions, evidence, applicability)")
    css.add_argument("case_id", help="case id (see: promptforge cases list)")
    css.add_argument("--format", choices=["text", "json"], default="text")

    dr = sub.add_parser("dry-run", help="compilation dry run: every validator, one verdict, before generation money moves — dialect limits, 18-item lint, static-word ban, continuity contracts, N1-N5 narrative, required fields, asset ledger, orphan subtitles; any error blocks (exit 1)")
    dr.add_argument("board", nargs="?", default=None, help="storyboard JSON file (or use --idea to generate one)")
    dr.add_argument("--idea", default=None, help="generate the board from this one-line idea instead of reading a file")
    dr.add_argument("--seconds", type=int, default=25, help="with --idea: total seconds (default 25)")
    dr.add_argument("--shots", type=int, default=5, help="with --idea: shot count (default 5)")
    dr.add_argument("--platform", choices=sorted(PLATFORMS), default="short", help="with --idea: platform preset")
    dr.add_argument("--reference", default=None, help="with --idea: casebook reference case to inject")
    dr.add_argument("--target", choices=MODEL_TARGETS, default="none", help="model dialect to validate against (default none: skip dialect checks)")
    dr.add_argument("--prompts", default=None, metavar="DIR", help="directory of compiled per-shot prompts (shots/shot-NN.txt or *.txt, negative files excluded): linted strictly by default")
    dr.add_argument("--strict", action=argparse.BooleanOptionalAction, default=None, help="strict lint: any shot below 18/18 is an error (default: strict with --prompts, advisory for board-only runs because storyboard visual_prompts are drafts)")
    dr.add_argument("--ledger", default=None, help="asset license ledger JSON to include in the check")
    dr.add_argument("--motion", default=None, metavar="JSON", help="motion match table JSON (from: promptforge motion match) to include in the check — template exists, one look across the film, every shot covered; errors block")
    dr.add_argument("--format", choices=["text", "json"], default="text")

    mo = sub.add_parser("motion", help="motion catalog: match storyboard shots to packaging templates (hook titles, data charts, chapter cards, product UI, steps/proof, end CTA) under one whole-film look; unmatched shots get a flagged category fallback")
    mo_sub = mo.add_subparsers(dest="motion_cmd", required=True)
    mom = mo_sub.add_parser("match", help="storyboard JSON -> motion match table (shot -> template -> look -> reason); the table is validated before it prints, exit 1 when invalid")
    mom.add_argument("board", help="storyboard JSON file")
    mom.add_argument("--look", default=None, help="pin the whole-film look (default: chosen from the board genre); see: promptforge motion looks")
    mom.add_argument("--out", default=None, metavar="JSON", help="also write the match table JSON to this file")
    mom.add_argument("--format", choices=["text", "json"], default="text")
    mol = mo_sub.add_parser("list", help="list catalog templates (id, category, beats, duration window)")
    mol.add_argument("--category", default=None, help="only this category (hook-title / data-chart / chapter-card / product-ui / steps-proof / end-cta)")
    mol.add_argument("--format", choices=["text", "json"], default="text")
    mok = mo_sub.add_parser("looks", help="list look presets (palette, type voice, motion feel, genre affinity)")
    mok.add_argument("--format", choices=["text", "json"], default="text")
    mod = mo_sub.add_parser("design", help="motion design tables (v2.1): personalities, easings, springs, emotion map and the quantified budgets; --personality/--easing/--emotion print one entry")
    mod.add_argument("--personality", default=None, help="one personality: playful / premium / corporate / energetic")
    mod.add_argument("--easing", default=None, help="one easing entry (e.g. md3-standard)")
    mod.add_argument("--emotion", default=None, help="one emotion mapping (joy / calm / urgency / sadness / surprise / elegance / playfulness)")
    mod.add_argument("--format", choices=["text", "json"], default="text")
    moa = mo_sub.add_parser("apply", help="apply a motion personality to a storyboard JSON: per-shot motion spec + quantified motion sentence in every prompt (default personality from the board genre)")
    moa.add_argument("board", help="storyboard JSON file")
    moa.add_argument("--personality", default=None, help="playful / premium / corporate / energetic (default: the genre's)")
    moa.add_argument("--out", default=None, metavar="JSON", help="write the updated board JSON to this file (default: print)")
    moa.add_argument("--format", choices=["text", "json"], default="json")
    moli = mo_sub.add_parser("lint", help="lint a motion spec JSON against the quantified budgets (stagger ≤500 ms, overshoot, secondary 30–50% at 50–100 ms, anticipation, follow-through, 1/3 rule, exit ratio); exit 1 on warnings")
    moli.add_argument("spec", help="motion spec JSON file (or a storyboard JSON: every shot's motion_design is linted)")
    moli.add_argument("--format", choices=["text", "json"], default="text")

    rp = sub.add_parser("replicate", help="measure a reference video (probe, scene cuts, motion minima, BPM strong-beat peaks) and build a replication prompt pack: dual-track routing (micro-physiology close-up vs strong-verb segmented), 10%%-grid coordinates, required sound layer, ASCII filename lint, stitch commands")
    rp.add_argument("video", nargs="?", help="reference video path (not needed with --measurements)")
    rp.add_argument("--measurements", default=None, metavar="JSON", help="measurements JSON from an external measurer (e.g. the Forge replication station) instead of measuring the video here")
    rp.add_argument("--idea", default="", help="what the reference shows, in one line (feeds the five-stage prompt)")
    rp.add_argument("--subject", default="", help="subject/character lock text reused verbatim across segments")
    rp.add_argument("--genre", default="healing", help="genre pack for the five-stage prompt (default: healing)")
    rp.add_argument("--sound", default=None, help="explicit sound layer text; required when the reference has no measurable audio (a pack without a sound layer is an error)")
    rp.add_argument("--coordinates", default=None, metavar="JSON", help="filled 10%%-grid coordinate sheet JSON (head/eyes/anchor percentages, viewer perspective)")
    rp.add_argument("--scale", choices=["auto", "close", "full"], default="auto", help="shot scale for track routing: close = micro-physiology, full = strong-verb, auto = decide from duration/cuts")
    rp.add_argument("--model-target", choices=MODEL_TARGETS, default="none", help="validate segment prompts against a video model's documented limits (dialect layer)")
    rp.add_argument("--out", default=None, metavar="DIR", help="write replication_pack.json + replication_pack.md into DIR (filenames ASCII-linted)")
    rp.add_argument("--format", choices=["md", "json"], default="md", help="stdout format when --out is not given")

    sub.add_parser("mcp", help="run the MCP server on stdio")

    args = p.parse_args(argv)
    if args.cmd == "replicate":
        from .replicate import (ascii_lint, build_pack, measure_video,
                                render_markdown)
        try:
            if args.measurements:
                measurements = json.loads(
                    Path(args.measurements).read_text(encoding="utf-8"))
            elif args.video:
                measurements = measure_video(args.video)
            else:
                print("promptforge: replicate needs a video path or "
                      "--measurements", file=sys.stderr)
                return 2
            coordinates = None
            if args.coordinates:
                coordinates = json.loads(
                    Path(args.coordinates).read_text(encoding="utf-8"))
            pack = build_pack(
                measurements, idea=args.idea, subject=args.subject,
                genre=args.genre, sound_layer=args.sound,
                coordinates=coordinates, scale=args.scale,
                model_target=args.model_target)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"promptforge: replicate failed: {exc}",
                  file=sys.stderr)
            return 2
        if args.out:
            out_dir = Path(args.out)
            out_dir.mkdir(parents=True, exist_ok=True)
            names = ascii_lint(["replication_pack.json",
                                "replication_pack.md"])
            (out_dir / names["names"][0]).write_text(
                json.dumps(pack, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8")
            (out_dir / names["names"][1]).write_text(
                render_markdown(pack), encoding="utf-8")
            print(f"wrote {out_dir / names['names'][0]} and "
                  f"{out_dir / names['names'][1]} "
                  f"(track {pack['routing']['track']}, "
                  f"{len(pack['segments'])} segment(s))")
            return 0
        if args.format == "json":
            print(json.dumps(pack, ensure_ascii=False, indent=2))
        else:
            print(render_markdown(pack))
        return 0
    if args.cmd == "continue":
        from .core import continuation_suggestions, make_continuation
        try:
            prev = json.loads(Path(args.board).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"promptforge: cannot read board {args.board}: {exc}", file=sys.stderr)
            return 2
        if not args.idea:
            print("Continuation suggestions for this film:")
            for s in continuation_suggestions(prev):
                print(f"  - {s}")
            print('Run again with a next line: promptforge continue '
                  f'{args.board} "your next line"')
            return 0
        try:
            board = make_continuation(prev, args.idea, total_seconds=args.seconds,
                                      shots=args.shots, time_skip=args.time_skip)
        except ValueError as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        problems = board["grammar"].get("continuation_problems", [])
        if problems:
            print("continuation contract violations:", file=sys.stderr)
            for p_ in problems:
                print(f"  - {p_}", file=sys.stderr)
            return 1
        if args.out:
            Path(args.out).write_text(json.dumps(board, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")
            print(f"wrote {args.out} (segment {board['continuity']['segment_index']}, "
                  f"snapshots {board['shots'][0]['start_snapshot_id']} -> "
                  f"{board['shots'][-1]['end_snapshot_id']})")
        if args.format == "json":
            print(json.dumps(board, ensure_ascii=False, indent=2))
        else:
            print(to_markdown(board))
        return 0
    if args.cmd == "voice-scene":
        from .voice import direct_scene
        turns = []
        for raw in args.turns:
            if ":" not in raw:
                print(f"promptforge: turn needs speaker:line, got {raw!r}", file=sys.stderr)
                return 2
            sp, ln = raw.split(":", 1)
            turns.append((sp.strip(), ln.strip()))
        scene = direct_scene(turns, engine=args.engine, use=args.use)
        if args.json:
            print(json.dumps(scene, ensure_ascii=False, indent=2))
        else:
            print(scene["markdown"])
        return 0
    if args.cmd == "voice-ref-qc":
        from .voice import reference_qc, reference_report
        try:
            if args.json:
                print(json.dumps(reference_qc(args.reference),
                                 ensure_ascii=False, indent=2))
            else:
                print(reference_report(args.reference))
        except (OSError, ValueError, EOFError) as exc:
            print(f"promptforge: voice-ref-qc failed: {exc}", file=sys.stderr)
            return 2
        return 0
    if args.cmd == "voice-engines":
        from .voice import engines_report
        print(engines_report(args.use))
        return 0
    if args.cmd == "voice-qc":
        from .voice import score_takes, takes_report
        try:
            if args.json:
                print(json.dumps(score_takes(args.takes, args.line,
                                             expected_gender=args.expect_gender,
                                             age_band=args.age_band),
                                 ensure_ascii=False, indent=2))
            else:
                print(takes_report(args.takes, args.line,
                                   expected_gender=args.expect_gender,
                                   age_band=args.age_band))
        except (OSError, ValueError, EOFError) as exc:
            print(f"promptforge: voice-qc failed: {exc}", file=sys.stderr)
            return 2
        return 0
    if args.cmd == "voice-direct":
        from .voice import direct_line, voice_spec
        d = direct_line(args.line, beat=args.beat, speaker=args.speaker,
                        engine=args.engine, use=args.use)
        if args.design:
            print(json.dumps(d["voice_design"], ensure_ascii=False, indent=2))
            return 0
        if args.json:
            from .voice import engine_markup
            print(json.dumps({**d, "spec": voice_spec(d, args.speaker),
                              "engine_markup": engine_markup(d, args.speaker)},
                             ensure_ascii=False, indent=2))
        else:
            print(f"Emotion: {d['emotion']} — {d['emotion_text']}")
            print(f"Stress: '{d['stress_word']}'  Pace: ~{d['pace_wps']} wps")
            print(f"Voice spec: {voice_spec(d, args.speaker)}")
            print(f"Chatterbox: exaggeration {d['chatterbox']['exaggeration']}, "
                  f"cfg_weight {d['chatterbox']['cfg_weight']}")
            from .voice import engine_markup
            mk = engine_markup(d, args.speaker)
            print(f"Dia: {mk['dia']}")
            print(f"Qwen3-TTS instruct: {mk['qwen_instruct']}")
            if "license" in d:
                lic = d["license"]
                print(f"License ({lic['engine']}, {lic['use']} use): "
                      f"{lic['verdict']} — {lic['license']}")
                if lic["warning"]:
                    print(f"WARNING: {lic['warning']}")
        return 0
    if args.cmd == "auto":
        from .auto import build_auto_package

        try:
            from_board = None
            if args.from_board:
                from_board = json.loads(Path(args.from_board).read_text(encoding="utf-8"))
            result = build_auto_package(args.idea, model=args.model,
                                        seconds=args.seconds,
                                        aspect=args.aspect,
                                        genre=args.genre,
                                        style=args.style,
                                        out_dir=args.out,
                                        from_board=from_board,
                                        time_skip=args.time_skip,
                                        character=args.character,
                                        prop=args.prop,
                                        prop_fixed=args.prop_fixed,
                                        force_sequence=args.force_sequence,
                                        force_sequence_text=args.force_sequence_text,
                                        dance_style=args.dance_style,
                                        tempo=args.tempo,
                                        narrative_segment=args.segment,
                                        reference=args.reference,
                                        dry_run_gate=args.dry_run_gate)
        except ValueError as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        print(result["summary"])
        gate = result["manifest"].get("dry_run")
        return 1 if gate is not None and not gate["ok"] else 0
    if args.cmd == "learn":
        from .learn import format_learn, learn_report

        print(format_learn(learn_report(args.paths)))
        return 0
    if args.cmd == "cinematic":
        from .cinematic import build_cinematic_json, build_cinematic_prompt, lint_prompt
        try:
            out = build_cinematic_prompt(args.idea, genre=args.genre,
                                         duration=args.duration, aspect=args.aspect,
                                         camera=args.camera, character=args.character,
                                         shot=args.shot, variant=args.variant,
                                         dialogue=args.dialogue,
                                         prop=args.prop,
                                         prop_fixed=args.prop_fixed,
                                         force_sequence=args.force_sequence,
                                         force_sequence_text=args.force_sequence_text,
                                         dance_style=args.dance_style,
                                         tempo=args.tempo,
                                         reference=args.reference)
        except ValueError as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        if args.format == "json":
            obj = build_cinematic_json(args.idea, genre=args.genre,
                                       duration=args.duration, aspect=args.aspect,
                                       camera=args.camera, character=args.character,
                                       shot=args.shot, variant=args.variant,
                                       dialogue=args.dialogue,
                                       prop=args.prop,
                                       prop_fixed=args.prop_fixed,
                                       force_sequence=args.force_sequence,
                                       force_sequence_text=args.force_sequence_text,
                                       dance_style=args.dance_style,
                                       tempo=args.tempo,
                                       reference=args.reference)
            if args.self_check:
                obj["lint"] = lint_prompt(out)
            print(json.dumps(obj, ensure_ascii=False, indent=2))
        else:
            print(out)
            if args.self_check:
                r = lint_prompt(out)
                print(f"\n[self-check] {r['score']}/{r['max']} passed; missing: {r['missing'] or 'none'}")
        if args.model_target != "none":
            from .dialects import format_warnings, validate_prompt_text

            for w in format_warnings(validate_prompt_text(
                    out, args.model_target, duration=args.duration, aspect=args.aspect)):
                print(f"promptforge: {w}", file=sys.stderr)
        return 0
    if args.cmd == "shotcard":
        from .shotcard import (build_shot_card, defect_quickref,
                               shot_card_to_json, shot_card_to_text)

        if args.quickref:
            rows = defect_quickref()
            if args.format == "json":
                print(json.dumps(rows, ensure_ascii=False, indent=2))
            else:
                for row in rows:
                    print(f"{row['effect']}: place {row['place_light']} -> write \"{row['write']}\"")
            return 0
        if not args.idea:
            p.error("shotcard needs an idea (or --quickref)")
        character = args.character
        if args.character_json:
            try:
                character = json.loads(Path(args.character_json).read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                print(f"promptforge: cannot load character sheet from {args.character_json}: {exc}", file=sys.stderr)
                return 2
        lights: dict = {}
        if args.setting:
            lights["setting"] = args.setting
        if args.key_light:
            lights["key"] = args.key_light
        if args.point:
            lights["points"] = args.point
        defects = [d.strip() for d in args.defects.split(",") if d.strip()] if args.defects else None
        try:
            card = build_shot_card(args.idea, genre=args.genre, character=character,
                                   lights=lights or None, defects=defects,
                                   action=args.action, dialogue=args.dialogue,
                                   aspect=args.aspect,
                                   reference=args.reference,
                                   move=args.move, emotion=args.emotion,
                                   composition=args.composition,
                                   lighting_setup=args.lighting_setup)
        except ValueError as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        print(shot_card_to_json(card) if args.format == "json" else shot_card_to_text(card))
        return 0
    if args.cmd == "compare":
        from .compare import compare_idea, format_compare

        try:
            result = compare_idea(args.idea, seconds=args.seconds, shots=args.shots,
                                  platform=args.platform, genre=args.genre,
                                  duration=args.duration, aspect=args.aspect,
                                  camera=args.camera)
        except ValueError as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        print(format_compare(result))
        if args.full:
            print("\n--- storyboard ---\n")
            print(result["storyboard"])
            print("\n--- cinematic ---\n")
            print(result["cinematic"])
        return 0
    if args.cmd == "lint-prompt":
        from .cinematic import lint_prompt
        try:
            text = Path(args.path).read_text(encoding="utf-8")
        except OSError as exc:
            print(f"promptforge: cannot read {args.path}: {exc}",
                  file=sys.stderr)
            return 2
        r = lint_prompt(text,
                        dialect=args.dialect, genre=args.genre,
                        seconds=args.seconds, has_refs=args.has_refs)
        print(f"score: {r['score']}/{r['max']}")
        for name in r["passed"]:
            print(f"  [x] {name}")
        for name in r["missing"]:
            print(f"  [ ] {name}")
        for w in r.get("warnings", []):
            print(f"  [!] {w['rule']}: {w['message']}")
            print(f"      span: {w['span']!r} in: {w['context']}")
            print(f"      fix: {w['fix']}")
        return 0 if r["score"] >= 13 else 1
    if args.cmd == "realism":
        from .realism import (REALISM_THRESHOLD, physics_spec,
                              process_chain, realism_block,
                              realism_repairs, realism_score)
        chain = process_chain(args.idea)
        print(f"process pack: {chain['pack']}")
        print()
        physics = None
        if args.gravity is not None:
            try:
                gravity = float(args.gravity)
            except ValueError:
                gravity = args.gravity
            try:
                physics = physics_spec(gravity, args.restitution,
                                       args.friction, args.damping)
            except ValueError as exc:
                print(f"promptforge: {exc}", file=sys.stderr)
                return 2
        print(realism_block(args.idea, args.style,
                            compact=args.compact, physics=physics))
        if args.prompt:
            try:
                text = Path(args.prompt).read_text(encoding="utf-8")
            except OSError as exc:
                print(f"promptforge: cannot read {args.prompt}: {exc}",
                      file=sys.stderr)
                return 2
            r = realism_score(text, args.idea)
            print()
            print(f"realism score: {r['score']}/{r['max']} "
                  f"(base {r['base_score']}, penalty {r['penalty']})")
            for name in r["hits"]:
                print(f"  [x] {name}")
            for name in r["misses"]:
                print(f"  [ ] {name}")
            for name in r["inapplicable"]:
                print(f"  [-] {name} (not applicable)")
            fixes = realism_repairs(r["misses"])
            if fixes:
                print("repairs:")
                for sentence in fixes:
                    print(f"  + {sentence}")
            return 0 if r["score"] >= REALISM_THRESHOLD else 1
        return 0
    if args.cmd == "shotspec":
        from .shotspec import (format_shot_spec, shot_spec,
                               validate_shot_spec)
        elements = ([e.strip() for e in args.elements.split(",")
                     if e.strip()] if args.elements else None)
        try:
            spec = shot_spec(args.idea, args.seconds,
                             camera_path=args.trajectory,
                             bpm=args.bpm, elements=elements)
        except ValueError as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        findings = validate_shot_spec(spec)
        errors = [f for f in findings if f["level"] == "error"]
        if args.format == "json":
            print(json.dumps(spec, ensure_ascii=False, indent=2))
        else:
            print(format_shot_spec(spec))
        for f in findings:
            print(f"  [{f['level']}] {f['rule']}: {f['message']}",
                  file=sys.stderr)
        return 1 if errors else 0
    if args.cmd == "route":
        from .schools import route_genre, route_to_markdown
        result = route_genre(args.goal, monetization=args.monetization)
        if args.format == "json":
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(route_to_markdown(result))
        return 0 if result.get("ok") else 1
    if args.cmd == "verify-specs":
        from .specs import format_verify_report, verify_specs
        report = verify_specs(args.path, args.claimed)
        if args.format == "json":
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(format_verify_report(report))
        return 0 if report.get("ok") else 1
    if args.cmd == "acts":
        from .core import split_board_into_acts, validate_act_consistency
        from .preview import load_board_json
        board = load_board_json(args.from_json)
        acts = split_board_into_acts(board,
                                     max_act_seconds=args.max_seconds)
        problems = validate_act_consistency(
            acts, max_act_seconds=args.max_seconds)
        if args.format == "json":
            print(json.dumps({"acts": acts, "problems": problems},
                             ensure_ascii=False, indent=2, default=str))
        else:
            for act in acts:
                print(f"act {act['act']}: {act['seconds']}s, "
                      f"{len(act['shots'])} shots, "
                      f"symbol: {act['visual_symbol'] or '-'}")
                print(f"  subject: {act['subject_paragraph']}")
                print(f"  chain: {act['chain']}")
            for problem in problems:
                print(f"  [!] {problem}")
            if not problems:
                print("act contract: OK")
        return 0 if not problems else 1
    if args.cmd == "moves":
        from .cameramoves import list_moves, moves_report, seam_warnings
        if args.moves_cmd == "list":
            if args.format == "json":
                print(json.dumps(list_moves(args.category, args.genre),
                                 ensure_ascii=False, indent=2))
            else:
                print(moves_report(args.category, args.genre))
            return 0
        # seam
        src = args.source
        if src.endswith(".json") or Path(src).exists():
            from .preview import load_board_json
            board = load_board_json(src)
            warnings = seam_warnings(board)
        else:
            names = [n.strip() for n in src.split(",") if n.strip()]
            try:
                warnings = seam_warnings(names)
            except ValueError as exc:
                print(f"promptforge: {exc}", file=sys.stderr)
                return 2
        if args.format == "json":
            print(json.dumps(warnings, ensure_ascii=False, indent=2))
        elif warnings:
            for w in warnings:
                print(f"seam {w['seam']}: {w['from_move']} -> {w['to_move']} "
                      f"({w['delta_deg']}deg, {w['severity']}) — {w['advice']}")
        else:
            print("motion continuity: OK (all seams within 30 degrees "
                  "or reset by a transition/stopped frame)")
        return 1 if warnings else 0
    if args.cmd == "camera":
        from .cameramoves import (build_camera_spec, camera_spec_text,
                                  camera_table_text, lint_camera)
        if args.camera_cmd == "table":
            print(camera_table_text())
            return 0
        if args.camera_cmd == "spec":
            def _pair(raw, label):
                if raw is None:
                    return None
                parts = [p.strip() for p in raw.split(",")]
                if len(parts) != 2:
                    raise ValueError(f"--{label} needs FROM,TO")
                return float(parts[0]), float(parts[1])
            try:
                dolly_pair = _pair(args.dolly, "dolly")
                zoom_pair = _pair(args.zoom, "zoom")
                spec = build_camera_spec(
                    focal_mm=args.focal, orbit_deg=args.orbit,
                    tilt_deg=args.tilt,
                    dolly=({"from_m": dolly_pair[0], "to_m": dolly_pair[1]}
                           if dolly_pair else None),
                    zoom=({"from_x": zoom_pair[0], "to_x": zoom_pair[1]}
                          if zoom_pair else None),
                    pan=args.pan, damping=args.damping)
            except ValueError as exc:
                print(f"promptforge: {exc}", file=sys.stderr)
                return 2
            print(json.dumps(spec, ensure_ascii=False, indent=2))
            print(camera_spec_text(spec))
            findings = lint_camera(spec)
            for f in findings:
                print(f"[{f['level']}] {f['rule']}: {f['message']}")
            return 1 if findings else 0
        # lint
        try:
            spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"promptforge: cannot read spec: {exc}", file=sys.stderr)
            return 2
        findings = lint_camera(spec)
        if args.format == "json":
            print(json.dumps(findings, ensure_ascii=False, indent=2))
        elif findings:
            for f in findings:
                print(f"[{f['level']}] {f['rule']}: {f['message']} "
                      f"(fix: {f['fix']})")
        else:
            print("camera spec: OK")
        return 1 if findings else 0
    if args.cmd == "lottie":
        from .lottie import build_lottie, demo_lottie, validate_lottie
        if args.check:
            try:
                doc = json.loads(Path(args.check).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                print(f"promptforge: cannot read lottie: {exc}",
                      file=sys.stderr)
                return 2
            findings = validate_lottie(doc)
            errors = [f for f in findings if f["level"] == "error"]
            for f in findings:
                print(f"[{f['level']}] {f['rule']}: {f['message']}")
            print("lottie: OK" if not errors else "lottie: INVALID")
            return 1 if errors else 0
        try:
            if args.spec:
                spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
                doc = build_lottie(spec)
            else:
                doc = demo_lottie(args.personality)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        text = json.dumps(doc, ensure_ascii=False, indent=2)
        if args.out:
            Path(args.out).write_text(text + "\n", encoding="utf-8")
            print(f"lottie written: {args.out} "
                  f"({len(doc['layers'])} layers, {doc['op']} frames "
                  f"at {doc['fr']:g}fps)")
        else:
            print(text)
        return 0
    if args.cmd == "fix-prompt":
        from .fixprompt import fix_prompt, format_fix_report

        text = Path(args.file).read_text(encoding="utf-8") if args.file else args.prompt
        if not text:
            p.error("fix-prompt needs a prompt text or --file")
        result = fix_prompt(text, genre=args.genre, duration=args.duration,
                            aspect=args.aspect, camera=args.camera)
        print(format_fix_report(result))
        return 0
    if args.cmd == "preview":
        from .preview import board_to_html, load_board_json

        if args.from_json:
            board = load_board_json(args.from_json)
        elif args.idea:
            if args.provider != "local":
                from .providers import make_storyboard_with_provider

                board, notices = make_storyboard_with_provider(
                    args.idea, args.seconds, args.shots, args.platform,
                    provider=args.provider, model=args.model,
                )
                for notice in notices:
                    print(f"promptforge: {notice}", file=sys.stderr)
            else:
                board = make_storyboard(args.idea, args.seconds, args.shots, args.platform)
        else:
            p.error("preview needs an idea or --from-json")
        if args.share_card and args.grid:
            p.error("preview: --share-card and --grid are alternatives; pick one")
        if args.grid:
            from .preview import board_to_grid_html

            review = None
            if args.review:
                try:
                    review = json.loads(Path(args.review).read_text(encoding="utf-8"))
                except (OSError, ValueError) as exc:
                    print(f"promptforge: cannot load review JSON from {args.review}: {exc}", file=sys.stderr)
                    return 2
            page = board_to_grid_html(board, grid=args.grid, review=review)
        elif args.share_card:
            from .sharecard import share_card_html

            page = share_card_html(board)
        else:
            page = board_to_html(board)
        if args.output:
            Path(args.output).write_text(page, encoding="utf-8")
            print(f"promptforge: wrote {args.output} ({len(page.encode('utf-8'))} bytes)", file=sys.stderr)
        else:
            print(page, end="")
        return 0
    if args.cmd == "storyboard":
        board_assets = None
        if args.assets:
            try:
                raw_assets = json.loads(Path(args.assets).read_text(encoding="utf-8"))
                board_assets = raw_assets.get("assets") if isinstance(raw_assets, dict) else raw_assets
                if not isinstance(board_assets, list):
                    raise ValueError("assets file must hold a list of entries or {\"assets\": [...]}")
            except (OSError, ValueError) as exc:
                print(f"promptforge: cannot load assets from {args.assets}: {exc}", file=sys.stderr)
                return 2
        try:
            if args.provider != "local":
                from .providers import make_storyboard_with_provider

                board, notices = make_storyboard_with_provider(
                    args.idea, args.seconds, args.shots, args.platform,
                    provider=args.provider, model=args.model,
                    assets=board_assets, reference=args.reference,
                )
                for notice in notices:  # stderr, so md/json/srt/csv on stdout stays clean
                    print(f"promptforge: {notice}", file=sys.stderr)
            else:
                board = make_storyboard(args.idea, args.seconds, args.shots, args.platform,
                                            narrative_segment=args.segment,
                                            assets=board_assets,
                                            reference=args.reference)
        except ValueError as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        if args.model_target != "none":
            from .dialects import format_warnings, validate_board

            for w in format_warnings(validate_board(board, args.model_target)):
                print(f"promptforge: {w}", file=sys.stderr)
        if args.format == "json":
            print(json.dumps(board, ensure_ascii=False, indent=2))
        elif args.format == "srt":
            print(to_srt(board))
        elif args.format == "csv":
            print(to_csv(board), end="")
        else:
            print(to_markdown(board))
        return 0
    if args.cmd == "character":
        if args.portrait_lock:
            from .character import (portrait_deslop_check, portrait_lock,
                                    portrait_lock_summary, portrait_lock_to_json)
            if args.spec:
                try:
                    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
                except (OSError, ValueError) as exc:
                    print(f"promptforge: cannot load portrait spec from {args.spec}: {exc}", file=sys.stderr)
                    return 2
            else:
                spec = {"name": args.name, "medium": args.medium,
                        "outfit": {"top": {"item": args.outfit}}}
            spec.setdefault("name", args.name)
            spec.setdefault("medium", args.medium)
            try:
                lock = portrait_lock(spec, version=args.version)
            except ValueError as exc:
                print(f"promptforge: {exc}", file=sys.stderr)
                return 2
            print(portrait_lock_to_json(lock))
            print(f"\n{portrait_lock_summary(lock)}", file=sys.stderr)
            check = portrait_deslop_check(lock)
            if not check["ok"]:
                for issue in check["issues"]:
                    print(f"  deslop: {issue['field']}: {issue['problem']} -> {issue['fix']}", file=sys.stderr)
            return 0 if check["ok"] else 1
        overrides: dict = {}
        if args.dominant_side == "left":
            overrides["dominant_side"] = "left side leads; right side checks and balances"
        elif args.dominant_side == "right":
            overrides["dominant_side"] = "right side leads; left side checks and balances"
        if args.tempo:
            overrides["speed_curve"] = args.tempo
        sheet = make_character_sheet(args.name, args.appearance, args.outfit, args.palette,
                                     args.personality,
                                     action_signature=overrides or None,
                                     force_sequence=args.force_sequence,
                                     force_sequence_text=args.force_sequence_text)
        print(json.dumps(sheet, ensure_ascii=False, indent=2) if args.format == "json" else character_to_markdown(sheet))
        return 0
    if args.cmd == "check-skill":
        if args.full:
            from .skillcheck import full_report

            report = full_report(args.path)
            if args.format == "sarif":
                print(to_sarif(report["check"], args.path))
            elif args.format == "text":
                print(f"Score: {report['score']}/100 (grade {report['grade']}) — {'OK' if report['ok'] else 'ISSUES FOUND'}")
                print("\nIssues:")
                for i in report["issues"]:
                    print(f"[{i['level']}] {i['msg']}")
                if not report["issues"]:
                    print("  (none)")
                print("\nFixes:")
                for n, f in enumerate(report["fixes"], 1):
                    print(f"  {n}. {f['issue']} -> {f['fix']}")
                if not report["fixes"]:
                    print("  (nothing to fix)")
            else:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report["ok"] else 1
        report = check_skill(args.path)
        if args.format == "sarif":
            print(to_sarif(report, args.path))
        elif args.format == "text":
            print(f"Score: {report['score']}/100 (grade {report['grade']}) — {'OK' if report['ok'] else 'ISSUES FOUND'}")
            for i in report["issues"]:
                print(f"[{i['level']}] {i['msg']}")
        else:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1
    if args.cmd == "batch":
        from .batch import BatchError, format_batch_report, load_project, run_batch

        try:
            project = load_project(args.file)
        except BatchError as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        summary = run_batch(project, args.out, cinematic=args.cinematic,
                            provider=args.provider, model=args.model,
                            model_target=args.model_target)
        for notice in summary["notices"]:
            print(f"promptforge: {notice}", file=sys.stderr)
        for entry in summary["items"]:
            for w in entry.get("model_target_warnings", []):
                print(f"promptforge: {entry['slug']}: model-target warning: {w}",
                      file=sys.stderr)
        print(format_batch_report(summary, args.out))
        return 0 if summary["failed"] == 0 else 1
    if args.cmd == "eval":
        from .evals import format_report, load_cases, resolve_cases_path, run_suite

        cases_path = resolve_cases_path(args.file)
        try:
            cases = load_cases(cases_path)
        except (OSError, ValueError, KeyError) as exc:
            print(f"promptforge: cannot load eval cases from {cases_path}: {exc}", file=sys.stderr)
            return 2
        summary = run_suite(cases)
        if args.format == "json":
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(format_report(summary))
        return 0 if summary["failed"] == 0 else 1
    if args.cmd == "qc":
        from .preview import load_board_json
        from .qc import build_qc_checklist, case_card, evaluate_qc, format_qc

        try:
            board = load_board_json(args.board)
            if args.observations:
                observations = json.loads(Path(args.observations).read_text(encoding="utf-8"))
                report = evaluate_qc(board, observations)
            else:
                report = build_qc_checklist(board)
            if args.case_card:
                from datetime import date

                Path(args.case_card).write_text(
                    case_card(board, report, date.today().isoformat()),
                    encoding="utf-8")
        except (OSError, ValueError, KeyError) as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        if args.format == "json":
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(format_qc(report), end="")
        summary = report.get("summary")
        if summary:
            # ready and post_fix (fixable without regenerating) exit 0.
            return 0 if summary["verdict"] in ("ready", "post_fix") else 1
        return 1 if report["structural_problems"] else 0
    if args.cmd == "narrative-check":
        from .narrative import format_narrative_report, narrative_check
        from .preview import load_board_json

        target = Path(args.path)
        if target.is_dir():
            target = target / "storyboard.json"
        try:
            board = load_board_json(str(target))
        except (OSError, ValueError, KeyError) as exc:
            print(f"promptforge: cannot load storyboard from {target}: {exc}",
                  file=sys.stderr)
            return 2
        report = narrative_check(board)
        if args.format == "json":
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(format_narrative_report(report), end="")
        return 1 if report["verdict"] in ("blocked", "no_narrative") else 0
    if args.cmd == "subtitles":
        from .transcript import (cues_to_dict, cues_to_srt, parse_transcript_json,
                                 regroup_cues)

        try:
            transcript = parse_transcript_json(Path(args.input).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        cues = regroup_cues(transcript.words, max_chars=args.max_chars,
                            max_seconds=args.max_seconds, min_seconds=args.min_seconds,
                            gap=args.gap, max_cps=args.max_cps)
        if args.format == "json":
            out = json.dumps(cues_to_dict(cues, transcript), ensure_ascii=False, indent=2) + "\n"
        else:
            out = cues_to_srt(cues, speaker_labels=args.speaker_labels)
        if args.output:
            Path(args.output).write_text(out, encoding="utf-8")
            print(f"promptforge: wrote {args.output} ({len(cues)} cues from "
                  f"{len(transcript.words)} words, source: {transcript.source})",
                  file=sys.stderr)
        else:
            print(out, end="")
        return 0
    if args.cmd == "backends":
        from .backends import backend_to_dict, backends_report, list_backends

        if args.format == "json":
            print(json.dumps([backend_to_dict(b) for b in list_backends(args.kind)],
                             ensure_ascii=False, indent=2))
        else:
            print(backends_report(args.kind))
        return 0
    if args.cmd == "budget":
        from .budget import (ApprovalRequiredError, BudgetExceededError,
                             BudgetGuard, format_plan)
        from .preview import load_board_json

        def _guard(with_ledger=True):
            return BudgetGuard(
                total_usd=args.total,
                single_action_approval_usd=args.threshold,
                mode=args.mode,
                ledger_path=args.ledger if with_ledger else None)

        try:
            if args.budget_cmd == "estimate":
                board = load_board_json(args.board)
                guard = _guard(with_ledger=False)
                plan = guard.estimate_from_board(
                    board, backend=args.backend, attempts=args.attempts,
                    images_per_shot=args.images_per_shot)
                if args.format == "json":
                    print(json.dumps(plan, ensure_ascii=False, indent=2))
                else:
                    print(format_plan(plan))
                return 0 if plan["verdict"]["ok"] else 1
            if args.budget_cmd == "check":
                guard = _guard()
                entry_id = guard.estimate(args.backend, args.operation,
                                          seconds=args.seconds,
                                          count=args.count)
                verdict = guard.check(entry_id)
                guard.discard(entry_id)
                print(json.dumps(verdict, ensure_ascii=False, indent=2))
                return 0 if verdict["ok"] else 1
            if args.budget_cmd == "reserve":
                guard = _guard()
                entry_id = guard.estimate(args.backend, args.operation,
                                          seconds=args.seconds,
                                          count=args.count)
                entry = guard.reserve(entry_id, approved=args.approved)
                print(json.dumps(entry, ensure_ascii=False, indent=2))
                return 0
            if args.budget_cmd == "reconcile":
                guard = BudgetGuard(ledger_path=args.ledger)
                entry = guard.reconcile(args.entry, args.actual,
                                        success=not args.failed)
                print(json.dumps(entry, ensure_ascii=False, indent=2))
                return 0
            if args.budget_cmd == "refund":
                guard = BudgetGuard(ledger_path=args.ledger)
                entry = guard.refund(args.entry)
                print(json.dumps(entry, ensure_ascii=False, indent=2))
                return 0
            if args.budget_cmd == "summary":
                guard = BudgetGuard(ledger_path=args.ledger)
                if args.format == "json":
                    print(json.dumps(guard.summary(), ensure_ascii=False, indent=2))
                else:
                    print(guard.format_summary())
                return 0
        except (ApprovalRequiredError, BudgetExceededError) as exc:
            print(f"promptforge: budget guard: {exc}", file=sys.stderr)
            return 1
        except (OSError, ValueError, KeyError) as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
    if args.cmd == "pipeline":
        from .pipelines import (format_pipeline, format_validation,
                                list_pipelines, load_pipeline,
                                validate_pipeline)

        try:
            if args.pipeline_cmd == "list":
                for name in list_pipelines():
                    print(name)
                return 0
            if args.pipeline_cmd == "ugc":
                from .pipelines import build_ugc_matrix, ugc_matrix_to_markdown
                demo = json.loads(Path(args.demo).read_text(encoding="utf-8"))
                hooks = json.loads(Path(args.hooks).read_text(encoding="utf-8"))
                faces = json.loads(Path(args.faces).read_text(encoding="utf-8"))
                matrix = build_ugc_matrix(demo, hooks, faces,
                                          budget_total_usd=args.budget)
                if args.format == "json":
                    print(json.dumps(matrix, ensure_ascii=False, indent=2))
                else:
                    print(ugc_matrix_to_markdown(matrix))
                return 0
            pipeline = load_pipeline(args.name)
            if args.pipeline_cmd == "show":
                if args.format == "json":
                    print(json.dumps(pipeline, ensure_ascii=False, indent=2))
                else:
                    print(format_pipeline(pipeline))
                return 0
            report = validate_pipeline(pipeline)
            if args.format == "json":
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                print(format_validation(report))
            return 0 if report["ok"] else 1
        except (OSError, ValueError, KeyError) as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
    if args.cmd == "assets":
        from .assets import (format_summary, format_validation, load_ledger,
                             register_asset, scaffold_from_board,
                             summarize_assets, validate_assets, validate_refs)
        from .preview import load_board_json

        def _load_registry(path):
            """Registry JSON -> (entries list, wrapper dict or None)."""
            pth = Path(path)
            if not pth.is_file():
                return [], None
            raw = json.loads(pth.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                entries = raw.get("assets")
                if not isinstance(entries, list):
                    raise ValueError(f"{path}: registry object needs an 'assets' list")
                return entries, raw
            if not isinstance(raw, list):
                raise ValueError(f"{path}: registry must be a list or an object with 'assets'")
            return raw, None

        try:
            if args.assets_cmd == "register":
                registry, wrapper = _load_registry(args.registry)
                kw: dict = {
                    "reference": {"path": args.reference_path,
                                  "scope": args.reference_scope},
                    "lock_text": args.lock_text,
                    "first_shot": args.first_shot,
                    "shots": ([int(x) for x in args.shots.split(",") if x.strip()]
                              if args.shots else []),
                }
                if args.id:
                    kw["id"] = args.id
                if args.canonical is not None:
                    kw["canonical"] = args.canonical
                if args.snapshot_id:
                    kw["snapshot_id"] = args.snapshot_id
                entry = register_asset(registry, args.type, args.label, **kw)
                if wrapper is not None:
                    wrapper["assets"] = registry
                    out_obj = wrapper
                else:
                    out_obj = registry
                Path(args.registry).write_text(
                    json.dumps(out_obj, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
                print(json.dumps(entry, ensure_ascii=False, indent=2))
                print(f"promptforge: registered {entry['id']} in {args.registry} "
                      f"({len(registry)} assets)", file=sys.stderr)
                return 0
            if args.assets_cmd == "check-refs":
                board = load_board_json(args.board)
                registry = None
                if args.registry:
                    registry, _wrapper = _load_registry(args.registry)
                elif args.ledger:
                    ledger_obj = load_ledger(args.ledger)
                    registry = [
                        {"id": e["registry_id"], "type": e.get("type", "")}
                        for e in ledger_obj.get("assets", [])
                        if isinstance(e, dict) and isinstance(e.get("registry_id"), str)
                    ]
                report = validate_refs(board, registry)
                if args.format == "json":
                    print(json.dumps(report, ensure_ascii=False, indent=2))
                else:
                    verdict = "OK" if report["ok"] else "BROKEN REFERENCES"
                    print(f"asset refs: {verdict} — {report['errors']} error(s), "
                          f"{report['warnings']} warning(s) "
                          f"({report['assets']} registered, "
                          f"referenced: {', '.join(report['referenced']) or 'none'})")
                    for issue in report["issues"]:
                        where = f"{issue['asset']}: " if issue.get("asset") else ""
                        print(f"  [{issue['level']}] {where}{issue['msg']}")
                    if not report["issues"]:
                        print("  (no issues)")
                return 0 if report["ok"] else 1
            if args.assets_cmd == "scaffold":
                board = load_board_json(args.board)
                ledger = scaffold_from_board(board, provider=args.provider,
                                             model=args.model)
                text = json.dumps(ledger, ensure_ascii=False, indent=2) + "\n"
                if args.output:
                    Path(args.output).write_text(text, encoding="utf-8")
                    print(f"promptforge: wrote {args.output} "
                          f"({len(ledger['assets'])} assets)", file=sys.stderr)
                else:
                    print(text, end="")
                return 0
            ledger = load_ledger(args.ledger)
            if args.assets_cmd == "validate":
                report = validate_assets(ledger)
                if args.format == "json":
                    print(json.dumps(report, ensure_ascii=False, indent=2))
                else:
                    print(format_validation(report))
                return 0 if report["ok"] else 1
            summary = summarize_assets(ledger)
            if args.format == "json":
                print(json.dumps(summary, ensure_ascii=False, indent=2))
            else:
                print(format_summary(summary))
            return 0 if summary["publishable"] else 1
        except (OSError, ValueError, KeyError) as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
    if args.cmd == "checkpoint":
        from .checkpoint import CheckpointState, segments_from_board
        from .preview import load_board_json

        try:
            state = CheckpointState(path=args.state)
            if args.checkpoint_cmd == "init":
                state.project = args.project or state.project
                state.max_attempts = args.max_attempts
                if args.board:
                    ids = segments_from_board(load_board_json(args.board))
                elif args.segments:
                    ids = [s.strip() for s in args.segments.split(",") if s.strip()]
                else:
                    p.error("checkpoint init needs --board or --segments")
                state.init_segments(ids)
                print(state.format_status())
                return 0
            if args.checkpoint_cmd == "status":
                if args.format == "json":
                    print(json.dumps(state.status(), ensure_ascii=False, indent=2))
                else:
                    print(state.format_status())
                return 0
            if args.checkpoint_cmd == "resume":
                plan = state.resume_plan()
                if args.format == "json":
                    print(json.dumps(plan, ensure_ascii=False, indent=2))
                else:
                    print(state.format_status())
                return 1 if plan["blocked"] else 0
            if args.checkpoint_cmd == "start":
                print(json.dumps(state.start(args.segment),
                                 ensure_ascii=False, indent=2))
                return 0
            if args.checkpoint_cmd == "done":
                print(json.dumps(state.mark_done(args.segment, args.artifact),
                                 ensure_ascii=False, indent=2))
                return 0
            if args.checkpoint_cmd == "fail":
                print(json.dumps(state.mark_failed(args.segment, args.error),
                                 ensure_ascii=False, indent=2))
                return 0
            if args.checkpoint_cmd == "reset":
                print(json.dumps(state.reset(args.segment),
                                 ensure_ascii=False, indent=2))
                return 0
        except (OSError, ValueError, KeyError) as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
    if args.cmd == "cases":
        from .casebook import list_cases, load_case

        if args.cases_cmd == "list":
            cases = list_cases(genre=args.genre)
            if args.format == "json":
                print(json.dumps(cases, ensure_ascii=False, indent=2))
            else:
                for c in cases:
                    print(f"{c['id']}  {c['title']}  "
                          f"[{', '.join(c['genres'])}]  "
                          f"tags: {', '.join(c['tags'])}")
                print(f"{len(cases)} case(s) — inject one with --reference <id>")
            return 0
        try:
            case = load_case(args.case_id)
        except KeyError as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        if args.format == "json":
            print(json.dumps(case, ensure_ascii=False, indent=2))
        else:
            tech = case["technique"]
            print(f"{case['id']} — {case['title']}")
            print(f"source: {case['source']}  license: {case['license']}")
            print(f"genres: {', '.join(case['genres'])}  tags: {', '.join(case['tags'])}")
            for field in ("camera", "lighting", "composition", "motion"):
                print(f"\n{field}: {tech[field]}")
            for field in ("guardrails", "negative", "post"):
                print(f"\n{field}:")
                for item in tech[field]:
                    print(f"  - {item}")
            print(f"\nevidence: {case['evidence']['verdict']}")
            print(f"metrics: {json.dumps(case['evidence']['metrics'], ensure_ascii=False)}")
            print(f"applies_when: {case['applies_when']}")
            print(f"avoid_when: {case['avoid_when']}")
        return 0
    if args.cmd == "motion":
        from .motion import (format_match_table, list_looks,
                             list_templates, match_motion,
                             validate_motion_match)
        from .preview import load_board_json

        if args.motion_cmd == "list":
            templates = list_templates(category=args.category)
            if args.format == "json":
                print(json.dumps(templates, ensure_ascii=False, indent=2))
            else:
                for t in templates:
                    low, high = t["duration_range"]
                    flag = " [fallback]" if t["fallback"] else ""
                    print(f"{t['id']}  ({t['category']}){flag}  "
                          f"beats: {', '.join(t['beats'])}  "
                          f"{low}-{high}s  fill: "
                          f"{', '.join(t['required_fields'])}")
                print(f"{len(templates)} template(s) — match a board "
                      f"with: promptforge motion match board.json")
            return 0
        if args.motion_cmd == "looks":
            looks = list_looks()
            if args.format == "json":
                print(json.dumps(looks, ensure_ascii=False, indent=2))
            else:
                for lk in looks:
                    print(f"{lk['id']}  {lk['name']}  "
                          f"bg {lk['palette']['bg']} / accent "
                          f"{lk['palette']['accent']}  genres: "
                          f"{', '.join(lk['genres'])}")
                print(f"{len(looks)} look(s) — pin one with "
                      f"motion match --look <id>")
            return 0
        if args.motion_cmd in ("design", "apply", "lint"):
            from .motion import (apply_personality, easing,
                                 emotion_motion, format_design_tables,
                                 lint_motion, personality)

            try:
                if args.motion_cmd == "design":
                    if args.personality:
                        entry = personality(args.personality)
                    elif args.easing:
                        entry = easing(args.easing)
                    elif args.emotion:
                        entry = emotion_motion(args.emotion)
                    else:
                        entry = None
                    if entry is None:
                        print(format_design_tables())
                    elif args.format == "json":
                        print(json.dumps(entry, ensure_ascii=False,
                                         indent=2, default=list))
                    else:
                        for key, value in entry.items():
                            print(f"{key}: {value}")
                    return 0
                if args.motion_cmd == "apply":
                    board = load_board_json(args.board)
                    updated = apply_personality(board, args.personality)
                    payload = json.dumps(updated, ensure_ascii=False,
                                         indent=2)
                    if args.out:
                        Path(args.out).write_text(payload + "\n",
                                                  encoding="utf-8")
                        print(f"wrote {args.out} "
                              f"(personality: "
                              f"{updated['motion_personality']['name']})")
                    elif args.format == "json":
                        print(payload)
                    else:
                        mp = updated["motion_personality"]
                        print(f"personality: {mp['name']} "
                              f"({mp['easing']}, "
                              f"{mp['duration_ms'][0]}–"
                              f"{mp['duration_ms'][1]} ms, overshoot "
                              f"{mp['overshoot_pct'][0]}–"
                              f"{mp['overshoot_pct'][1]}%)")
                        for shot in updated.get("shots") or []:
                            spec = shot.get("motion_design") or {}
                            print(f"  shot {shot.get('index')} "
                                  f"[{shot.get('beat', '')}] "
                                  f"{spec.get('easing')} "
                                  f"{spec.get('duration_ms')} ms "
                                  f"({spec.get('duration_band')})")
                    return 0
                raw = json.loads(Path(args.spec).read_text(
                    encoding="utf-8"))
                specs = []
                if isinstance(raw, dict) and isinstance(
                        raw.get("shots"), list):
                    for shot in raw["shots"]:
                        if isinstance(shot, dict) and isinstance(
                                shot.get("motion_design"), dict):
                            specs.append((f"shot {shot.get('index')}",
                                          shot["motion_design"]))
                    if not specs:
                        print("promptforge: board carries no "
                              "motion_design specs — run "
                              "motion apply first", file=sys.stderr)
                        return 2
                elif isinstance(raw, dict):
                    specs = [("spec", raw)]
                else:
                    print("promptforge: spec JSON must be an object",
                          file=sys.stderr)
                    return 2
                all_findings = []
                for label, spec in specs:
                    for finding in lint_motion(spec):
                        all_findings.append({"where": label, **finding})
                if args.format == "json":
                    print(json.dumps(all_findings, ensure_ascii=False,
                                     indent=2))
                elif all_findings:
                    for f in all_findings:
                        print(f"  ⚠ [{f['rule']}] {f['where']}: "
                              f"{f['message']}")
                        print(f"      fix: {f['fix']}")
                else:
                    print("motion lint: clean — every spec inside "
                          "the quantified budgets")
                return 1 if all_findings else 0
            except (OSError, ValueError, KeyError) as exc:
                print(f"promptforge: {exc}", file=sys.stderr)
                return 2
        try:
            board = load_board_json(args.board)
            table = match_motion(board, look=args.look)
        except (OSError, ValueError, KeyError) as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        findings = validate_motion_match(table, board)
        errors = [f for f in findings if f["level"] == "error"]
        if args.out:
            Path(args.out).write_text(
                json.dumps(table, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8")
            print(f"wrote {args.out}")
        if args.format == "json":
            print(json.dumps(table, ensure_ascii=False, indent=2))
        else:
            print(format_match_table(table))
        if errors:
            for f in errors:
                where = f" shot {f['shot']}" if f.get("shot") else ""
                print(f"  ✗ [{f['rule']}]{where}: {f['msg']}",
                      file=sys.stderr)
            print("motion match: INVALID — fix the errors above",
                  file=sys.stderr)
            return 1
        return 0
    if args.cmd == "dry-run":
        from .dryrun import dry_run, format_dry_run
        from .preview import load_board_json

        try:
            if args.idea:
                board = make_storyboard(args.idea, args.seconds, args.shots,
                                        args.platform,
                                        reference=args.reference)
            elif args.board:
                board = load_board_json(args.board)
            else:
                p.error("dry-run needs a board.json path or --idea")
            prompts = None
            if args.prompts:
                pdir = Path(args.prompts)
                shots_dir = pdir / "shots"
                search_dir = shots_dir if shots_dir.is_dir() else pdir
                files = sorted(
                    f for f in search_dir.glob("*.txt")
                    if not f.name.endswith(".negative.txt"))
                if not files:
                    print(f"promptforge: no prompt .txt files under {args.prompts}",
                          file=sys.stderr)
                    return 2
                prompts = [f.read_text(encoding="utf-8") for f in files]
            ledger = None
            if args.ledger:
                ledger = json.loads(Path(args.ledger).read_text(encoding="utf-8"))
            motion_table = None
            if args.motion:
                motion_table = json.loads(Path(args.motion).read_text(encoding="utf-8"))
        except (OSError, ValueError, KeyError) as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        strict = args.strict if args.strict is not None else bool(prompts)
        report = dry_run(board, prompts=prompts, target=args.target,
                         strict_lint=strict, ledger=ledger,
                         motion=motion_table)
        if args.format == "json":
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            if not prompts and not strict:
                print("note: board-only dry run — lint is advisory "
                      "(strict_lint=False) because storyboard "
                      "visual_prompts are drafts; pass --prompts with "
                      "compiled prompts (or --strict) for the hard gate")
            print(format_dry_run(report))
        return 0 if report["ok"] else 1
    if args.cmd == "mcp":
        from .mcp_server import main as mcp_main

        mcp_main()
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
