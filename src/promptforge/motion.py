"""Motion catalog layer (v2.0): pick packaging shots from a catalog.

Method note: the catalog-and-match structure — a script/storyboard
comes in, shots are chosen from a template catalog instead of being
invented per film, and one visual "look" is held across the whole
film — follows the catalog-matching method studied from Yihui's
Motion Skill write-up (2026-12-09; see
promptforge-research/yihui-study-2026-12-09.md). The structure is
what we learned; every template, keyword set, look preset and
scoring rule below is original PromptForge work, written against
our own beats and genres. No third-party template content ships.

What this layer does:

- ``data/motion/templates.json`` — 24 packaging-shot templates in
  six categories (hook-title, data-chart, chapter-card, product-ui,
  steps-proof, end-cta). Each template declares the beats it fits,
  keyword hints (English + Chinese), a duration window, the fields
  a production must fill, and which looks it supports.
- ``data/motion/looks.json`` — 13 look presets (palette, type voice,
  motion feel). A look is a whole-film contract: every matched shot
  carries the same look, so packaging never drifts mid-film. Six
  v2.3 presets (line-boil, isometric-2-5d, hud-cyber, collage,
  grid-bauhaus, variety-caption) also carry a ``style_card``:
  the four-segment card (output spec / technique / creative seed /
  signature) after mg-styles-15's template structure (MIT), with
  params / motif motion / signature transition / weakness after
  huashu-art-motion's recipe cards (MIT) — structures studied,
  every card written from scratch.
- :func:`match_motion` scores every template against every shot
  (beat fit, keyword hits, genre affinity, duration fit, position
  rules, look compatibility) and emits a match table: shot ->
  template -> look -> reason. A shot with no template clearing the
  score floor gets its category fallback template, flagged
  ``fallback: true`` — never a silent invention.
- :func:`validate_motion_match` re-checks a match table (template
  exists, look consistent across the film, required fields present,
  every shot covered). The dry run consumes it as the ``motion.*``
  rule group: any error blocks generation, same semantics as the
  rest of the battery.

Everything is local and deterministic: no network, no environment
reads, no subprocess. Data loading is strict, mirroring the
casebook: a malformed catalog raises at import time instead of
degrading a match quietly.

Motion design layer (v2.1): quantified timing for how things move
— four personality archetypes, an easing/spring table, an
emotion-to-motion map, and a Disney-principles lint with numeric
budgets (stagger, overshoot, secondary motion, anticipation,
follow-through, the 1/3 rule, exit ratios). The parameter system
follows the motion-design skill by LottieFiles (MIT; studied
2026-12-09), with the dual-clock rule from hairline (MIT, Lucas
Marques) and the standard bezier / no-bounce spring from
Remotion's published guidance. Storyboards carry a per-shot
motion spec and a quantified motion sentence in every prompt, so
generated movement has timing, not just direction. Pure data and
pure functions; still no network, no environment reads.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .core import GENRES

_MOTION_DIR = Path(__file__).parent / "data" / "motion"

CATEGORIES = ("hook-title", "data-chart", "chapter-card",
              "product-ui", "steps-proof", "end-cta")

_TEMPLATE_FIELDS = ("id", "category", "title", "description",
                    "duration_range", "beats", "genres", "keywords",
                    "looks", "required_fields", "motion", "aspect",
                    "fallback")
_LOOK_FIELDS = ("id", "name", "description", "palette",
                "typography", "motion_feel", "genres")

# A template must clear this score to count as a real match;
# below it the shot falls back to its category default. The floor
# sits above a bare beat fit (40): beat alone is a structural
# hint, not evidence the shot wants this packaging — a real match
# needs at least one content signal on top (keyword, genre,
# duration or position).
MATCH_FLOOR = 45

# Position rules: the first shot is packaging's hook slot, the last
# shot is its closing slot. Bonus points, not hard assignments —
# a first shot that is plainly a chart can still win a chart.
_POSITION_BONUS = 40


def _load_json(name: str) -> dict:
    path = _MOTION_DIR / name
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"motion catalog {name} unreadable: {exc}") \
            from exc


def _validate_looks(raw: object) -> dict[str, dict]:
    if not isinstance(raw, dict) or not isinstance(
            raw.get("looks"), list):
        raise ValueError("looks.json: expected {looks: [...]}")
    looks: dict[str, dict] = {}
    for entry in raw["looks"]:
        if not isinstance(entry, dict):
            raise ValueError("looks.json: look entry is not an object")
        for field in _LOOK_FIELDS:
            if field not in entry:
                raise ValueError(
                    f"looks.json: look missing field {field!r}")
        look_id = entry["id"]
        if look_id in looks:
            raise ValueError(f"looks.json: duplicate look id {look_id!r}")
        for genre in entry["genres"]:
            if genre not in GENRES:
                raise ValueError(
                    f"looks.json: look {look_id!r} names unknown "
                    f"genre {genre!r}")
        palette = entry["palette"]
        if not isinstance(palette, dict) or not all(
                k in palette for k in ("bg", "fg", "accent")):
            raise ValueError(
                f"looks.json: look {look_id!r} palette needs "
                f"bg/fg/accent")
        looks[look_id] = entry
    if len(looks) < 6:
        raise ValueError("looks.json: at least 6 looks are required")
    return looks


def _validate_templates(raw: object,
                        looks: dict[str, dict]) -> dict[str, dict]:
    if not isinstance(raw, dict) or not isinstance(
            raw.get("templates"), list):
        raise ValueError("templates.json: expected {templates: [...]}")
    templates: dict[str, dict] = {}
    fallbacks: dict[str, str] = {}
    for entry in raw["templates"]:
        if not isinstance(entry, dict):
            raise ValueError(
                "templates.json: template entry is not an object")
        for field in _TEMPLATE_FIELDS:
            if field not in entry:
                raise ValueError(
                    f"templates.json: template missing field "
                    f"{field!r}")
        tid = entry["id"]
        if tid in templates:
            raise ValueError(
                f"templates.json: duplicate template id {tid!r}")
        if entry["category"] not in CATEGORIES:
            raise ValueError(
                f"templates.json: template {tid!r} has unknown "
                f"category {entry['category']!r}")
        for genre in entry["genres"]:
            if genre not in GENRES:
                raise ValueError(
                    f"templates.json: template {tid!r} names "
                    f"unknown genre {genre!r}")
        supported = entry["looks"]
        if supported != "all":
            if not isinstance(supported, list) or not supported:
                raise ValueError(
                    f"templates.json: template {tid!r} looks must "
                    f"be 'all' or a non-empty list")
            for look_id in supported:
                if look_id not in looks:
                    raise ValueError(
                        f"templates.json: template {tid!r} names "
                        f"unknown look {look_id!r}")
        window = entry["duration_range"]
        if (not isinstance(window, list) or len(window) != 2
                or not all(isinstance(x, (int, float))
                           and not isinstance(x, bool) for x in window)
                or window[0] <= 0 or window[1] < window[0]):
            raise ValueError(
                f"templates.json: template {tid!r} duration_range "
                f"must be [min, max] with 0 < min <= max")
        if entry["fallback"]:
            cat = entry["category"]
            if cat in fallbacks:
                raise ValueError(
                    f"templates.json: category {cat!r} has two "
                    f"fallback templates")
            fallbacks[cat] = tid
        templates[tid] = entry
    for cat in CATEGORIES:
        if cat not in fallbacks:
            raise ValueError(
                f"templates.json: category {cat!r} has no fallback "
                f"template")
    return templates


LOOKS: dict[str, dict] = _validate_looks(_load_json("looks.json"))
TEMPLATES: dict[str, dict] = _validate_templates(
    _load_json("templates.json"), LOOKS)
FALLBACKS: dict[str, str] = {
    t["category"]: tid for tid, t in TEMPLATES.items() if t["fallback"]}


def list_looks() -> list[dict]:
    """All look presets, id-sorted for stable output."""
    return [LOOKS[k] for k in sorted(LOOKS)]


def list_templates(category: str | None = None) -> list[dict]:
    """Catalog templates, optionally one category, id-sorted."""
    out = [TEMPLATES[k] for k in sorted(TEMPLATES)]
    if category is not None:
        out = [t for t in out if t["category"] == category]
    return out


def _supports_look(template: dict, look_id: str) -> bool:
    return template["looks"] == "all" or look_id in template["looks"]


def choose_look(board: dict, requested: str | None = None) -> tuple[str, str]:
    """Pick the film's one look. Returns (look_id, reason).

    An explicit ``requested`` look wins and must exist. Otherwise
    the board's genre votes: looks naming the genre score, ties
    break by look id so the choice is deterministic. A board with
    no genre affinity lands on ``ember-dark`` (the house default).
    """
    if requested is not None:
        if requested not in LOOKS:
            raise ValueError(
                f"unknown look {requested!r}; expected one of "
                f"{sorted(LOOKS)}")
        return requested, f"look pinned by --look {requested}"
    genre = board.get("genre") if isinstance(board, dict) else None
    # Start at the house default with score 0 so a no-affinity
    # board keeps ember-dark instead of drifting to whichever
    # look sorts first alphabetically.
    best_id, best_score = "ember-dark", 0
    for look_id in sorted(LOOKS):
        score = 10 if genre in LOOKS[look_id]["genres"] else 0
        if score > best_score:
            best_id, best_score = look_id, score
    if best_score > 0:
        return best_id, f"genre {genre!r} affinity"
    return best_id, "no genre affinity — house default ember-dark"


def _shot_text(shot: dict) -> str:
    parts = []
    for key in ("visual_prompt", "voiceover_en", "note", "beat",
                "beat_role", "verb_task", "camera"):
        value = shot.get(key)
        if isinstance(value, str):
            parts.append(value)
    return " ".join(parts).lower()


def _keyword_hit(keyword: str, text: str) -> bool:
    """Keyword presence in shot text. Pure-ASCII word keywords
    match on word boundaries ('to' must not fire inside
    'storyboard'); CJK and symbol keywords match as substrings."""
    kw = keyword.lower()
    if kw.isascii() and kw.replace(" ", "").isalpha():
        return re.search(rf"\b{re.escape(kw)}\b", text) is not None
    return kw in text


def _score_template(template: dict, shot: dict, *, genre: str,
                    look_id: str, is_first: bool,
                    is_last: bool) -> tuple[int, list[str]]:
    score = 0
    reasons: list[str] = []
    beat = shot.get("beat")
    if beat in template["beats"]:
        score += 40
        reasons.append(f"beat {beat} fits")
    text = _shot_text(shot)
    hits = [kw for kw in template["keywords"]
            if _keyword_hit(kw, text)]
    if hits:
        gained = min(36, 12 * len(hits))
        score += gained
        reasons.append(
            f"keywords {', '.join(repr(h) for h in hits[:3])}")
    if genre in template["genres"]:
        score += 15
        reasons.append(f"genre {genre} affinity")
    seconds = shot.get("seconds")
    if isinstance(seconds, (int, float)) \
            and not isinstance(seconds, bool):
        low, high = template["duration_range"]
        if low <= seconds <= high:
            score += 10
            reasons.append(f"{seconds}s inside {low}-{high}s window")
        elif low - 1.5 <= seconds <= high + 1.5:
            score += 4
            reasons.append(f"{seconds}s near {low}-{high}s window")
    if is_first and template["category"] == "hook-title":
        score += _POSITION_BONUS
        reasons.append("first shot is the hook slot")
    if is_last and template["category"] == "end-cta":
        score += _POSITION_BONUS
        reasons.append("last shot is the closing slot")
    if shot.get("is_insert") and template["category"] in (
            "product-ui", "steps-proof"):
        score += 10
        reasons.append("insert shot suits a packaging card")
    if not _supports_look(template, look_id):
        score -= 30
        reasons.append(f"does not support look {look_id} (-30)")
    return score, reasons


def _fallback_category(shot: dict, *, is_first: bool,
                       is_last: bool) -> str:
    """Where a shot with no real match lands. Position first, then
    the shot's own hints, then the neutral steps-proof card."""
    if is_first:
        return "hook-title"
    if is_last:
        return "end-cta"
    text = _shot_text(shot)
    hints = (
        ("data-chart", ("chart", "data", "%", "数据", "对比")),
        ("product-ui", ("app", "screen", "界面", "点击", "button")),
        ("chapter-card", ("part", "chapter", "第", "next", "接下来")),
    )
    for category, words in hints:
        if any(_keyword_hit(w, text) for w in words):
            return category
    return "steps-proof"


