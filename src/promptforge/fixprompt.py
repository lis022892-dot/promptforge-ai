"""fix-prompt — turn a naive video prompt into a five-stage cinematic one.

The repair is not a second, competing generator: it reuses the exact same
machinery as `promptforge cinematic` (genre packs, camera anchoring,
imperfection banks, breath-like handheld rule, per-second beats, quiet
ending, guardrails) and scores both sides with the exact same
`lint_prompt` checklist, so the before/after numbers are honest.
"""
from __future__ import annotations

import re

from .cinematic import GENRE_PACKS, build_cinematic_prompt, lint_prompt
from .core import detect_genre

# v1.2: the rebuilt prompt must not carry the original's empty filler
# words into its beats ("epic cinematic 4K video of a swordsman,
# stunning..." -> "video of a swordsman"). Same blacklist as the lint.
_FILLER_STRIP = re.compile(
    r"\b(?:cinematic|epic|stunning|masterpiece|8k|4k|hyper[- ]?realistic|"
    r"highly detailed|octane|unreal engine|vray)\b|beautiful lighting|"
    r"dynamic camera|amazing quality|\(\s*[\w ]+:\s*\d+(?:\.\d+)?\s*\)",
    re.I)


def _strip_filler(text: str) -> str:
    cleaned = _FILLER_STRIP.sub("", text)
    cleaned = re.sub(r"\s*,\s*,", ",", cleaned)
    cleaned = re.sub(r"^\s*,\s*", "", cleaned)
    return " ".join(cleaned.split()).strip(" ,") or text


def fix_prompt(text: str, genre: str | None = None, duration: int = 10,
               aspect: str | None = None, camera: str = "imax") -> dict:
    """Rebuild `text` as a five-stage cinematic prompt and score both sides."""
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        raise ValueError("prompt text is empty")
    if genre is None:
        detected, _ = detect_genre(cleaned)
        genre = detected if detected in GENRE_PACKS else "epic"
    if aspect is None:
        low = cleaned.lower()
        aspect = "9:16" if ("9:16" in cleaned or "vertical" in low) else "16:9"
    fixed = build_cinematic_prompt(_strip_filler(cleaned), genre=genre,
                                   duration=duration, aspect=aspect,
                                   camera=camera)
    return {
        "original": text,
        "fixed": fixed,
        "genre": genre,
        "aspect": aspect,
        "camera": camera,
        "duration": duration,
        "before": lint_prompt(text),
        "after": lint_prompt(fixed),
    }


def format_fix_report(result: dict) -> str:
    """Human-readable report: score comparison, then the fixed prompt."""
    b, a = result["before"], result["after"]
    lines = [
        f"fix-prompt: {b['score']}/{b['max']} -> {a['score']}/{a['max']} "
        f"(genre: {result['genre']}, aspect: {result['aspect']}, camera: {result['camera']})",
        "",
        "Before — missing:",
    ]
    lines += [f"  [ ] {name}" for name in b["missing"]] or ["  (nothing missing)"]
    lines += ["", "After — still missing:"]
    lines += [f"  [ ] {name}" for name in a["missing"]] or ["  (nothing missing)"]
    lines += ["", "--- fixed prompt ---", result["fixed"]]
    return "\n".join(lines)
