"""Technique cards (v2.5) — machine-checkable shot recipes:
product-reveal beats, exploded teardown, isometric section,
concept mapping, shared-element match morph.

The cards live in data/techniques.json (registered data, loaded
strictly like the casebook). Sources: product-reveal beats and
the channel-key discipline after annnguyentt/anatomy-reveal-skill
(MIT); isometric section values after wheresryan22/anatomy (MIT)
and lucasmarkes/hairline (MIT); concept mapping after
wheresryan22/anatomy (MIT); shared-element morph after
motiondivision/motion's layoutId concept (MIT). The same cards
are registered as casebook cases (data/cases/) and motion
templates (data/motion/templates.json) so the Studio site's
build_data.py carries them into the website catalog.
"""
from __future__ import annotations

import json
from pathlib import Path

from .timeline import frame_window, validate_beat_windows

_TECH_PATH = Path(__file__).parent / "data" / "techniques.json"
_RAW = json.loads(_TECH_PATH.read_text(encoding="utf-8"))
TECHNIQUES: dict[str, dict] = {t["id"]: t for t in _RAW["techniques"]}


def _warn(rule: str, message: str, fix: str,
          level: str = "warning") -> dict:
    return {"level": level, "rule": rule, "message": message,
            "fix": fix}


def list_techniques() -> list[dict]:
    return list(TECHNIQUES.values())


def get_technique(technique_id: str) -> dict:
    try:
        return TECHNIQUES[technique_id]
    except KeyError:
        raise ValueError(
            f"unknown technique {technique_id!r}; "
            f"expected one of {sorted(TECHNIQUES)}") from None


def product_reveal_plan(duration_s: float = 10.0,
                        fps: float = 24) -> dict:
    """The product-reveal beat template as frame windows.

    Fixed-second beats (whip ~0.24s, detail hold 0.6-1s,
    explode ~0.4s) keep their lengths; share beats split the
    remaining time. Retiming follows the card's rule: the whip
    segment keeps its length, everything else scales."""
    card = get_technique("product-reveal")
    beats = card["beats"]
    fixed_total = 0.0
    share_total = 0.0
    resolved = []
    for beat in beats:
        seconds = beat.get("seconds")
        if isinstance(seconds, list):
            seconds = sum(seconds) / 2
        if seconds is not None:
            fixed_total += float(seconds)
            resolved.append((beat, float(seconds)))
        else:
            share_total += float(beat.get("share", 0))
            resolved.append((beat, None))
    flexible = duration_s - fixed_total
    if flexible <= 0 or share_total <= 0:
        raise ValueError(
            f"duration {duration_s}s leaves no room beyond the "
            f"fixed beats ({fixed_total:.2f}s)")
    windows = []
    cursor = 0
    plan_beats = []
    for beat, seconds in resolved:
        if seconds is None:
            seconds = flexible * float(beat["share"]) / share_total
        win = frame_window(seconds, fps, cursor)
        win["beat"] = beat["name"]
        win["rule"] = beat["rule"]
        windows.append(win)
        plan_beats.append({"name": beat["name"],
                           "seconds": round(seconds, 3),
                           "rule": beat["rule"]})
        cursor += win["duration_frames"]
    shot_frames = frame_window(duration_s, fps)["duration_frames"]
    # Frame rounding can overshoot by a frame; the last beat
    # absorbs it so the windows tile the shot exactly.
    overflow = cursor - shot_frames
    if overflow > 0 and windows:
        windows[-1]["duration_frames"] -= overflow
        cursor -= overflow
    return {"technique": "product-reveal", "duration_s": duration_s,
            "fps": fps, "beats": plan_beats,
            "beat_windows": windows,
            "findings": validate_beat_windows(windows, shot_frames)}