def match_motion(board: dict, look: str | None = None) -> dict:
    """Match every shot of ``board`` to a motion template.

    Returns the match table ``{version, look, look_reason,
    matches, summary}``. Each match carries shot index, beat,
    template id, category, the film's one look, score, a
    human-readable reason, the template's required production
    fields, and ``fallback: true`` when no template cleared
    :data:`MATCH_FLOOR` and the category default was used.

    Raises ``ValueError`` for a board without shots or an unknown
    requested look. The board is read, never mutated.
    """
    if not isinstance(board, dict):
        raise ValueError("board must be a storyboard dict")
    shots = board.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError("board['shots'] is missing or empty — "
                         "nothing to match")
    look_id, look_reason = choose_look(board, look)
    genre = board.get("genre") or ""
    matches: list[dict] = []
    for pos, shot in enumerate(shots, 1):
        if not isinstance(shot, dict):
            raise ValueError(f"shot {pos} is not an object")
        idx = shot.get("index")
        num = idx if isinstance(idx, int) \
            and not isinstance(idx, bool) else pos
        is_first = pos == 1
        is_last = pos == len(shots)
        scored = []
        for tid in sorted(TEMPLATES):
            template = TEMPLATES[tid]
            score, reasons = _score_template(
                template, shot, genre=genre, look_id=look_id,
                is_first=is_first, is_last=is_last)
            scored.append((score, tid, reasons))
        scored.sort(key=lambda item: (-item[0], item[1]))
        best_score, best_id, best_reasons = scored[0]
        fallback = best_score < MATCH_FLOOR
        if fallback:
            category = _fallback_category(
                shot, is_first=is_first, is_last=is_last)
            best_id = FALLBACKS[category]
            reason = (f"no template cleared the {MATCH_FLOOR}-point "
                      f"floor (best {best_score}); category "
                      f"fallback {category}")
        else:
            reason = "; ".join(best_reasons) or "best catalog fit"
        template = TEMPLATES[best_id]
        matches.append({
            "shot": num,
            "beat": shot.get("beat", ""),
            "template_id": best_id,
            "category": template["category"],
            "look": look_id,
            "score": best_score,
            "fallback": fallback,
            "reason": reason,
            "required_fields": list(template["required_fields"]),
        })
    fallbacks = sum(1 for m in matches if m["fallback"])
    return {
        "version": 1,
        "look": look_id,
        "look_reason": look_reason,
        "matches": matches,
        "summary": {
            "shots": len(matches),
            "fallbacks": fallbacks,
            "categories_used": sorted(
                {m["category"] for m in matches}),
        },
    }


