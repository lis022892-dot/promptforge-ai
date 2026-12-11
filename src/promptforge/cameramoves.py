"""Camera-move library — structured move taxonomy + seam continuity.

Method note (v2.0): the taxonomy (move names, what each does, when
not to use it, one-move-per-segment, inertia continuity between
segments, emotion-driven push/pull, scale/speed contrast) is
distilled from Lonely__MH's camera-move tutorial and the MIT
ai-camera-director skill dictionary (methods studied; all phrasing
here is PromptForge's own). The dictionary in the wild lists 22
moves in 3 categories; the article's five use-case chapters add the
focus/POV/occlusion family, for 28 moves here.

The seam rule encodes the Forge workflow's motion-continuity gate:
consecutive segments keep their camera-travel headings within 30
degrees, or the join reads as a direction break. A transition device
(whip pan, occlusion pass, through-door) or a stopped frame resets
inertia and exempts the seam. This is the *motion* 30-degree rule;
the *coverage* 30-degree rule (change angle or read as a jump cut)
lives in core.validate_storyboard_grammar and is complementary.

Headings are subject-relative travel directions at segment end:
0 = toward/with the subject, 180 = retreating, 90 = lateral.
``heading_deg=None`` marks moves with no travel (static, focus pull):
they neither break nor carry inertia.

Everything is local and deterministic: no network, no API key.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

_MOVES_DIR = Path(__file__).parent / "data" / "moves"
_CAMERAS_DIR = Path(__file__).parent / "data" / "cameras"

SEAM_LIMIT_DEG = 30

# ---------------------------------------------------------------------------
# Parametric camera specs (v2.5). The parameter model — vertical fov,
# filmGauge=35 focal<->fov conversion, orbit (theta) / tilt (phi) /
# radius separation, dolly (move the camera) vs zoom (change focal
# length), dampingFactor 0.05 inertia settle — follows three.js
# PerspectiveCamera + OrbitControls (mrdoob/three.js, MIT; method and
# parameter semantics studied 2026-12-11, values recomputed for a
# full-frame 36x24 mm sensor in data/cameras/focal_table.json).
# ---------------------------------------------------------------------------

_SENSOR_H_MM = 24.0
_SENSOR_W_MM = 36.0
DAMPING_FACTOR_DEFAULT = 0.05
TILT_POLE_WARN_DEG = 80.0

_FOCAL_DATA = json.loads(
    (_CAMERAS_DIR / "focal_table.json").read_text(encoding="utf-8"))
FOCAL_BANDS: list[dict] = list(_FOCAL_DATA["bands"])


def focal_to_vfov(focal_mm: float, sensor_h_mm: float = _SENSOR_H_MM) -> float:
    """Vertical field of view (degrees) for a focal length — the
    three.js ``fov`` convention (vertical, filmGauge family)."""
    if focal_mm <= 0:
        raise ValueError(f"focal_mm must be positive, got {focal_mm}")
    return math.degrees(2 * math.atan((sensor_h_mm / 2) / focal_mm))


def focal_to_hfov(focal_mm: float, sensor_w_mm: float = _SENSOR_W_MM) -> float:
    if focal_mm <= 0:
        raise ValueError(f"focal_mm must be positive, got {focal_mm}")
    return math.degrees(2 * math.atan((sensor_w_mm / 2) / focal_mm))


def vfov_to_focal(fov_deg: float, sensor_h_mm: float = _SENSOR_H_MM) -> float:
    if not 0 < fov_deg < 180:
        raise ValueError(f"fov_deg must be in (0, 180), got {fov_deg}")
    return (sensor_h_mm / 2) / math.tan(math.radians(fov_deg / 2))


def focal_band(focal_mm: float) -> dict:
    """Nearest standard band (24/35/50/85 mm) with its table values."""
    band = min(FOCAL_BANDS, key=lambda b: abs(b["focal_mm"] - focal_mm))
    return dict(band)


def build_camera_spec(focal_mm: float = 35, orbit_deg: float = 0.0,
                      tilt_deg: float = 0.0,
                      dolly: dict | None = None,
                      zoom: dict | None = None,
                      pan: str | None = None,
                      damping: bool | float = False) -> dict:
    """Build a parametric camera spec.

    ``dolly`` is {"from_m": x, "to_m": y} (camera physically moves —
    perspective changes); ``zoom`` is {"from_x": a, "to_x": b}
    (focal length changes — perspective does not). Declaring both is
    an error: the two read completely differently on screen.
    ``orbit_deg`` is the azimuth travel (theta), ``tilt_deg`` the
    polar tilt from level (phi offset), ``pan`` a target-shift
    phrase, ``damping`` True for the standard 0.05 inertia settle
    or a float factor in (0, 1).
    """
    if dolly is not None and zoom is not None:
        raise ValueError(
            "declare dolly OR zoom, not both — dolly moves the camera "
            "(perspective deepens), zoom changes focal length "
            "(perspective stays); mixing them reads as neither")
    spec: dict = {
        "focal_mm": focal_mm,
        "fov_deg": round(focal_to_vfov(focal_mm), 1),
        "hfov_deg": round(focal_to_hfov(focal_mm), 1),
        "orbit_deg": float(orbit_deg),
        "tilt_deg": float(tilt_deg),
    }
    if dolly is not None:
        if float(dolly["from_m"]) == float(dolly["to_m"]):
            raise ValueError(
                "dolly from_m == to_m is no move at all — "
                "omit dolly for a static camera")
        spec["dolly"] = {"from_m": float(dolly["from_m"]),
                         "to_m": float(dolly["to_m"])}
    if zoom is not None:
        spec["zoom"] = {"from_x": float(zoom["from_x"]),
                        "to_x": float(zoom["to_x"])}
    if pan:
        spec["pan"] = str(pan)
    if damping:
        factor = DAMPING_FACTOR_DEFAULT if damping is True else float(damping)
        if not 0 < factor < 1:
            raise ValueError(
                f"damping factor must be in (0, 1), got {factor}")
        spec["damping"] = factor
    return spec


def camera_spec_text(spec: dict) -> str:
    """The parameterized lens/camera sentence for prompt text."""
    focal = spec.get("focal_mm")
    fov = spec.get("fov_deg")
    parts = []
    if focal:
        parts.append(f"{focal:g}mm lens ({fov:g}° vertical field of view)"
                     if fov else f"{focal:g}mm lens")
    dolly = spec.get("dolly")
    if isinstance(dolly, dict):
        direction = ("dollies in" if dolly["to_m"] < dolly["from_m"]
                     else "dollies out")
        parts.append(
            f"camera {direction} from {dolly['from_m']:g}m to "
            f"{dolly['to_m']:g}m — a physical move, perspective deepens "
            "as it travels (not a zoom)")
    zoom = spec.get("zoom")
    if isinstance(zoom, dict):
        direction = ("zooms in" if zoom["to_x"] > zoom["from_x"]
                     else "zooms out")
        parts.append(
            f"lens {direction} {zoom['from_x']:g}x to {zoom['to_x']:g}x "
            "— focal length changes, camera position and perspective "
            "stay put (not a dolly)")
    orbit = float(spec.get("orbit_deg") or 0)
    if orbit:
        parts.append(f"orbits {abs(orbit):g}° around the subject")
    tilt = float(spec.get("tilt_deg") or 0)
    if tilt:
        parts.append(f"tilts {abs(tilt):g}° {'down' if tilt > 0 else 'up'}")
    if spec.get("pan"):
        parts.append(f"pans {spec['pan']}")
    if spec.get("damping"):
        parts.append(
            f"movement settles with inertia damping "
            f"(factor {spec['damping']:g}) — eases to rest, never "
            "stops dead")
    if not parts:
        return "locked camera, no move"
    return "; ".join(parts)


_PUSH_RE = re.compile(
    r"push[- ]?in|dolly[- ]?in|zoom[- ]?in|pushes in|moves closer|"
    r"推近|推进|推镜|拉近", re.I)
_PULL_RE = re.compile(
    r"pull[- ]?back|dolly[- ]?out|zoom[- ]?out|pulls back|"
    r"拉远|拉开|退远", re.I)


def _cam_warn(rule: str, message: str, fix: str) -> dict:
    return {"level": "warning", "rule": rule, "message": message,
            "fix": fix}


def lint_camera(spec: dict) -> list[dict]:
    """Camera-spec lint (warnings only, camera.* family).

    Accepts a camera spec dict (from build_camera_spec) optionally
    carrying shot context: ``move``/``camera_move`` (move name) or
    ``text``/``camera_text`` (prompt wording). Rules:
    push/pull language without a dolly-or-zoom declaration; tilt
    near the ±90° pole (frame flip risk — the OrbitControls phi
    clamp lesson); focal/fov mismatch; dolly and zoom both
    declared. Specs without push language or tilt stay clean."""
    findings: list[dict] = []
    if not isinstance(spec, dict):
        return [_cam_warn("camera.spec", "camera spec is not a dict",
                          "pass a spec from build_camera_spec()")]
    cam = spec.get("camera_spec") if isinstance(
        spec.get("camera_spec"), dict) else spec
    text = " ".join(str(spec.get(k, "")) for k in
                    ("move", "camera_move", "text", "camera_text",
                     "camera_motion"))
    move_name = ALIASES.get(
        str(spec.get("move") or spec.get("camera_move") or ""),
        str(spec.get("move") or spec.get("camera_move") or ""))
    push_family = move_name in ("slow_push", "crash_push")
    pull_family = move_name in ("slow_pull", "fast_pull_rise")
    vertigo = move_name == "dolly_zoom"
    has_dolly = isinstance(cam.get("dolly"), dict)
    has_zoom = isinstance(cam.get("zoom"), dict)
    if has_dolly and has_zoom and not vertigo:
        findings.append(_cam_warn(
            "camera.dolly-zoom-both",
            "spec declares both dolly and zoom — the two read "
            "completely differently (dolly deepens perspective, "
            "zoom does not); a shot doing both at once is a "
            "vertigo move and must be named as one",
            "keep one: dolly {from_m,to_m} for a physical move, "
            "zoom {from_x,to_x} for a focal change"))
    if (push_family or _PUSH_RE.search(text)) and not (has_dolly or has_zoom):
        findings.append(_cam_warn(
            "camera.push-undeclared",
            "push-in language without a dolly/zoom declaration — "
            "'push in' hides two different shots: dolly (camera "
            "moves, perspective deepens) vs zoom (focal length "
            "changes, perspective flat)",
            "declare dolly {from_m,to_m} or zoom {from_x,to_x} "
            "in the camera spec"))
    if (pull_family or _PULL_RE.search(text)) and not (has_dolly or has_zoom):
        findings.append(_cam_warn(
            "camera.push-undeclared",
            "pull-back language without a dolly/zoom declaration — "
            "declare whether the camera retreats (dolly out) or "
            "the lens widens (zoom out)",
            "declare dolly {from_m,to_m} or zoom {from_x,to_x} "
            "in the camera spec"))
    tilt = cam.get("tilt_deg")
    if isinstance(tilt, (int, float)) and not isinstance(tilt, bool) \
            and abs(tilt) >= TILT_POLE_WARN_DEG:
        findings.append(_cam_warn(
            "camera.tilt-pole",
            f"tilt {tilt:g}° sits near the ±90° pole — at the "
            "pole the frame's up direction flips and an orbit "
            "reads as a roll (the polar clamp lesson)",
            "keep |tilt| under 80°, or name the flip as a "
            "deliberate roll move"))
    focal, fov = cam.get("focal_mm"), cam.get("fov_deg")
    if isinstance(focal, (int, float)) and isinstance(fov, (int, float)) \
            and focal > 0:
        expected = focal_to_vfov(focal)
        if abs(expected - fov) > 1.5:
            findings.append(_cam_warn(
                "camera.focal-fov-mismatch",
                f"{focal:g}mm is {expected:.1f}° vertical FOV on "
                f"full frame, not {fov:g}° — the spec contradicts "
                "itself (check vertical vs horizontal FOV)",
                f"use fov_deg {expected:.1f} for {focal:g}mm, or "
                f"focal {vfov_to_focal(fov):.0f}mm for {fov:g}°"))
    return findings


def camera_table_text() -> str:
    """Human-readable focal band table for the CLI."""
    lines = ["focal bands (full-frame 36x24mm; fov = vertical, "
             "three.js convention, filmGauge=35):"]
    for band in FOCAL_BANDS:
        lines.append(
            f"  {band['focal_mm']:>3}mm  vfov {band['fov_deg']:>5}°  "
            f"hfov {band['hfov_deg']:>5}°  {band['feel']}")
    lines.append(
        "dolly moves the camera (perspective changes); zoom "
        "changes focal length (perspective stays) — declare one. "
        "Damping 0.05 settles movement with inertia.")
    return "\n".join(lines)


def _load() -> dict:
    return json.loads(
        (_MOVES_DIR / "camera_moves.json").read_text(encoding="utf-8"))


_DATA = _load()
MOVES: dict[str, dict] = {m["name"]: m for m in _DATA["moves"]}
ALIASES: dict[str, str] = dict(_DATA["move_aliases"])
LIGHTING: dict[str, dict] = {x["name"]: x for x in _DATA["lighting"]}
EMOTIONS: dict[str, dict] = {x["name"]: x for x in _DATA["emotions"]}
COMPOSITIONS: dict[str, dict] = {x["name"]: x for x in _DATA["compositions"]}
CATEGORIES = ("basic", "orbit_follow", "impact_transition", "focus_pov")


def resolve_move(name: str) -> dict:
    """Look up a move by canonical name or alias (core beat names
    like ``dolly-in`` and Chinese names resolve too)."""
    key = ALIASES.get(name, name)
    try:
        return MOVES[key]
    except KeyError:
        raise ValueError(
            f"unknown camera move {name!r}; known: {sorted(MOVES)} "
            f"(aliases: {sorted(ALIASES)})") from None


def list_moves(category: str | None = None,
               genre: str | None = None) -> list[dict]:
    out = []
    for move in MOVES.values():
        if category is not None and move["category"] != category:
            continue
        if genre is not None and genre not in move["genres"]:
            continue
        out.append(move)
    return out


def move_phrase(name: str, lang: str = "en") -> str:
    """The prompt sentence for a move (concrete camera action, no
    adjectives the model cannot shoot)."""
    move = resolve_move(name)
    return move["prompt_zh"] if lang == "zh" else move["prompt_en"]


def suggest_moves(genre: str, emotion: str | None = None,
                  limit: int = 5) -> list[dict]:
    """Moves suited to a genre, emotion-guidance moves first."""
    picks = list_moves(genre=genre)
    if emotion is not None:
        guide = get_emotion(emotion)["move_guidance"]

        def rank(move: dict) -> tuple:
            pos = guide.find(move["name"])
            return (pos < 0, pos if pos >= 0 else 0, move["name"])

        picks.sort(key=rank)
    return picks[:limit]


def get_lighting(name: str) -> dict:
    try:
        return LIGHTING[name]
    except KeyError:
        raise ValueError(
            f"unknown lighting setup {name!r}; known: {sorted(LIGHTING)}"
        ) from None


def get_emotion(name: str) -> dict:
    try:
        return EMOTIONS[name]
    except KeyError:
        raise ValueError(
            f"unknown emotion {name!r}; known: {sorted(EMOTIONS)}") from None


def get_composition(name: str) -> dict:
    try:
        return COMPOSITIONS[name]
    except KeyError:
        raise ValueError(
            f"unknown composition {name!r}; known: {sorted(COMPOSITIONS)}"
        ) from None


def _heading_of(shot) -> tuple[dict | None, int | None, int]:
    """(move, heading_deg, pitch_deg) for a shot dict or move name."""
    if isinstance(shot, str):
        move = resolve_move(shot)
        return move, move["heading_deg"], move["pitch_deg"]
    name = (shot.get("camera_move") or shot.get("move")
            or (shot.get("move_spec") or {}).get("move") or "")
    if not name:
        return None, None, 0
    try:
        move = resolve_move(name)
    except ValueError:
        return None, None, 0
    return move, move["heading_deg"], move["pitch_deg"]


def _stopped(shot, move: dict | None) -> bool:
    """True when the shot ends at rest, resetting motion inertia:
    a no-travel move, or a move_spec whose speed stops dead."""
    if move is not None and move["heading_deg"] is None:
        return True
    if isinstance(shot, dict):
        speed = str((shot.get("move_spec") or {}).get("speed", "")).lower()
        if any(w in speed for w in ("zero", "stops dead", "easing to still",
                                    "micro drift")):
            return True
        if shot.get("transition_in", {}).get("type") in ("dissolve",):
            return True
    return False


def heading_delta(a, b) -> int | None:
    """Motion-heading change between two consecutive shots/moves, in
    degrees (max of azimuth and pitch change). None when either side
    has no travel heading (inertia does not apply)."""
    ma, ha, pa = _heading_of(a)
    mb, hb, pb = _heading_of(b)
    if ha is None or hb is None:
        return None
    az = abs(ha - hb) % 360
    az = min(az, 360 - az)
    return max(az, abs(pa - pb))


def seam_warnings(board_or_shots) -> list[dict]:
    """Motion-continuity warnings for consecutive shots.

    Accepts a board dict (``shots`` list) or a plain list of shot
    dicts / move names. A seam warns when the heading change exceeds
    30 degrees and neither side resets inertia (transition device,
    stopped frame, dissolve). Reversals (>=150 degrees) are flagged
    harder: they need an occlusion pass or a whip, never a hard cut.
    """
    shots = (board_or_shots.get("shots", [])
             if isinstance(board_or_shots, dict) else list(board_or_shots))
    warnings: list[dict] = []
    for i in range(1, len(shots)):
        prev, cur = shots[i - 1], shots[i]
        mp, _, _ = _heading_of(prev)
        mc, _, _ = _heading_of(cur)
        if mp is None or mc is None:
            continue
        if mp["transition"] or mc["transition"]:
            continue
        if _stopped(prev, mp) or _stopped(cur, mc):
            continue
        delta = heading_delta(prev, cur)
        if delta is None or delta <= SEAM_LIMIT_DEG:
            continue
        reversal = delta >= 150
        warnings.append({
            "seam": f"{i}->{i + 1}",
            "from_move": mp["name"],
            "to_move": mc["name"],
            "delta_deg": delta,
            "severity": "reversal" if reversal else "break",
            "advice": (
                "direction reversal across a hard cut reads as a jump — "
                "bridge it with an occlusion pass or whip pan, or let "
                "the previous move settle to a stop first"
                if reversal else
                "heading change over 30 degrees breaks motion inertia — "
                "continue the previous heading, or reset with a "
                "transition device (occlusion, whip, through-door)"),
        })
    return warnings


def moves_report(category: str | None = None,
                 genre: str | None = None) -> str:
    lines = ["Camera moves (one main move per segment; headings are "
             "subject-relative travel at segment end):"]
    for move in list_moves(category, genre):
        head = ("still" if move["heading_deg"] is None
                else f"{move['heading_deg']}deg")
        lines.append(f"  {move['name']:<18} {move['category']:<18} "
                     f"{head:<7} {move['speed']:<7} {move['does']}")
    return "\n".join(lines)