def lint_product_reveal(spec: dict) -> list[dict]:
    """Rhythm lint for a product-reveal spec: whip, hold and
    explode durations inside the card's measured bands; beat
    order intact. Reads spec fields whip_s / hold_s /
    explode_s / beats (names in order) when present."""
    findings: list[dict] = []
    card = get_technique("product-reveal")
    bands = card["rhythm_lint"]
    for field, band_key, label in (
            ("whip_s", "whip_s", "whip"),
            ("hold_s", "hold_s", "detail hold"),
            ("explode_s", "explode_s", "exploded separation")):
        value = spec.get(field)
        if isinstance(value, (int, float)) \
                and not isinstance(value, bool):
            lo, hi = bands[band_key]
            if not lo <= value <= hi:
                findings.append(_warn(
                    "technique.reveal-rhythm",
                    f"{label} {value:g}s outside the measured "
                    f"band {lo}-{hi}s — the reveal rhythm breaks "
                    "(whip too slow reads as a pan, hold too "
                    "short never registers the detail)",
                    f"keep the {label} inside {lo}-{hi}s"))
    beats = spec.get("beats")
    if isinstance(beats, (list, tuple)) and beats:
        names = [b.get("name") if isinstance(b, dict) else b
                 for b in beats]
        expected = [b["name"] for b in card["beats"]]
        positions = [expected.index(n) for n in names
                     if n in expected]
        if positions != sorted(positions):
            findings.append(_warn(
                "technique.reveal-order",
                f"reveal beats out of order: {names} — the "
                "template runs tumble -> whip -> macro -> hold "
                "-> function -> explode -> hero",
                "restore the template order; retime by scaling "
                "non-whip segments"))
    return findings


def exploded_spec(parts: list[dict], apart: float = 1.0) -> dict:
    """Build an exploded-view spec from parts [{name, depth,
    axis}] — depth 0 is the core, higher is more outer. The
    teardown order must run outer-first."""
    if not parts:
        raise ValueError("exploded spec needs at least one part")
    if not 0 <= apart <= 1:
        raise ValueError(f"apart must be in [0, 1], got {apart}")
    ordered = sorted(parts, key=lambda p: -float(p.get("depth", 0)))
    return {"technique": "exploded-view", "apart": float(apart),
            "parts": [{"name": str(p["name"]),
                       "depth": float(p.get("depth", 0)),
                       "axis": str(p.get("axis", "up")),
                       "travel": round(float(apart)
                                       * (1 + float(p.get("depth", 0))), 3)}
                      for p in ordered],
            "order": [str(p["name"]) for p in ordered]}


def lint_exploded(spec: dict) -> list[dict]:
    """Exploded-view checks: apart in [0,1]; a declared part
    order runs outer-first (depth non-increasing); travel grows
    with depth so shells clear the core."""
    findings: list[dict] = []
    apart = spec.get("apart")
    if isinstance(apart, (int, float)) and not 0 <= apart <= 1:
        findings.append(_warn(
            "technique.exploded-apart",
            f"apart {apart} outside [0, 1] — apart is the "
            "single 0-1 explosion driver",
            "clamp apart to [0, 1]", level="error"))
    parts = spec.get("parts")
    if isinstance(parts, (list, tuple)) and parts:
        depths = [float(p.get("depth", 0)) for p in parts
                  if isinstance(p, dict)]
        if depths != sorted(depths, reverse=True):
            findings.append(_warn(
                "technique.exploded-order",
                "part order is not outer-first — the teardown "
                "must run shells and fasteners first, core last, "
                "or parts pass through each other on the way out",
                "order parts by depth descending (outer first)"))
        travels = [float(p.get("travel", 0)) for p in parts
                   if isinstance(p, dict) and "travel" in p]
        if travels and depths and len(travels) == len(depths):
            pairs = sorted(zip(depths, travels))
            if any(pairs[i][1] > pairs[i + 1][1]
                   for i in range(len(pairs) - 1)):
                findings.append(_warn(
                    "technique.exploded-travel",
                    "a deeper part travels farther than a "
                    "shallower one — shells must clear the core, "
                    "not the reverse",
                    "travel grows with depth (outer parts go "
                    "farthest)"))
    return findings


def lint_technique(spec: dict) -> list[dict]:
    """Dispatch technique lint by spec['technique'] id."""
    tid = str(spec.get("technique", "")).strip()
    if tid == "product-reveal":
        return lint_product_reveal(spec)
    if tid == "exploded-view":
        return lint_exploded(spec)
    if tid in TECHNIQUES:
        return []
    return [_warn("technique.unknown",
                  f"unknown technique {tid!r}",
                  f"use one of {sorted(TECHNIQUES)}")]


def format_techniques() -> str:
    lines = ["technique cards (v2.5):"]
    for card in list_techniques():
        lines.append(f"  {card['id']:<22} {card['name']}")
    return "\n".join(lines)
