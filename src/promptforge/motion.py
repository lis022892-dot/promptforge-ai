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
- ``data/motion/looks.json`` — 7 look presets (palette, type voice,
  motion feel). A look is a whole-film contract: every matched shot
  carries the same look, so packaging never drifts mid-film.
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