def validate_motion_match(table: object,
                          board: dict | None = None) -> list[dict]:
    """Re-check a match table. Returns dry-run-shaped findings
    (``{level, rule, shot, msg, fix}``); empty means clean.

    Checks: table shape; every template exists; one look across
    the whole film and it exists; the template supports that look;
    required match fields present; fallback entries flagged with a
    reason; and, when ``board`` is given, every board shot covered
    exactly once.
    """
    findings: list[dict] = []

    def add(level: str, rule: str, msg: str, *,
            shot: int | None = None, fix: str = "") -> None:
        findings.append({"level": level, "rule": rule, "shot": shot,
                         "msg": msg, "fix": fix})

    if not isinstance(table, dict):
        add("error", "motion.shape",
            f"motion match table must be an object, got "
            f"{type(table).__name__}",
            fix="produce the table with match_motion / motion match")
        return findings
    matches = table.get("matches")
    if not isinstance(matches, list) or not matches:
        add("error", "motion.shape",
            "motion match table carries no matches",
            fix="re-run motion match on the storyboard")
        return findings
    table_look = table.get("look")
    if table_look not in LOOKS:
        add("error", "motion.look",
            f"table look {table_look!r} is not a catalog look",
            fix=f"pick one of {sorted(LOOKS)}")
    seen_shots: set[int] = set()
    for pos, match in enumerate(matches, 1):
        if not isinstance(match, dict):
            add("error", "motion.shape",
                f"match {pos} is not an object",
                fix="make every match a dict")
            continue
        shot = match.get("shot")
        shot_no = shot if isinstance(shot, int) \
            and not isinstance(shot, bool) else None
        for field in ("template_id", "category", "look", "reason"):
            if not match.get(field):
                add("error", "motion.required",
                    f"match {pos}: required field {field!r} is "
                    f"missing or empty", shot=shot_no,
                    fix=f"fill match[{field!r}] — production reads "
                        f"it verbatim")
        tid = match.get("template_id")
        template = TEMPLATES.get(tid) if isinstance(tid, str) else None
        if tid and template is None:
            add("error", "motion.template",
                f"match {pos}: template {tid!r} is not in the "
                f"catalog", shot=shot_no,
                fix="use a catalog template id (motion list)")
            continue
        if template is not None:
            if match.get("category") != template["category"]:
                add("error", "motion.template",
                    f"match {pos}: category "
                    f"{match.get('category')!r} does not match "
                    f"template {tid!r} "
                    f"({template['category']!r})", shot=shot_no,
                    fix="copy the category from the catalog entry")
            missing = [f for f in template["required_fields"]
                       if f not in (match.get("required_fields")
                                    or [])]
            if missing:
                add("error", "motion.required",
                    f"match {pos}: template {tid!r} requires "
                    f"fields {missing} the match does not carry",
                    shot=shot_no,
                    fix="carry the template's required_fields so "
                        "production knows what to fill")
        match_look = match.get("look")
        if match_look != table_look:
            add("error", "motion.look",
                f"match {pos}: look {match_look!r} breaks the "
                f"film look {table_look!r} — packaging must not "
                f"drift mid-film", shot=shot_no,
                fix="re-match with one look for the whole film")
        elif template is not None and isinstance(match_look, str) \
                and not _supports_look(template, match_look):
            add("error", "motion.look",
                f"match {pos}: template {tid!r} does not support "
                f"look {match_look!r}", shot=shot_no,
                fix="pick a template that supports the film look, "
                    "or change the film look")
        if match.get("fallback") and not str(
                match.get("reason", "")).strip():
            add("error", "motion.fallback",
                f"match {pos}: fallback match carries no reason",
                shot=shot_no,
                fix="state why the fallback was used")
        if shot_no is not None:
            if shot_no in seen_shots:
                add("error", "motion.coverage",
                    f"shot {shot_no} is matched twice",
                    shot=shot_no,
                    fix="one match per shot")
            seen_shots.add(shot_no)
    if board is not None and isinstance(board.get("shots"), list):
        expected = set()
        for pos, shot in enumerate(board["shots"], 1):
            if isinstance(shot, dict):
                idx = shot.get("index")
                expected.add(idx if isinstance(idx, int)
                             and not isinstance(idx, bool) else pos)
        missing = sorted(expected - seen_shots)
        extra = sorted(seen_shots - expected)
        if missing:
            add("error", "motion.coverage",
                f"shots {missing} have no motion match",
                fix="re-run motion match on this board")
        if extra:
            add("error", "motion.coverage",
                f"matches name shots {extra} the board does not "
                f"have",
                fix="drop stale matches or re-run motion match")
    return findings


