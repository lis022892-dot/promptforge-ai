"""Cinematic 5-stage prompt builder.

Implements the five-stage structure used by top AI-short-film creators
(core theme -> character & scene -> atmosphere & quality -> camera rules ->
per-second storyboard), with real camera/lens anchoring, deliberate
imperfections, an empty ending, production-audio rule and anti-garble
guardrails. Plus a 10-item self-check (`lint_prompt`) that scores any
video prompt against the same rules.

Everything is local and deterministic: no network, no API key.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

# Camera anchors are data files too (same assetisation pattern as the
# genre packs, applied to the camera cards): one Markdown file per
# camera in data/cameras/<name>.md, listed in data/cameras/index.json,
# each carrying a single `anchor: value` line (camera body + lens +
# focal length + aperture). Adding a camera = adding a file and an
# index entry; no code change needed.
_CAMERA_DIR = Path(__file__).parent / "data" / "cameras"


def _load_cameras() -> dict[str, str]:
    index = json.loads((_CAMERA_DIR / "index.json").read_text(encoding="utf-8"))
    cameras: dict[str, str] = {}
    for entry in index["cameras"]:
        for line in (_CAMERA_DIR / entry["file"]).read_text(encoding="utf-8").splitlines():
            if ": " in line and not line.lstrip().startswith(("<!--", "#")):
                key, value = line.split(": ", 1)
                if key.strip() == "anchor":
                    cameras[entry["name"]] = value.strip()
        if entry["name"] not in cameras:
            raise ValueError(f"camera card {entry['file']} is missing key: anchor")
    return cameras


CAMERAS: dict[str, str] = _load_cameras()

# Genre packs are data files, not code (v0.8 template assetisation):
# one Markdown file per pack in data/genres/<name>.md, listed in
# data/genres/index.json. Each file carries four `key: value` lines —
# tags (core-theme tags), flaws (imperfection bank), mid (mid-action
# beat), ending (empty/quiet ending). Adding a pack = adding a file and
# an index entry; no code change needed.
_GENRE_DIR = Path(__file__).parent / "data" / "genres"
_PACK_KEYS = ("tags", "flaws", "mid", "ending")


def _load_genre_packs() -> dict[str, tuple[str, str, str, str]]:
    index = json.loads((_GENRE_DIR / "index.json").read_text(encoding="utf-8"))
    packs: dict[str, tuple[str, str, str, str]] = {}
    for entry in index["genres"]:
        fields: dict[str, str] = {}
        for line in (_GENRE_DIR / entry["file"]).read_text(encoding="utf-8").splitlines():
            if ": " in line and not line.lstrip().startswith(("<!--", "#")):
                key, value = line.split(": ", 1)
                if key.strip() in _PACK_KEYS:
                    fields[key.strip()] = value.strip()
        missing = [k for k in _PACK_KEYS if k not in fields]
        if missing:
            raise ValueError(f"genre pack {entry['file']} is missing keys: {missing}")
        packs[entry["name"]] = tuple(fields[k] for k in _PACK_KEYS)  # type: ignore[assignment]
    return packs


GENRE_PACKS: dict[str, tuple[str, str, str, str]] = _load_genre_packs()

DEFAULT_PACK = GENRE_PACKS["epic"]


def _beats(duration: int, pack: tuple[str, str, str, str], idea: str) -> list[str]:
    _, flaws, mid, ending = pack
    a = max(1, round(duration * 0.3))
    b = max(a + 1, round(duration * 0.7))
    return [
        f"0-{a}s: {idea} — establish the scene and the character in one clear image; "
        f"small true details visible: {flaws}.",
        f"{a}-{b}s: {mid}; the physical world reacts (fabric, water, dust, light) in believable ways.",
        f"{b}-{duration}s: the action resolves and settles. Ending: no dialogue, "
        f"no explosion, no light burst — {ending}.",
    ]


def build_cinematic_prompt(idea: str, genre: str = "epic", duration: int = 10,
                           aspect: str = "16:9", camera: str = "imax",
                           character: str | None = None) -> str:
    pack = GENRE_PACKS.get(genre, DEFAULT_PACK)
    tags, flaws, _, _ = pack
    who = character or "the character described in the idea, with natural skin texture, visible pores, and lived-in clothing"
    lines = [
        f"{'Widescreen 16:9' if aspect == '16:9' else 'Vertical 9:16'} cinematic.",
        f"Core theme: {tags}.",
        f"Character & scene: {who}. Imperfections kept, not airbrushed: {flaws}. "
        "The environment is specific and physical — surfaces, weather and light behave realistically.",
        f"Atmosphere & quality: {CAMERAS.get(camera, CAMERAS['imax'])}. "
        "Low-saturation cinematic grade, fine film grain, motivated practical lighting.",
        "Camera rules: one single continuous shot, handheld — extremely subtle, "
        "breath-like camera float throughout; one slow move only, no fast pans.",
        "Storyboard:",
        *[f"  {beat}" for beat in _beats(duration, pack, idea)],
        "Audio: production audio only — the real sounds of the scene. No score, no dialogue unless scripted.",
        "Guardrails: original characters only, no logos, no readable text anywhere "
        "(signs and screens stay blurred shapes of color).",
    ]
    return "\n".join(lines)


_CHECKS: list[tuple[str, re.Pattern]] = [
    ("real camera body named", re.compile(r"IMAX|Alexa|Bolex|RED |Panavision camera|film camera", re.I)),
    ("lens named", re.compile(r"Panavision|Cooke|Zeiss|Leica|Switar|anamorphic lens", re.I)),
    ("focal length + aperture", re.compile(r"\d+\s*mm.*f/\d", re.I)),
    ("imperfections described", re.compile(r"scar|worn|torn|scratch|mud|stain|blemish|pores|chipped|fingerprint", re.I)),
    ("per-second / per-shot beats", re.compile(r"\d+\s*[-–]\s*\d+\s*s\b|shot \d", re.I)),
    ("camera movement rule", re.compile(r"handheld|locked-off|dolly|breath-like|single continuous shot", re.I)),
    ("empty / quiet ending", re.compile(r"no dialogue|no explosion|just the|ending:", re.I)),
    ("audio rule", re.compile(r"production audio|no score|sound only", re.I)),
    ("no-readable-text guardrail", re.compile(r"no readable text|no logos|blurred.*text|no text", re.I)),
    ("aspect ratio declared", re.compile(r"16:9|9:16|widescreen|vertical", re.I)),
]


def lint_prompt(text: str) -> dict:
    passed = [name for name, pat in _CHECKS if pat.search(text)]
    missing = [name for name, pat in _CHECKS if not pat.search(text)]
    return {"score": len(passed), "max": len(_CHECKS),
            "passed": passed, "missing": missing}
