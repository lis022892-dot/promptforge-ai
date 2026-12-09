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
    # Capability card (v1.3): a dialect sheet says *how to write* for a
    # model; the card says *whether to use it at all* — dated hard
    # limits, known failure modes, and where to route instead. The
    # dated-card + upgrade-routing structure follows the model-notes
    # practice of masonmosen/muse-video-prompt-skill (MIT); the facts
    # are each vendor's documented behaviour, not that repo's claims.
    measured: str = "2026-12-06"
    failure_modes: tuple[str, ...] = field(default=())
    upgrade_to: str = ""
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
        failure_modes=(
            "Unnamed or role-less references get ignored or misassigned.",
            "Multi-shot identity still drifts without a character sheet restated per shot.",
        ),
        upgrade_to="For strict face-lock across many shots this is the routing target "
                   "(role-assigned omni references); beyond that, a LoRA/FaceID pipeline.",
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
        failure_modes=(
            "Prompts over 2,500 characters are rejected or truncated.",
            "Inline negative sections dilute the positive prompt; use the negative_prompt field.",
        ),
        upgrade_to="For role-assigned multi-reference identity work, route to Seedance.",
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
        failure_modes=(
            "Reference-image generations are locked to 8s with at most 3 asset images — "
            "long multi-shot identity chains do not fit.",
            "Non-documented durations (anything but 4/6/8s) cannot be requested in prose.",
        ),
        upgrade_to="For multi-shot face-lock chains, route to Seedance (role-assigned references).",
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
        failure_modes=(
            "No negative-prompt parameter — exclusions must be phrased as positive steering.",
            "Prose cannot change duration or size; wrong seconds/size parameters fail the request.",
        ),
        upgrade_to="For explicit exclusion control, route to Kling or Veo (separate negative field).",
    ),
    "muse": Dialect(
        name="muse",
        display="Muse Video (Meta)",
        min_seconds=1,
        max_seconds=10,
        aspects=frozenset({"9:16", "16:9", "1:1", "4:3", "3:4"}),
        max_prompt_chars=None,
        negative_mode="inline",
        doc_file="muse.md",
        notes=(
            "Native ceiling is 720p / 24fps / ~10s per segment with no audio input — "
            "4K, 30/60fps and >10s single-generation claims in prose are ignored "
            "(measured on real outputs; 19.5% of viral prompts claim them anyway).",
            "Longer pieces are built as ≤10s acts: repeat the subject paragraph "
            "verbatim per act, chain via last frame / resume_from_snapshot_id, "
            "and carry one strong visual symbol (costume/prop).",
            "Reference-image filenames must be ASCII — non-ASCII names trigger an "
            "upstream HTTP 400 on upload.",
            "Prompt length is school-specific (POV ~400字, dance 700-1200, "
            "sensory 600-1200 with the sound layer written as protagonist, "
            "fashion portrait ~2100, multi-act drama 2400-3800) — see schools.py.",
            "UGC commerce: write prompts in English for ordinary Western faces, "
            "keep the first frame neutral-expression, split A-roll/B-roll with "
            "7-9s lines and the product static on the table.",
            "Chinese long dialogue drifts toward a Taiwan accent — generate "
            "silent and dub/lip-sync in post for mainland dialogue.",
        ),
        measured="2026-12-09",
        failure_modes=(
            "Cross-segment face-lock is weak: the same reference person can "
            "change faces across acts even with strong lock wording.",
            "4-5 strong actions in one 10s segment make the model self-cut "
            "at ~6.8s and drift in a stranger face; cap 2-3 natural actions.",
            "Unspecified sound layers get a cheap mismatched BGM (audio is "
            "always emitted) — sensory pieces must write the sound explicitly.",
            "Spec claims beyond 720p/24fps/10s are silently ignored, and the "
            "dead words dilute effective instructions.",
        ),
        upgrade_to="For strict same-face close-up drama across segments, route "
                   "to Seedance-class models with strong character references; "
                   "for native 4K/60fps brand work, use Muse only for "
                   "creative mock-ups.",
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


def capability_card(target: str) -> dict:
    """Dated capability card: hard limits, failure modes, upgrade route.

    Answers "should this model do this job at all, and if not, where
    instead" — the routing half of the dialect layer. Facts come from
    the vendors' documented behaviour summarised in the dialect sheets.
    """
    d = get_dialect(target)
    card = {
        "target": d.name,
        "display": d.display,
        "measured": d.measured,
        "hard_limits": {
            "min_seconds": d.min_seconds,
            "max_seconds": d.max_seconds,
            "allowed_durations": sorted(d.allowed_durations) if d.allowed_durations else None,
            "aspects": sorted(d.aspects),
            "max_prompt_chars": d.max_prompt_chars,
            "negative_mode": d.negative_mode,
            "negative_field": d.negative_field if d.negative_mode == "separate_field" else None,
        },
        "failure_modes": list(d.failure_modes),
        "upgrade_to": d.upgrade_to,
    }
    # Cost model from the shared backend registry (v1.8): the card says
    # whether to use the model; the registry says what it costs. One
    # table, read by both the card and the budget guard.
    from .backends import BACKENDS

    backend = BACKENDS.get(d.name)
    if backend is not None:
        card["cost_model"] = {
            "backend": backend.name,
            "cost_unit": backend.cost_unit,
            "cost_usd": backend.cost_usd,
            "clip_seconds": backend.clip_seconds,
            "price_basis": backend.price_basis,
            "license_note": backend.license_note,
        }
    return card


_FACE_LOCK_DEMAND = re.compile(
    r"\b(same face|identical face|face must not change|never redesign the face|"
    r"exact same person|face-lock|face lock)\b", re.I)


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
    if _FACE_LOCK_DEMAND.search(text) and d.name in ("veo", "sora"):
        warnings.append(
            f"{d.display}: this prompt demands strict face-lock, which {d.display} "
            f"cannot hold across a multi-shot chain ({'; '.join(d.failure_modes[:1])}) "
            f"— {d.upgrade_to}")
    if d.name == "muse":
        from .cinematic import (action_density_warnings,
                                reference_dependency_warnings,
                                spec_honesty_warnings)
        for w in spec_honesty_warnings(text, dialect="muse"):
            warnings.append(f"{d.display}: {w['message']} Fix: {w['fix']}")
        for w in action_density_warnings(
                text, seconds=float(duration or 10)):
            warnings.append(f"{d.display}: {w['message']} Fix: {w['fix']}")
        if _FACE_LOCK_DEMAND.search(text):
            warnings.append(
                f"{d.display}: this prompt demands strict face-lock; Muse "
                f"face-lock across segments is weak even with strong lock "
                f"wording — {d.upgrade_to}")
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
    if d.name == "muse":
        from .core import validate_ref_filenames
        for problem in validate_ref_filenames(board):
            warnings.append(f"{d.display}: {problem}")
        total = float(board.get("total_seconds", 0) or 0)
        if total > d.max_seconds:
            from .core import split_board_into_acts, validate_act_consistency
            acts = split_board_into_acts(board, max_act_seconds=d.max_seconds)
            for problem in validate_act_consistency(
                    acts, max_act_seconds=d.max_seconds):
                warnings.append(f"{d.display}: act plan — {problem}")
    return warnings


def format_warnings(warnings: list[str]) -> list[str]:
    return [f"model-target warning: {w}" for w in warnings]