def format_match_table(table: dict) -> str:
    """Human-readable match table: one line per shot plus the
    verdict line a producer reads before filling fields."""
    lines = [
        f"motion match: look={table.get('look')} "
        f"({table.get('look_reason', '')}) — "
        f"{table.get('summary', {}).get('shots', 0)} shot(s), "
        f"{table.get('summary', {}).get('fallbacks', 0)} fallback(s)"
    ]
    for m in table.get("matches", []):
        flag = " [fallback]" if m.get("fallback") else ""
        lines.append(
            f"  shot {m.get('shot')} [{m.get('beat', '')}] -> "
            f"{m.get('template_id')} ({m.get('category')}) "
            f"score {m.get('score')}{flag}")
        lines.append(f"    why: {m.get('reason', '')}")
        lines.append(
            f"    fill: {', '.join(m.get('required_fields') or [])}")
    return "\n".join(lines)


# ------------------------------------------------------------------
# Motion design layer (v2.1): quantified timing.
#
# Parameter system after LottieFiles' motion-design skill (MIT),
# studied 2026-12-09; dual-clock after hairline (MIT); standard
# bezier and damping-200 no-bounce spring after Remotion's
# published guidance. Values are copied exactly; the tables are
# the contract the lint enforces and the prompt text carries.
# ------------------------------------------------------------------

PERSONALITIES: dict[str, dict] = {
    "playful": {
        "duration_ms": (150, 300),
        "easing": "ease-out-back",
        "overshoot_pct": (10, 20),
        "feel": "bouncy, friendly, arcs up",
    },
    "premium": {
        "duration_ms": (350, 600),
        "easing": "gentle-float",
        "overshoot_pct": (0, 0),
        "feel": "calm, expensive, long arcs, never overshoots",
    },
    "corporate": {
        "duration_ms": (200, 400),
        "easing": "md3-standard",
        "overshoot_pct": (0, 3),
        "feel": "precise, restrained, short arcs",
    },
    "energetic": {
        "duration_ms": (100, 250),
        "easing": "ease-out-expo",
        "overshoot_pct": (15, 30),
        "feel": "fast, punchy, radial bursts",
    },
}

# Brand motion constants: one signature easing carries ~80% of a
# film's animation, three duration bands (quick/standard/slow),
# one entrance style. apply_personality stamps all three.
BRAND_CONSTANTS = {
    "signature_easing_share_pct": 80,
    "duration_bands": ("quick", "standard", "slow"),
    "entrance_styles": 1,
}

EASINGS: dict[str, dict] = {
    "md3-standard": {"bezier": (0.2, 0, 0, 1), "family": "ease-in-out"},
    "md3-emphasized": {"bezier": (0.05, 0.7, 0.1, 1), "family": "ease-out"},
    "md3-accelerate": {"bezier": (0.3, 0, 1, 1), "family": "ease-in"},
    "md3-decelerate": {"bezier": (0, 0, 0, 1), "family": "ease-out"},
    "apple-hig": {"bezier": (0.25, 0.1, 0.25, 1), "family": "ease-in-out"},
    "snappy-ui": {"bezier": (0.2, 0, 0, 1), "family": "ease-in-out"},
    "gentle-float": {"bezier": (0.4, 0, 0.2, 1), "family": "ease-in-out"},
    "bounce-settle": {"bezier": (0.175, 0.885, 0.32, 1.275),
                      "family": "ease-out"},
    "elastic-snap": {"bezier": (0.68, -0.55, 0.265, 1.55),
                     "family": "ease-out"},
    "remotion-standard": {"bezier": (0.16, 1, 0.3, 1), "family": "ease-out"},
    "ease-out-back": {"bezier": (0.34, 1.56, 0.64, 1), "family": "ease-out"},
    "ease-out-expo": {"bezier": (0.16, 1, 0.3, 1), "family": "ease-out"},
    "hairline-discrete": {"bezier": (0.32, 0.72, 0, 1), "family": "ease-out"},
    "sine": {"bezier": None, "family": "sine"},
    "linear": {"bezier": (0, 0, 1, 1), "family": "linear"},
}

# Direction rules: which easing family a movement role takes.
# Linear is legal only for rotation, progress bars and timers —
# never for spatial movement.
DIRECTION_RULES = {
    "enter": "ease-out",
    "exit": "ease-in",
    "on_screen": "ease-in-out",
    "loop": "sine",
    "linear_allowed": ("rotation", "progress", "timer"),
}

SPRINGS: dict[str, dict] = {
    "very-stiff": {"stiffness": (400, None), "damping": (25, 30)},
    "standard": {"stiffness": (250, 350), "damping": (18, 24)},
    "bouncy": {"stiffness": (150, 250), "damping": (10, 15)},
    "very-bouncy": {"stiffness": (100, 200), "damping": (5, 10)},
    "gentle": {"stiffness": (100, 150), "damping": (20, 25)},
    "apple": {"stiffness": (300, 300), "damping": (20, 20)},
    "hairline-pointer": {"stiffness": (100, 100), "damping": (18, 18),
                         "mass": 1},
    "remotion-no-bounce": {"stiffness": (None, None), "damping": (200, 200)},
}

