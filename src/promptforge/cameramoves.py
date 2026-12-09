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
from pathlib import Path

_MOVES_DIR = Path(__file__).parent / "data" / "moves"

SEAM_LIMIT_DEG = 30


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
