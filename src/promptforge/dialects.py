"""Model dialect layer — per-model prompt validation.

PromptForge's generators are model-agnostic; the models are not. Each
target model has its own documented limits and grammar (Seedance's
``@Image 1`` role-assignment references and 15 s generation window,
Kling's separate ``negative_prompt`` field and 2,500-character prompt
cap, Veo's discrete 4/6/8 s lengths and ``negativePrompt`` parameter,
Sora's discrete 4/8/12/16/20 s ``seconds`` parameter, …). This module
encodes those documented rules — summarised in
``data/dialects/<name>.md`` from the vendors' official documentation —
and validates a generated prompt / storyboard against them.

Strategy on violation: **warn, never silently rewrite**. The prompt is
printed unchanged; every violation becomes a precise warning on stderr
(what rule, what value, what to do instead). Auto-trimming a prompt
behind the user's back would break the lint scores we report.

Everything is local and deterministic: no network, no API key.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

_DATA_DIR = Path(__file__).parent / "data" / "dialects"


@dataclass(frozen=True)
class Dialect:
    name: str
    display: str
    min_seconds: int
    max_seconds: int
    aspects: frozenset[str]
    max_prompt_chars: int | None  # None = no documented cap
    negative_mode: str  # "inline" | "separate_field"
    doc_file: str
    notes: tuple[str, ...] = field(default=())
    # Discrete documented generation lengths (Veo 4/6/8, Sora
    # 4/8/12/16/20); None = any length inside [min_seconds, max_seconds].
    allowed_durations: frozenset[int] | None = None
    # Name of the separate negative field/parameter when
    # negative_mode == "separate_field" (Kling: negative_prompt,
    # Veo: negativePrompt).
    negative_field: str = "negative_prompt"


DIALECTS: dict[str, Dialect] = {
    "seedance": Dialect(
        name="seedance",
        display="Seedance 2.0 (ByteDance)",
        min_seconds=4,
        max_seconds=15,
        aspects=frozenset({"21:9", "16:9", "4:3", "1:1", "3:4", "9:16", "9:21"}),
        max_prompt_chars=None,
        negative_mode="inline",
        doc_file="seedance.md",
        notes=(
            "Reference assets must be named by type and index (@Image 1, @Video 1, @Audio 1) "
            "and each must be given a role (first frame, subject, camera movement, BGM, …).",
            "Structure the prompt as: subject definition, then a numbered Shot 1 / Shot 2 list, "
            "then style and constraint phrases.",
        ),
    ),
    "kling": Dialect(
        name="kling",
        display="Kling 3.0 / O3 (Kuaishou)",
        min_seconds=3,
        max_seconds=15,
        aspects=frozenset({"16:9", "9:16", "1:1"}),
        max_prompt_chars=2500,
        negative_mode="separate_field",
        doc_file="kling.md",
        notes=(
            "Negatives belong in the separate negative_prompt field, not in the main prompt.",
            "One clear action per shot; keep each shot's prompt concrete and comparatively short.",
        ),
    ),
    "veo": Dialect(
        name="veo",
        display="Veo 3.1 (Google)",
        min_seconds=4,
        max_seconds=8,
        aspects=frozenset({"16:9", "9:16"}),
        max_prompt_chars=None,
        negative_mode="separate_field",
        doc_file="veo.md",
        negative_field="negativePrompt",
        notes=(
            "Exclusions belong in the separate negativePrompt parameter, not in the prompt text.",
            "Duration, aspect ratio and resolution are parameters, not prose; "
            "reference-image generations are always 8s and take at most 3 asset images.",
        ),
        allowed_durations=frozenset({4, 6, 8}),
    ),
    "sora": Dialect(
        name="sora",
        display="Sora 2 / Sora 2 Pro (OpenAI)",
        min_seconds=4,
        max_seconds=20,
        aspects=frozenset({"16:9", "9:16"}),
        max_prompt_chars=None,
        negative_mode="inline",
        doc_file="sora.md",
        notes=(
            "Model, size and length are API parameters only (seconds: 4/8/12/16/20) — "
            "prose cannot change the container.",
            "One camera setup and one subject action per shot block; dialogue goes in "
            "its own Dialogue block; there is no negative-prompt parameter, so steer positively.",
        ),
        allowed_durations=frozenset({4, 8, 12, 16, 20}),
    ),
}

TARGETS = ["none", *sorted(DIALECTS)]

_REF_WORDS = re.compile(r"\b(reference (image|video|audio)|first frame|last frame|uploaded (image|video|audio))\b", re.I)
_REF_SYNTAX = re.compile(r"@?(Image|Video|Audio)\s*\d")
_NEGATIVE_SECTION = re.compile(r"(?im)^(negative prompt|negative|guardrails?)\s*[:：]", re.I)


def get_dialect(target: str) -> Dialect:
    try:
        return DIALECTS[target]
    except KeyError:
        raise ValueError(f"model target must be one of {TARGETS}") from None


def dialect_doc(target: str) -> str:
    """The human-readable dialect sheet shipped in data/dialects/."""
    d = get_dialect(target)
    return (_DATA_DIR / d.doc_file).read_text(encoding="utf-8")


def validate_prompt_text(text: str, target: str, *, duration: int | None = None,
                         aspect: str | None = None) -> list[str]:
    """Validate one prompt text against a dialect. Returns warnings."""
    d = get_dialect(target)
    warnings: list[str] = []
    if duration is not None:
        if duration > d.max_seconds:
            warnings.append(
                f"{d.display}: planned duration {duration}s exceeds the "
                f"{d.max_seconds}s single-generation maximum — split it into "
                f"per-shot generations of ≤{d.max_seconds}s each.")
        elif duration < d.min_seconds:
            warnings.append(
                f"{d.display}: planned duration {duration}s is below the "
                f"{d.min_seconds}s single-generation minimum.")
        elif d.allowed_durations is not None and duration not in d.allowed_durations:
            allowed = "/".join(f"{s}s" for s in sorted(d.allowed_durations))
            warnings.append(
                f"{d.display}: planned duration {duration}s is not a documented "
                f"generation length for this model (allowed: {allowed}) — "
                f"pick the nearest allowed length; the length is a parameter, "
                f"prose cannot change it.")
    if aspect is not None and aspect not in d.aspects:
        warnings.append(
            f"{d.display}: aspect ratio {aspect} is not supported "
            f"(supported: {', '.join(sorted(d.aspects))}).")
    if d.max_prompt_chars is not None and len(text) > d.max_prompt_chars:
        warnings.append(
            f"{d.display}: prompt is {len(text)} characters, over the "
            f"{d.max_prompt_chars}-character limit — shorten it before submitting.")
    if d.negative_mode == "separate_field" and _NEGATIVE_SECTION.search(text):
        warnings.append(
            f"{d.display}: this prompt carries an inline negative/guardrail section — "
            f"{d.display} expects negatives in the separate {d.negative_field} field; "
            f"move that section out of the positive prompt.")
    if d.name == "seedance" and _REF_WORDS.search(text) and not _REF_SYNTAX.search(text):
        warnings.append(
            f"{d.display}: the prompt talks about reference assets but never names one "
            f"with the @Image 1 / @Video 1 / @Audio 1 syntax, and every reference needs "
            f"an explicit role (first frame, subject, camera movement, …).")
    return warnings


def validate_board(board: dict, target: str) -> list[str]:
    """Validate a storyboard dict (core.make_storyboard output)."""
    d = get_dialect(target)
    warnings = validate_prompt_text(
        "", target,
        duration=int(board.get("total_seconds", 0)),
        aspect=board.get("aspect_ratio"))
    if board.get("total_seconds", 0) > d.max_seconds:
        warnings = [w for w in warnings if "single-generation" not in w]
        warnings.insert(0,
            f"{d.display}: storyboard totals {board['total_seconds']}s but one generation "
            f"covers at most {d.max_seconds}s — generate it shot by shot "
            f"({len(board.get('shots', []))} shots), one prompt per shot.")
    if d.max_prompt_chars is not None:
        for shot in board.get("shots", []):
            prompt = shot.get("visual_prompt", "")
            if len(prompt) > d.max_prompt_chars:
                warnings.append(
                    f"{d.display}: shot {shot.get('index', '?')} prompt is {len(prompt)} "
                    f"characters, over the {d.max_prompt_chars}-character limit.")
    return warnings


def format_warnings(warnings: list[str]) -> list[str]:
    return [f"model-target warning: {w}" for w in warnings]