EMOTIONS: dict[str, dict] = {
    "joy": {"path": "arc up", "easing": "ease-out-back",
            "duration_ms": (200, 400)},
    "calm": {"path": "gentle sine drift", "easing": "sine",
             "duration_ms": (500, 1000)},
    "urgency": {"path": "straight line", "easing": "md3-decelerate",
                "duration_ms": (100, 200)},
    "sadness": {"path": "drooping curve", "easing": "gentle-float",
                "duration_ms": (600, 1200)},
    "surprise": {"path": "radial burst", "easing": "ease-out-expo",
                 "duration_ms": (150, 300)},
    "elegance": {"path": "long arc", "easing": "gentle-float",
                 "duration_ms": (400, 700)},
    "playfulness": {"path": "irregular arc", "easing": "ease-out-back",
                    "duration_ms": (200, 350)},
}

# Element duration table (ms) and distance scaling.
ELEMENT_DURATIONS_MS = {
    "tooltip": (80, 120), "button": (120, 180), "icon": (150, 250),
    "card": (200, 350), "modal": (300, 400), "page": (400, 600),
    "dramatic_reveal": (600, 1200), "ambient": (2000, 20000),
}
DISTANCE_SCALE = {50: 0.8, 100: 1.0, 200: 1.3, 300: 1.5, 400: 1.6}
EXIT_RATIO = (0.65, 0.75)  # exit takes 65-75% of entrance time

# Disney-principles quantified budgets.
OVERSHOOT_BUDGETS_PCT = {
    "success": (5, 10), "error": (0, 0), "feedback": (2, 5),
    "celebration": (15, 25), "premium": (0, 0),
}
STAGGER_BUDGETS_MS = {
    "micro": {"step": (20, 40), "total_max": 200},
    "standard": {"step": (50, 100), "total_max": 400},
    "dramatic": {"step": (100, 200), "total_max": 600},
    "wave": {"step": (30, 60), "total_max": 500},
}
STAGGER_TOTAL_MAX_MS = 500
SECONDARY_MOTION = {"ratio_pct": (30, 50), "delay_ms": (50, 100)}
ANTICIPATION = {"ms": (100, 200), "ratio_pct": (10, 20)}
FOLLOW_THROUGH_DELAY_MS = (50, 150)
THIRD_RULE = 1 / 3
SQUASH = (1.2, 0.8)
STRETCH = (0.85, 1.15)
MATERIAL_MULTIPLIERS = {
    "rigid": {"duration": 1.2, "overshoot_pct": (0, 0)},
    "rubber": {"duration": 0.8, "overshoot_pct": (15, 25)},
    "liquid": {"duration": 1.5, "overshoot_pct": (5, 5)},
    "paper": {"duration": 1.0, "overshoot_pct": (3, 5)},
    "gas": {"duration": 2.0, "overshoot_pct": (0, 0)},
    "glass": {"duration": 0.9, "overshoot_pct": (0, 0)},
}
# Dual clock (hairline): discrete changes take a 700 ms ease-out,
# continuous pointer-following takes a spring; never linear.
DUAL_CLOCK = {"discrete_ms": 700, "discrete_easing": "hairline-discrete",
              "continuous_spring": "hairline-pointer"}

GENRE_PERSONALITY = {
    "comedy": "playful", "kids": "playful", "pets": "playful",
    "dance": "playful",
    "product": "premium", "beauty": "premium", "romance": "premium",
    "healing": "premium", "home": "premium", "food": "premium",
    "travel": "premium",
    "tech": "corporate", "knowledge": "corporate",
    "education": "corporate", "workplace": "corporate",
    "documentary": "corporate", "history": "corporate",
    "mystery": "corporate", "noir": "corporate", "drama": "corporate",
    "nature": "corporate", "asmr": "corporate",
    "gaming": "energetic", "sports": "energetic",
    "fitness": "energetic", "cars": "energetic", "music": "energetic",
    "epic": "energetic", "wuxia": "energetic", "scifi": "energetic",
    "cyberpunk": "energetic", "horror": "energetic",
}

_BEAT_BANDS = {"Hook": "quick", "Payoff": "standard", "Button": "slow"}
_BEAT_OVERSHOOT_CONTEXT = {"Payoff": "celebration", "Button": "success"}


def personality(name: str) -> dict:
    """One personality archetype (duration band, signature easing,
    overshoot range). Raises ValueError on an unknown name."""
    key = str(name or "").strip().lower()
    if key not in PERSONALITIES:
        raise ValueError(
            f"unknown motion personality {name!r}; "
            f"expected one of {sorted(PERSONALITIES)}")
    return {"name": key, **PERSONALITIES[key]}


def list_personalities() -> list[dict]:
    return [personality(name) for name in PERSONALITIES]


def easing(name: str) -> dict:
    """One easing entry (cubic-bezier control points + family)."""
    key = str(name or "").strip().lower()
    if key not in EASINGS:
        raise ValueError(
            f"unknown easing {name!r}; expected one of {sorted(EASINGS)}")
    return {"name": key, **EASINGS[key]}


def spring(name: str) -> dict:
    """One spring preset (stiffness/damping ranges)."""
    key = str(name or "").strip().lower()
    if key not in SPRINGS:
        raise ValueError(
            f"unknown spring {name!r}; expected one of {sorted(SPRINGS)}")
    return {"name": key, **SPRINGS[key]}


def emotion_motion(emotion: str) -> dict:
    """Emotion -> motion mapping (path shape, easing, duration)."""
    key = str(emotion or "").strip().lower()
    if key not in EMOTIONS:
        raise ValueError(
            f"unknown emotion {emotion!r}; "
            f"expected one of {sorted(EMOTIONS)}")
    return {"emotion": key, **EMOTIONS[key]}


def personality_for_genre(genre: str | None) -> str:
    """Default motion personality for a storyboard genre."""
    return GENRE_PERSONALITY.get(str(genre or "").strip().lower(),
                                 "corporate")


def _band_ms(pers: dict, band: str) -> tuple[int, int]:
    lo, hi = pers["duration_ms"]
    mid = (lo + hi) // 2
    if band == "quick":
        return (lo, mid)
    if band == "slow":
        return (mid, hi)
    return (lo, hi)


