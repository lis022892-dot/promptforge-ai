"""CLI: promptforge storyboard | character | check-skill | mcp"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .character import character_to_markdown, make_character_sheet
from .core import PLATFORMS, make_storyboard, to_markdown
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

    ch = sub.add_parser("character", help="build a character consistency sheet")
    ch.add_argument("name")
    ch.add_argument("appearance")
    ch.add_argument("outfit")
    ch.add_argument("--palette", default="warm pastel")
    ch.add_argument("--personality", default="gentle and curious")
    ch.add_argument("--format", choices=["md", "json"], default="md")

    c = sub.add_parser("check-skill", help="validate an Agent Skill folder (read-only)")
    c.add_argument("path")
    c.add_argument("--format", choices=["json", "text", "sarif"], default="json")

    ci = sub.add_parser("cinematic", help="build a cinematic 5-stage video prompt")
    ci.add_argument("idea")
    ci.add_argument("--genre", default="epic")
    ci.add_argument("--duration", type=int, default=10)
    ci.add_argument("--aspect", choices=["16:9", "9:16"], default="16:9")
    ci.add_argument("--camera", choices=["imax", "alexa", "anamorphic", "16mm"], default="imax")
    ci.add_argument("--character", default=None, help="character description to lock across shots")
    ci.add_argument("--self-check", action="store_true", help="append the 10-item lint score")

    lp = sub.add_parser("lint-prompt", help="score any video prompt against the 10-item cinematic checklist")
    lp.add_argument("path", help="text file containing the prompt")

    sub.add_parser("mcp", help="run the MCP server on stdio")

    args = p.parse_args(argv)
    if args.cmd == "cinematic":
        from .cinematic import build_cinematic_prompt, lint_prompt
        out = build_cinematic_prompt(args.idea, genre=args.genre,
                                     duration=args.duration, aspect=args.aspect,
                                     camera=args.camera, character=args.character)
        print(out)
        if args.self_check:
            r = lint_prompt(out)
            print(f"\n[self-check] {r['score']}/{r['max']} passed; missing: {r['missing'] or 'none'}")
        return 0
    if args.cmd == "lint-prompt":
        from .cinematic import lint_prompt
        r = lint_prompt(Path(args.path).read_text(encoding="utf-8"))
        print(f"score: {r['score']}/{r['max']}")
        for name in r["passed"]:
            print(f"  [x] {name}")
        for name in r["missing"]:
            print(f"  [ ] {name}")
        return 0 if r["score"] >= 8 else 1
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
        sheet = make_character_sheet(args.name, args.appearance, args.outfit, args.palette, args.personality)
        print(json.dumps(sheet, ensure_ascii=False, indent=2) if args.format == "json" else character_to_markdown(sheet))
        return 0
    if args.cmd == "check-skill":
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
    if args.cmd == "mcp":
        from .mcp_server import main as mcp_main

        mcp_main()
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
