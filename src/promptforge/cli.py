"""CLI: promptforge storyboard | character | check-skill | cinematic | shotcard | lint-prompt | fix-prompt | preview | compare | batch | eval | qc | subtitles | mcp"""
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

    lp = sub.add_parser("lint-prompt", help="score any video prompt against the 18-item cinematic checklist (camera/lens/focal anchors, imperfections, beats, movement, quiet ending, audio rule, text guardrail, aspect — plus v1.1: named-element negatives, camera imperfections, style exclusions, explicit end state + chained start state, action cut points — plus v1.2: no empty aesthetic filler words — plus v1.7: subject-native composition anchor, material-motion rule). Accepts a JSON prompt file too.")
    lp.add_argument("path", help="text file containing the prompt (plain text or JSON)")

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

    sub.add_parser("mcp", help="run the MCP server on stdio")

    args = p.parse_args(argv)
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
                print(json.dumps(score_takes(args.takes, args.line),
                                 ensure_ascii=False, indent=2))
            else:
                print(takes_report(args.takes, args.line))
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
                                        narrative_segment=args.segment)
        except ValueError as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        print(result["summary"])
        return 0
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
                                         tempo=args.tempo)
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
                                       tempo=args.tempo)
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
                                   aspect=args.aspect)
        except ValueError as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        print(shot_card_to_json(card) if args.format == "json" else shot_card_to_text(card))
        return 0
    if args.cmd == "compare":
        from .compare import compare_idea, format_compare

        result = compare_idea(args.idea, seconds=args.seconds, shots=args.shots,
                              platform=args.platform, genre=args.genre,
                              duration=args.duration, aspect=args.aspect,
                              camera=args.camera)
        print(format_compare(result))
        if args.full:
            print("\n--- storyboard ---\n")
            print(result["storyboard"])
            print("\n--- cinematic ---\n")
            print(result["cinematic"])
        return 0
    if args.cmd == "lint-prompt":
        from .cinematic import lint_prompt
        r = lint_prompt(Path(args.path).read_text(encoding="utf-8"))
        print(f"score: {r['score']}/{r['max']}")
        for name in r["passed"]:
            print(f"  [x] {name}")
        for name in r["missing"]:
            print(f"  [ ] {name}")
        return 0 if r["score"] >= 13 else 1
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
        if args.share_card:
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
        if args.provider != "local":
            from .providers import make_storyboard_with_provider

            board, notices = make_storyboard_with_provider(
                args.idea, args.seconds, args.shots, args.platform,
                provider=args.provider, model=args.model,
            )
            for notice in notices:  # stderr, so md/json/srt/csv on stdout stays clean
                print(f"promptforge: {notice}", file=sys.stderr)
        else:
            board = make_storyboard(args.idea, args.seconds, args.shots, args.platform,
                                        narrative_segment=args.segment)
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
    if args.cmd == "mcp":
        from .mcp_server import main as mcp_main

        mcp_main()
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