def shot_motion_spec(personality_name: str, beat: str = "") -> dict:
    """Per-shot motion spec: personality + easing + duration band +
    overshoot budget + the quantified Disney defaults."""
    pers = personality(personality_name)
    band = _BEAT_BANDS.get(beat, "standard")
    context = _BEAT_OVERSHOOT_CONTEXT.get(beat, "feedback")
    # Overshoot is the personality range narrowed by the beat's
    # context budget; when they do not intersect (premium never
    # overshoots, even on a celebration beat) the personality wins.
    budget = OVERSHOOT_BUDGETS_PCT[context]
    olo = max(pers["overshoot_pct"][0], budget[0])
    ohi = min(pers["overshoot_pct"][1], budget[1])
    overshoot = [olo, ohi] if olo <= ohi else list(pers["overshoot_pct"])
    return {
        "personality": pers["name"],
        "easing": pers["easing"],
        "duration_band": band,
        "duration_ms": list(_band_ms(pers, band)),
        "overshoot_pct": overshoot,
        "overshoot_context": context,
        "secondary_motion": {
            "ratio_pct": list(SECONDARY_MOTION["ratio_pct"]),
            "delay_ms": list(SECONDARY_MOTION["delay_ms"]),
        },
        "anticipation": {
            "ms": list(ANTICIPATION["ms"]),
            "ratio_pct": list(ANTICIPATION["ratio_pct"]),
        },
        "follow_through_delay_ms": list(FOLLOW_THROUGH_DELAY_MS),
        "exit_ratio": list(EXIT_RATIO),
        "stagger_step_ms": list(STAGGER_BUDGETS_MS["wave"]["step"]),
        "stagger_budget_ms": STAGGER_TOTAL_MAX_MS,
    }


def motion_prompt_text(spec: dict) -> str:
    """The quantified motion sentence carried in prompt text."""
    lo, hi = spec["duration_ms"]
    olo, ohi = spec["overshoot_pct"]
    overshoot = (f"{olo}–{ohi}% overshoot" if ohi > olo
                 else f"{olo}% overshoot")
    return (
        f"Motion design: {spec['personality']} personality — "
        f"{spec['easing']} entrances ({lo}–{hi} ms), {overshoot}, "
        "secondary motion trailing 50–100 ms at 30–50% amplitude, "
        "anticipation 100–200 ms at 10–20% of the main move, exits "
        "at 65–75% of entrance time; no linear spatial movement.")


def apply_personality(board: dict, name: str | None = None) -> dict:
    """Return a copy of ``board`` with a motion personality applied:
    board-level summary plus a per-shot motion spec and the
    quantified motion sentence appended to each visual prompt
    (idempotent — a prompt already carrying the sentence is left
    alone). The input board is not mutated."""
    import copy as _copy

    out = _copy.deepcopy(board)
    pers = personality(name or personality_for_genre(out.get("genre")))
    out["motion_personality"] = {
        "name": pers["name"],
        "easing": pers["easing"],
        "duration_ms": list(pers["duration_ms"]),
        "overshoot_pct": list(pers["overshoot_pct"]),
        "brand_constants": dict(BRAND_CONSTANTS),
    }
    for shot in out.get("shots") or []:
        if not isinstance(shot, dict):
            continue
        spec = shot_motion_spec(pers["name"], str(shot.get("beat", "")))
        shot["motion_design"] = spec
        prompt = str(shot.get("visual_prompt", ""))
        if prompt:
            # Replace any motion sentence already carried (e.g. the
            # genre default from make_storyboard) so re-applying a
            # different personality re-times the prompt, not just
            # the spec.
            prompt = re.sub(
                r"\s*Motion design:.*?no linear spatial movement\.",
                "", prompt)
            shot["visual_prompt"] = prompt + " " + motion_prompt_text(spec)
    return out


# Director-rule constants (v2.3, okapi 18-repo round). Beat
# cadence and the transition-carry / never-dead-stopped rules
# follow cinetic's directing method (Leonxlnx/cinetic, MIT);
# the dead-stop rule also matches motionmaxxing's G2 dead-frame
# gate (Tejashmakwana/motionmaxxing, Apache-2.0). Rules are
# warnings only — they never change the 18-item QC count.
BEAT_GAP_MAX_S = 2.2
_BEAT_MARKER_RE = re.compile(
    r"\bbeat\s*\d|\bbeats?\b|节拍|卡点|\bthen\b|随后|接着|紧接着|"
    r"cut to|切到|→|->|;|；", re.I)
_DEAD_STOP_RE = re.compile(
    r"\bfreez(e|es|ing)\b|\bfrozen\b|static hold|dead[- ]stop|"
    r"dead hold|hold(s|ing)? (completely )?still|motionless|"
    r"completely still|fully still|静止|冻结|死持|定格不动|"
    r"完全静止|画面不动", re.I)
_TRANSITION_CARRY_RE = re.compile(
    r"becomes?|turns? into|morphs?|carried by|carries|"
    r"dives? into|opens? into|grows? into|expands? into|"
    r"变成|变为|化作|携带|钻进|展开成|长成|过渡为", re.I)


def _warn(rule: str, message: str, fix: str) -> dict:
    return {"level": "warning", "rule": rule, "message": message,
            "fix": fix}


def _in_range(value, bounds) -> bool:
    lo, hi = bounds
    return lo <= value <= hi


