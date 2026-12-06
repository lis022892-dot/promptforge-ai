"""Side-by-side comparison: local storyboard vs cinematic prompt.

One idea, two PromptForge artefacts, one table: what each output is,
how long it is, how it scores on the same 15-item cinematic lint, and
when to reach for which. Fully offline and deterministic.
"""
from __future__ import annotations

from .cinematic import build_cinematic_prompt, lint_prompt
from .core import make_storyboard, to_markdown


def compare_idea(idea: str, *, seconds: int = 25, shots: int = 5,
                 platform: str = "short", genre: str = "epic",
                 duration: int = 10, aspect: str = "16:9",
                 camera: str = "imax") -> dict:
    board = make_storyboard(idea, seconds, shots, platform)
    board_md = to_markdown(board)
    cine = build_cinematic_prompt(idea, genre=genre, duration=duration,
                                  aspect=aspect, camera=camera)
    board_lint = lint_prompt(board_md)
    cine_lint = lint_prompt(cine)
    rows = [
        ("Artefact", "shot-by-shot storyboard (Markdown)", "one five-stage cinematic prompt"),
        ("Shots / stages", f"{len(board['shots'])} shots with timestamps",
         "5 stages, per-second beats inside stage 5"),
        ("Characters", f"{len(board_md)}", f"{len(cine)}"),
        ("Words", f"{len(board_md.split())}", f"{len(cine.split())}"),
        ("Cinematic lint", f"{board_lint['score']}/{board_lint['max']}",
         f"{cine_lint['score']}/{cine_lint['max']}"),
        ("Lint is missing", ", ".join(board_lint["missing"]) or "—",
         ", ".join(cine_lint["missing"]) or "—"),
        ("Carries", "per-shot prompts, negatives, camera, voiceover, SRT/CSV exports",
         "camera/lens anchor, imperfections, audio + guardrail rules"),
        ("Best for", "planning a multi-shot video end to end",
         "pasting one polished prompt into a video model"),
    ]
    return {"idea": idea, "rows": rows, "storyboard": board_md,
            "cinematic": cine, "board_lint": board_lint, "cine_lint": cine_lint}


def format_compare(result: dict) -> str:
    lines = [f"# Compare: {result['idea']}", ""]
    width = max(len(r[0]) for r in result["rows"])
    for label, left, right in result["rows"]:
        lines.append(f"- **{label.ljust(width)}** storyboard: {left} | cinematic: {right}")
    lines += ["",
              "Rule of thumb: storyboard to *plan* the video, cinematic to *prompt* the model — "
              "and the storyboard's per-shot prompts can each be upgraded with `fix-prompt`."]
    return "\n".join(lines)
