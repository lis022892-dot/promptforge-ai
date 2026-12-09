"""Backend registry — one declarative table for every generation/render
backend PromptForge plans against.

Method note (v1.8): the registry shape — backends declare their own
capabilities and cost model in one place, and planning code (budget
guard, capability cards) reads from that table instead of scattering
price constants through callers — follows the tool-registry approach
of OpenMontage (AGPL-3.0; method studied, no code copied). All data
and code here are PromptForge's own.

Prices are *planning defaults*, not vendor quotes: each entry carries
``price_basis`` (where the number came from and when it was set) so a
stale default is visible instead of silently wrong. A project budget
file can override any price (see budget.py ``price_overrides``).

Everything is local and deterministic: no network, no API key. The
registry never calls a backend; it only describes them for cost
estimation and routing advice.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# Cost-model units. "per_second" bills generated seconds, "per_clip"
# bills whole clips of ``clip_seconds`` (partial clips round up),
# "per_image" / "per_word" / "per_track" are unit counts, "flat" is
# one charge per job regardless of size.
COST_UNITS = ("per_second", "per_clip", "per_image", "per_word",
              "per_track", "flat")

BACKEND_KINDS = ("video", "image", "tts", "music", "stock", "render")


@dataclass(frozen=True)
class Backend:
    name: str
    display: str
    kind: str  # one of BACKEND_KINDS
    cost_unit: str  # one of COST_UNITS
    cost_usd: float  # planning-default price per unit
    clip_seconds: float = 0.0  # for per_clip: seconds one clip covers
    free: bool = False
    dialect: str = ""  # dialects.py target name, "" = model-agnostic
    capabilities: tuple[str, ...] = field(default=())
    price_basis: str = "planning default set 2026-12-08; override per project"
    license_note: str = ""


BACKENDS: dict[str, Backend] = {
    # --- video generation (dialect-bound; see dialects.py) ---
    "seedance": Backend(
        name="seedance", display="Seedance 2.0 (ByteDance)", kind="video",
        cost_unit="per_second", cost_usd=0.07, dialect="seedance",
        capabilities=("text-to-video", "image-to-video", "omni-reference",
                      "native-audio"),
        license_note="commercial use per ByteDance/Volcengine terms; "
                     "check the plan tier before paid delivery"),
    "kling": Backend(
        name="kling", display="Kling (Kuaishou)", kind="video",
        cost_unit="per_clip", cost_usd=0.35, clip_seconds=5.0,
        dialect="kling",
        capabilities=("text-to-video", "image-to-video", "elements",
                      "lip-sync"),
        license_note="commercial use per Kuaishou terms; watermark rules "
                     "differ by plan tier"),
    "veo": Backend(
        name="veo", display="Veo (Google)", kind="video",
        cost_unit="per_second", cost_usd=0.40, dialect="veo",
        capabilities=("text-to-video", "image-to-video", "native-audio",
                      "json-prompt"),
        license_note="commercial use per Google terms; SynthID watermark "
                     "is embedded"),
    "sora": Backend(
        name="sora", display="Sora (OpenAI)", kind="video",
        cost_unit="per_second", cost_usd=0.30, dialect="sora",
        capabilities=("text-to-video", "image-to-video", "storyboard"),
        license_note="commercial use per OpenAI terms"),
    "generic-video": Backend(
        name="generic-video", display="Generic video model (unspecified)",
        kind="video", cost_unit="per_clip", cost_usd=0.30,
        clip_seconds=5.0,
        capabilities=("text-to-video",),
        price_basis="mid-range planning default for an unnamed backend, "
                    "set 2026-12-08; override per project"),
    # --- image generation ---
    "generic-image": Backend(
        name="generic-image", display="Generic image model (unspecified)",
        kind="image", cost_unit="per_image", cost_usd=0.04,
        capabilities=("text-to-image", "image-edit"),
        price_basis="mid-range planning default for an unnamed backend, "
                    "set 2026-12-08; override per project"),
    # --- speech / music ---
    "chatterbox-local": Backend(
        name="chatterbox-local", display="Chatterbox TTS (local)",
        kind="tts", cost_unit="per_word", cost_usd=0.0, free=True,
        capabilities=("voice-clone", "emotion-control", "offline"),
        license_note="MIT; runs locally, no per-call cost"),
    "kokoro-local": Backend(
        name="kokoro-local", display="Kokoro TTS (local)", kind="tts",
        cost_unit="per_word", cost_usd=0.0, free=True,
        capabilities=("preset-voices", "offline"),
        license_note="Apache-2.0; runs locally, no per-call cost"),
    "cloud-tts": Backend(
        name="cloud-tts", display="Cloud TTS (unspecified)", kind="tts",
        cost_unit="per_word", cost_usd=0.00003,
        capabilities=("preset-voices", "voice-clone"),
        price_basis="planning default ~$30 per 1M characters class, "
                    "set 2026-12-08; override per project",
        license_note="check the provider's commercial/clone terms; "
                     "voice.py license guard has the per-engine verdicts"),
    "cloud-music": Backend(
        name="cloud-music", display="Cloud music generation (unspecified)",
        kind="music", cost_unit="per_track", cost_usd=0.10,
        capabilities=("text-to-music",),
        price_basis="planning default, set 2026-12-08; override per project",
        license_note="generated-music commercial rights vary by provider "
                     "and plan; verify before monetized delivery"),
    # --- free stock / public-domain sources (license still applies) ---
    "stock-pexels": Backend(
        name="stock-pexels", display="Pexels stock library", kind="stock",
        cost_unit="flat", cost_usd=0.0, free=True,
        capabilities=("stock-video", "stock-photo"),
        license_note="Pexels License: free use incl. commercial, no "
                     "attribution required; record provider + original "
                     "URL in the asset ledger anyway"),
    "stock-pixabay": Backend(
        name="stock-pixabay", display="Pixabay stock library", kind="stock",
        cost_unit="flat", cost_usd=0.0, free=True,
        capabilities=("stock-video", "stock-photo", "stock-music"),
        license_note="Pixabay Content License: free use incl. commercial "
                     "with restrictions (no standalone resale, trademark/"
                     "personality caveats); record provenance per asset"),
    "public-domain-archive": Backend(
        name="public-domain-archive",
        display="Public-domain archives (Archive.org Prelinger, NASA, "
                "Wikimedia Commons PD)",
        kind="stock", cost_unit="flat", cost_usd=0.0, free=True,
        capabilities=("archival-footage", "stock-photo"),
        license_note="public domain / CC0 items only — verify the "
                     "individual item's rights statement; some archive "
                     "items are merely 'no known restrictions'"),
    # --- local rendering / post (our own stack) ---
    "ffmpeg-local": Backend(
        name="ffmpeg-local", display="FFmpeg + Forge timeline station (local)",
        kind="render", cost_unit="flat", cost_usd=0.0, free=True,
        capabilities=("edit", "interpolate", "loudnorm", "qc"),
        license_note="FFmpeg LGPL/GPL build-dependent; local processing, "
                     "no per-call cost"),
    "remotion-local": Backend(
        name="remotion-local", display="Remotion (local render)", kind="render",
        cost_unit="flat", cost_usd=0.0, free=True,
        capabilities=("programmatic-video", "captions", "end-cards"),
        license_note="Remotion license: free for individuals and teams "
                     "of up to 3; larger teams need a company license — "
                     "verify before commercial team use"),
}


def get_backend(name: str) -> Backend:
    try:
        return BACKENDS[name]
    except KeyError:
        raise ValueError(
            f"unknown backend {name!r}; known: {sorted(BACKENDS)}") from None


def list_backends(kind: str | None = None) -> list[Backend]:
    if kind is not None and kind not in BACKEND_KINDS:
        raise ValueError(f"kind must be one of {BACKEND_KINDS}")
    return [b for b in BACKENDS.values() if kind is None or b.kind == kind]


def backend_to_dict(backend: Backend) -> dict:
    return {
        "name": backend.name,
        "display": backend.display,
        "kind": backend.kind,
        "cost_unit": backend.cost_unit,
        "cost_usd": backend.cost_usd,
        "clip_seconds": backend.clip_seconds,
        "free": backend.free,
        "dialect": backend.dialect,
        "capabilities": list(backend.capabilities),
        "price_basis": backend.price_basis,
        "license_note": backend.license_note,
    }


def unit_price(backend: Backend, overrides: dict | None = None) -> float:
    """Effective per-unit price, honoring a project's price overrides."""
    if overrides and backend.name in overrides:
        return float(overrides[backend.name])
    return backend.cost_usd