def lint_motion(spec: dict) -> list[dict]:
    """Disney-quantified motion lint over a motion spec dict.

    Only fields present are checked. Recognised fields: ``easing``
    (name), ``spatial`` (bool, default True), ``stagger_ms`` (list
    of per-element delays or a total), ``overshoot_pct`` +
    ``overshoot_context``, ``secondary_motion`` {ratio_pct,
    delay_ms}, ``anticipation`` {ms, ratio_pct},
    ``follow_through_delay_ms``, ``travel_fraction`` +
    ``keyframes`` (bool), ``simultaneous_fraction``, ``enter_ms`` +
    ``exit_ms``. Range values may be scalars or [lo, hi] pairs
    (a pair must sit inside the budget). Returns warning findings
    in the motion.* rule family; empty means clean.

    Director rules (v2.3, okapi 18-repo round) read optional
    shot-context fields when present: ``shot_seconds`` +
    ``beat_markers`` (list) or ``shot_text`` for the beat-gap
    rule (a new beat every 0.8–2.2 s — cinetic, MIT), hold text
    fields (``hold``/``entrance``/``exit``/``motion_note``) or a
    ``static_hold``/``freeze`` flag for the dead-stop rule
    (never fully still — cinetic, MIT; dead-frame gate G2 —
    motionmaxxing, Apache-2.0), and ``transition`` +
    ``transition_carry`` for the transition-carry rule (the
    watched object carries the cut — cinetic, MIT). Specs
    without these fields are untouched, so generated specs stay
    lint-clean."""
    findings: list[dict] = []
    if not isinstance(spec, dict):
        return [_warn("motion.spec", "motion spec is not a dict",
                      "pass a spec dict from shot_motion_spec()")]

    def check_pair(rule, label, value, bounds, fix):
        if isinstance(value, (list, tuple)) and len(value) == 2:
            ok = bounds[0] <= value[0] and value[1] <= bounds[1]
            shown = f"{value[0]}–{value[1]}"
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            ok = _in_range(value, bounds)
            shown = str(value)
        else:
            return
        if not ok:
            findings.append(_warn(
                rule, f"{label} {shown} outside budget "
                f"{bounds[0]}–{bounds[1]}", fix))

    easing_name = str(spec.get("easing", "")).strip().lower()
    spatial = spec.get("spatial", True)
    if easing_name == "linear" and spatial:
        findings.append(_warn(
            "motion.linear-spatial",
            "linear easing on spatial movement reads mechanical; "
            "linear is only for rotation, progress bars and timers",
            "enter ease-out, exit ease-in, on-screen ease-in-out, "
            "loops sine"))
    elif easing_name and easing_name not in EASINGS:
        findings.append(_warn(
            "motion.easing",
            f"easing {easing_name!r} is not in the easing table",
            f"use one of {sorted(EASINGS)}"))

    stagger = spec.get("stagger_ms")
    if isinstance(stagger, (list, tuple)):
        total = sum(v for v in stagger
                    if isinstance(v, (int, float))
                    and not isinstance(v, bool))
    elif isinstance(stagger, (int, float)) and not isinstance(stagger, bool):
        total = stagger
    else:
        total = None
    if total is not None and total > STAGGER_TOTAL_MAX_MS:
        findings.append(_warn(
            "motion.stagger-budget",
            f"stagger total {total} ms exceeds the "
            f"{STAGGER_TOTAL_MAX_MS} ms budget — the tail of the "
            "cascade arrives after attention has moved on",
            "shrink the step (micro 20–40 ms, standard 50–100 ms, "
            "wave 30–60 ms) or split the cascade"))

    context = str(spec.get("overshoot_context", "feedback")).lower()
    budget = OVERSHOOT_BUDGETS_PCT.get(context)
    pers_name = str(spec.get("personality", "")).strip().lower()
    if budget is not None and pers_name in PERSONALITIES:
        # A personality's own overshoot range governs film shots:
        # the effective budget is its intersection with the context
        # budget, or the personality range alone when the two do
        # not intersect (premium never overshoots, even to
        # celebrate; playful feedback still bounces 10–20%).
        prange = PERSONALITIES[pers_name]["overshoot_pct"]
        lo = max(prange[0], budget[0])
        hi = min(prange[1], budget[1])
        budget = (lo, hi) if lo <= hi else prange
    if budget is not None and "overshoot_pct" in spec:
        check_pair("motion.overshoot-budget",
                   f"overshoot ({context})", spec["overshoot_pct"],
                   budget,
                   f"keep {context} overshoot inside "
                   f"{budget[0]}–{budget[1]}%")

    secondary = spec.get("secondary_motion")
    if isinstance(secondary, dict):
        if "ratio_pct" in secondary:
            check_pair("motion.secondary", "secondary-motion amplitude",
                       secondary["ratio_pct"],
                       SECONDARY_MOTION["ratio_pct"],
                       "secondary motion runs at 30–50% of the main "
                       "move's amplitude")
        if "delay_ms" in secondary:
            check_pair("motion.secondary", "secondary-motion delay",
                       secondary["delay_ms"],
                       SECONDARY_MOTION["delay_ms"],
                       "trailing parts lag 50–100 ms behind the main "
                       "move and use a different easing")

    anticipation = spec.get("anticipation")
    if isinstance(anticipation, dict):
        if "ms" in anticipation:
            check_pair("motion.anticipation", "anticipation time",
                       anticipation["ms"], ANTICIPATION["ms"],
                       "a small reverse move 100–200 ms before the "
                       "main action")
        if "ratio_pct" in anticipation:
            check_pair("motion.anticipation", "anticipation amplitude",
                       anticipation["ratio_pct"],
                       ANTICIPATION["ratio_pct"],
                       "anticipation amplitude is 10–20% of the main "
                       "move")

    if "follow_through_delay_ms" in spec:
        check_pair("motion.follow-through", "follow-through delay",
                   spec["follow_through_delay_ms"],
                   FOLLOW_THROUGH_DELAY_MS,
                   "child parts trail 50–150 ms; trailing pieces "
                   "stop 100–200 ms apart")

    travel = spec.get("travel_fraction")
    if isinstance(travel, (int, float)) and not isinstance(travel, bool) \
            and travel > THIRD_RULE and not spec.get("keyframes"):
        findings.append(_warn(
            "motion.third-rule",
            f"single move travels {travel:.2f} of the frame width "
            "without keyframes — past the 1/3 rule it reads as a "
            "slide, not a move",
            "add keyframes or break the travel into beats under "
            "1/3 of the frame"))
    simultaneous = spec.get("simultaneous_fraction")
    if isinstance(simultaneous, (int, float)) \
            and not isinstance(simultaneous, bool) \
            and simultaneous > THIRD_RULE:
        findings.append(_warn(
            "motion.third-rule",
            f"{simultaneous:.2f} of elements move at once — past "
            "1/3 the eye loses the lead action",
            "stagger so at most 1/3 of elements move together"))

    enter, exit_ = spec.get("enter_ms"), spec.get("exit_ms")
    if isinstance(enter, (int, float)) and isinstance(exit_, (int, float)) \
            and enter > 0:
        ratio = exit_ / enter
        if not _in_range(ratio, EXIT_RATIO):
            findings.append(_warn(
                "motion.exit-ratio",
                f"exit/entrance ratio {ratio:.2f} outside "
                f"{EXIT_RATIO[0]}–{EXIT_RATIO[1]} — exits should "
                "take 65–75% of entrance time",
                "shorten the exit or lengthen the entrance so the "
                "ratio lands in 0.65–0.75"))

    # Director rules (v2.3). Beat gap: attention needs a new beat
    # every 0.8–2.2 s; a longer shot with no internal beat marker
    # is one held idea outstaying its welcome (cinetic, MIT).
    shot_seconds = spec.get("shot_seconds", spec.get("duration_s"))
    if isinstance(shot_seconds, (int, float)) \
            and not isinstance(shot_seconds, bool) \
            and shot_seconds > BEAT_GAP_MAX_S:
        markers = spec.get("beat_markers")
        has_markers = isinstance(markers, (list, tuple)) and bool(markers)
        if not has_markers:
            text = str(spec.get("shot_text", ""))
            has_markers = bool(_BEAT_MARKER_RE.search(text))
        if not has_markers:
            findings.append(_warn(
                "motion.beat-gap",
                f"shot runs {shot_seconds}s with no internal beat "
                f"marker — past {BEAT_GAP_MAX_S}s without a new "
                "beat the eye leaves (cinetic, MIT: a new beat "
                "every 0.8–2.2 s)",
                "split the shot, or add internal beats (a turn, a "
                "reveal, a camera beat) so no stretch exceeds "
                "2.2 s — 拆镜或加内部节拍"))

    # Dead stop: motion never fully stops — a frozen hold reads
    # as a paused video, not a held breath (cinetic, MIT;
    # dead-frame gate G2, motionmaxxing, Apache-2.0).
    dead = bool(spec.get("static_hold") or spec.get("freeze"))
    if not dead:
        hold_text = " ".join(
            str(spec.get(k, "")) for k in
            ("hold", "entrance", "exit", "motion_note", "note"))
        dead = bool(_DEAD_STOP_RE.search(hold_text))
    if dead:
        findings.append(_warn(
            "motion.dead-stop",
            "spec calls for a fully still hold (freeze / static "
            "hold / dead stop) — dead frames read as a paused "
            "video, not a held moment (cinetic, MIT: always "
            "moving, never dead-stopped; motionmaxxing G2 "
            "dead-frame gate, Apache-2.0)",
            "keep a living drift in the hold: slow push, breath, "
            "secondary sway — hold the idea, not the pixels"))

    # Transition carry: the cut is carried by the object the eye
    # is already watching (a button becomes the progress bar),
    # not pasted over the seam (cinetic, MIT).
    transition = spec.get("transition")
    if isinstance(transition, str) and transition.strip():
        carried = bool(spec.get("transition_carry")) or bool(
            _TRANSITION_CARRY_RE.search(transition))
        if not carried:
            findings.append(_warn(
                "motion.transition-carry",
                f"transition {transition.strip()!r} does not say "
                "what carries it — a cut pasted over the seam "
                "breaks the eye's thread (cinetic, MIT: the "
                "watched object carries the transition)",
                "name the carrier: the watched object becomes, "
                "opens into, or is dived into the next shot "
                "(button -> progress bar, tile -> its interior)"))
    return findings


