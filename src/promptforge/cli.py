"""CLI: promptforge storyboard | character | check-skill | cinematic | lint-prompt | fix-prompt | preview | compare | batch | eval | mcp"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .character import character_to_markdown, make_character_sheet
from .core import PLATFORMS, make_storyboard, to_markdown
from .dialects import TARGETS as MODEL_TARGETS
from .exporters import to_csv, to_srt
from .skillcheck import check_skill, to_sarif


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="promptforge", description="PromptForge AI — local-first storyboard + character sheets + Agent Skill checker")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("storyboard", help="one-line idea -> storyboard")
    s.add_argument("idea")
    s.add_argument("--seconds", type=int, default=25)
    s.add_argument("--shots", type=int, default=5)
    s.add_argument("--platform", choices=sorted(PLATFORMS), default="short")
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
    ci.add_argument("--character", default=None, help="character description to lock across shots (rendered as the @C01 identity lock)")
    ci.add_argument("--format", choices=["text", "json"], default="text",
                    help="text (default): the five-stage prompt as prose; json: structured keys (shot/subject/scene/cinematography/audio/dialogue, subtitles as an explicit boolean) for Veo-style JSON workflows")
    ci.add_argument("--shot", type=int, default=None,
                    help="output only shot N (1-based) as a standalone single-shot prompt, with the full stage context")
    ci.add_argument("--self-check", action="store_true", help="append the 16-item lint score")
    ci.add_argument("--model-target", choices=MODEL_TARGETS, default="none",
                    help="validate the prompt against a video model's documented limits (dialect layer: seedance / kling / veo / sora); warnings go to stderr, the prompt is never silently rewritten")

    lp = sub.add_parser("lint-prompt", help="score any video prompt against the 16-item cinematic checklist (camera/lens/focal anchors, imperfections, beats, movement, quiet ending, audio rule, text guardrail, aspect — plus v1.1: named-element negatives, camera imperfections, style exclusions, explicit end state + chained start state, action cut points — plus v1.2: no empty aesthetic filler words). Accepts a JSON prompt file too.")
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

    ev = sub.add_parser("eval", help="run the declarative regression eval suite (evals/cases.json) and report the pass rate")
    ev.add_argument("--file", default="evals/cases.json", help="path to the eval cases JSON (default: evals/cases.json)")
    ev.add_argument("--format", choices=["text", "json"], default="text")

    sub.add_parser("mcp", help="run the MCP server on stdio")

    args = p.parse_args(argv)
    if args.cmd == "cinematic":
        from .cinematic import build_cinematic_json, build_cinematic_prompt, lint_prompt
        try:
            out = build_cinematic_prompt(args.idea, genre=args.genre,
                                         duration=args.duration, aspect=args.aspect,
                                         camera=args.camera, character=args.character,
                                         shot=args.shot)
        except ValueError as exc:
            print(f"promptforge: {exc}", file=sys.stderr)
            return 2
        if args.format == "json":
            obj = build_cinematic_json(args.idea, genre=args.genre,
                                       duration=args.duration, aspect=args.aspect,
                                       camera=args.camera, character=args.character,
                                       shot=args.shot)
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
            board = make_storyboard(args.idea, args.seconds, args.shots, args.platform)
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
                                     action_signature=overrides or None)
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
        from .evals import format_report, load_cases, run_suite

        try:
            cases = load_cases(args.file)
        except (OSError, ValueError, KeyError) as exc:
            print(f"promptforge: cannot load eval cases from {args.file}: {exc}", file=sys.stderr)
            return 2
        summary = run_suite(cases)
        if args.format == "json":
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(format_report(summary))
        return 0 if summary["failed"] == 0 else 1
    if args.cmd == "mcp":
        from .mcp_server import main as mcp_main

        mcp_main()
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