def estimate_units(backend: Backend, *, seconds: float = 0.0,
                   count: float = 0.0) -> float:
    """How many billable units a job consumes on this backend.

    ``seconds`` drives per_second/per_clip backends; ``count`` drives
    per_image/per_word/per_track. Flat backends always bill 1.
    """
    if backend.cost_unit == "per_second":
        return float(seconds)
    if backend.cost_unit == "per_clip":
        if backend.clip_seconds <= 0:
            raise ValueError(f"backend {backend.name!r} has no clip_seconds")
        import math
        return float(math.ceil(seconds / backend.clip_seconds)) if seconds > 0 else 0.0
    if backend.cost_unit in ("per_image", "per_word", "per_track"):
        return float(count)
    return 1.0  # flat


def estimate_cost(name: str, *, seconds: float = 0.0, count: float = 0.0,
                  overrides: dict | None = None) -> dict:
    """One backend, one job: units x unit price, with the basis shown."""
    backend = get_backend(name)
    units = estimate_units(backend, seconds=seconds, count=count)
    price = unit_price(backend, overrides)
    return {
        "backend": backend.name,
        "display": backend.display,
        "kind": backend.kind,
        "cost_unit": backend.cost_unit,
        "units": round(units, 4),
        "unit_price_usd": price,
        "total_usd": round(units * price, 4),
        "free": backend.free or price == 0.0,
        "price_basis": ("project override" if overrides and name in overrides
                        else backend.price_basis),
    }


def backends_report(kind: str | None = None) -> str:
    lines = ["Backend registry (planning prices — override per project):"]
    for b in list_backends(kind):
        price = ("free" if b.free else
                 f"${b.cost_usd:g} {b.cost_unit.replace('_', ' ')}")
        extra = f", {b.clip_seconds:g}s clips" if b.cost_unit == "per_clip" else ""
        dialect = f" [dialect: {b.dialect}]" if b.dialect else ""
        lines.append(f"  {b.name:<22} {b.kind:<7} {price}{extra}{dialect}")
        lines.append(f"      {b.display} — {', '.join(b.capabilities)}")
    return "\n".join(lines)