_LINEAR_MOTION_RE = re.compile(
    r"\blinear\b[^.]{0,40}\b(motion|movement|move|pan|tracking|"
    r"easing|speed)\b|\bconstant[- ]speed\b[^.]{0,30}\b(move|"
    r"movement|pan|tracking|motion)\b", re.I)
_MOTION_CUE_RE = re.compile(
    r"\b(moves?|moving|runs?|running|walks?|dances?|spins?|"
    r"camera (pans?|tracks?|pushes|pulls|dollies)|push-in|"
    r"tracking shot|motion)\b", re.I)
_EASING_LANGUAGE_RE = re.compile(
    r"ease|easing|cubic-bezier|spring|overshoot|anticipation|"
    r"follow-through|secondary motion|squash|stretch|"
    r"\d+\s*[–-]\s*\d+\s*ms|motion design", re.I)


def motion_text_warnings(text: str) -> list[dict]:
    """Warning-level motion-design checks over prompt text, in the
    lint_prompt warning shape (rule/span/context/message/fix).
    Score-neutral: flags linear spatial movement and movement
    described with no timing language at all."""
    warnings: list[dict] = []
    m = _LINEAR_MOTION_RE.search(text or "")
    if m:
        warnings.append({
            "rule": "motion.linear-spatial",
            "span": m.group(0),
            "context": "linear easing on spatial movement",
            "message": (
                "linear/constant-speed spatial movement reads "
                "mechanical — linear is only for rotation, "
                "progress bars and timers"),
            "fix": ("enter ease-out, exit ease-in, on-screen "
                    "ease-in-out; name the easing and its ms band"),
        })
    elif _MOTION_CUE_RE.search(text or "") \
            and not _EASING_LANGUAGE_RE.search(text or ""):
        warnings.append({
            "rule": "motion.timing-missing",
            "span": "movement without timing language",
            "context": "no easing or timing vocabulary",
            "message": (
                "the prompt describes movement but never says how "
                "it times — no easing, overshoot, anticipation or "
                "ms band, so the generator defaults to flat "
                "constant motion"),
            "fix": ("add a motion-design line: personality, "
                    "easing name, duration band in ms, overshoot "
                    "budget (see: promptforge motion design)"),
        })
    return warnings


def format_design_tables() -> str:
    """Human-readable motion design tables for the CLI."""
    lines = ["motion personalities:"]
    for p in list_personalities():
        lo, hi = p["duration_ms"]
        olo, ohi = p["overshoot_pct"]
        lines.append(
            f"  {p['name']:<11} {lo}–{hi} ms · {p['easing']} · "
            f"overshoot {olo}–{ohi}% · {p['feel']}")
    lines.append("easings (cubic-bezier):")
    for name, e in EASINGS.items():
        bez = e["bezier"]
        shown = ("sine" if bez is None
                 else "(" + ", ".join(str(v) for v in bez) + ")")
        lines.append(f"  {name:<19} {shown:<28} {e['family']}")
    lines.append("springs (stiffness / damping):")
    for name, s in SPRINGS.items():
        lines.append(
            f"  {name:<19} {s['stiffness']} / {s['damping']}")
    lines.append("emotion -> motion:")
    for name, e in EMOTIONS.items():
        lo, hi = e["duration_ms"]
        lines.append(
            f"  {name:<13} {e['path']} · {e['easing']} · {lo}–{hi} ms")
    lines.append(
        "budgets: stagger total ≤500 ms · secondary 30–50% at "
        "50–100 ms · anticipation 100–200 ms at 10–20% · "
        "follow-through 50–150 ms · exits 65–75% of entrances · "
        "1/3 rule · linear only for rotation/progress/timers")
    return "\n".join(lines)
