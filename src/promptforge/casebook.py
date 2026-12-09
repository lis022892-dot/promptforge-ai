"""Case technique library (v1.9): structured, injectable lessons.

Structure learned from LuoJiangYong/muse-video-skill (MIT; field
design reused with attribution, case texts written from our own
production cards): each case carries six technique dimensions
(camera / lighting / composition / motion / guardrails+negative /
post) plus applicability hints (applies_when / avoid_when), and each
consumer stage reads only the dimensions it owns — the cinematic
builder takes camera/lighting/composition/motion/guardrails/
negative, the storyboard takes camera/lighting/motion, the shot
card takes lighting.

Cases are data files, not code (same assetisation pattern as the
genre packs): one JSON file per case in data/cases/, listed in
data/cases/index.json. Loading is strict, mirroring
``cinematic._load_genre_packs``: a missing field, an unknown genre
key or a duplicate id raises at import time, so a broken casebook
can never silently degrade a prompt.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from .core import GENRES

_CASE_DIR = Path(__file__).parent / "data" / "cases"

_CASE_FIELDS = ("id", "title", "source", "license", "genres", "tags",
                "technique", "evidence", "applies_when", "avoid_when",
                "aliases")
_TECHNIQUE_STR_FIELDS = ("camera", "lighting", "composition", "motion")
_TECHNIQUE_LIST_FIELDS = ("guardrails", "negative", "post")
_EVIDENCE_FIELDS = ("verdict", "metrics")


def _validate_case(raw: object, origin: str) -> list[str]:
    """Field-level issues for one case dict (empty list = valid)."""
    issues: list[str] = []
    if not isinstance(raw, dict):
        return [f"{origin}: case is not a JSON object"]
    for field in _CASE_FIELDS:
        if field not in raw:
            issues.append(f"{origin}: missing field: {field}")
    if issues:
        return issues
    for field in ("id", "title", "source", "license",
                  "applies_when", "avoid_when"):
        if not isinstance(raw[field], str) or not raw[field].strip():
            issues.append(f"{origin}: field {field} must be a non-empty string")
    for field in ("genres", "tags", "aliases"):
        if (not isinstance(raw[field], list)
                or not all(isinstance(x, str) for x in raw[field])):
            issues.append(f"{origin}: field {field} must be a list of strings")
    for genre in raw.get("genres") or []:
        if genre not in GENRES:
            issues.append(f"{origin}: unknown genre: {genre!r}")
    technique = raw.get("technique")
    if not isinstance(technique, dict):
        issues.append(f"{origin}: technique must be an object")
    else:
        for field in _TECHNIQUE_STR_FIELDS:
            if field not in technique:
                issues.append(f"{origin}: technique missing field: {field}")
            elif not isinstance(technique[field], str):
                issues.append(
                    f"{origin}: technique.{field} must be a string")
        for field in _TECHNIQUE_LIST_FIELDS:
            if field not in technique:
                issues.append(f"{origin}: technique missing field: {field}")
            elif (not isinstance(technique[field], list)
                  or not all(isinstance(x, str) for x in technique[field])):
                issues.append(
                    f"{origin}: technique.{field} must be a list of strings")
    evidence = raw.get("evidence")
    if not isinstance(evidence, dict):
        issues.append(f"{origin}: evidence must be an object")
    else:
        for field in _EVIDENCE_FIELDS:
            if field not in evidence:
                issues.append(f"{origin}: evidence missing field: {field}")
        if "verdict" in evidence and not isinstance(evidence["verdict"], str):
            issues.append(f"{origin}: evidence.verdict must be a string")
        if "metrics" in evidence and not isinstance(evidence["metrics"], dict):
            issues.append(f"{origin}: evidence.metrics must be an object")
    return issues


def _load_casebook() -> dict[str, dict]:
    index = json.loads((_CASE_DIR / "index.json").read_text(encoding="utf-8"))
    cases: dict[str, dict] = {}
    for entry in index["cases"]:
        raw = json.loads(
            (_CASE_DIR / entry["file"]).read_text(encoding="utf-8"))
        issues = _validate_case(raw, entry["file"])
        if issues:
            raise ValueError(
                f"case file {entry['file']} is invalid: {issues}")
        if raw["id"] != entry["id"]:
            raise ValueError(
                f"case file {entry['file']}: id {raw['id']!r} does not "
                f"match index id {entry['id']!r}")
        if raw["id"] in cases:
            raise ValueError(f"duplicate case id: {raw['id']!r}")
        cases[raw["id"]] = raw
    return cases


CASES: dict[str, dict] = _load_casebook()


def validate_casebook() -> dict:
    """Re-validate the shipped casebook from disk.

    Returns {"ok": bool, "issues": [str]}. Unlike the import-time
    load (which raises), this reports every problem it finds —
    missing fields, unknown genres, duplicate ids, index/file
    mismatches — so tooling can surface them all at once.
    """
    issues: list[str] = []
    try:
        index = json.loads(
            (_CASE_DIR / "index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"ok": False, "issues": [f"index.json unreadable: {exc}"]}
    seen: set[str] = set()
    for entry in index.get("cases", []):
        case_id = entry.get("id", "")
        if case_id in seen:
            issues.append(f"duplicate case id: {case_id!r}")
        seen.add(case_id)
        try:
            raw = json.loads(
                (_CASE_DIR / entry["file"]).read_text(encoding="utf-8"))
        except (OSError, ValueError, KeyError) as exc:
            issues.append(f"{entry.get('file')}: unreadable: {exc}")
            continue
        issues.extend(_validate_case(raw, entry["file"]))
        if isinstance(raw, dict) and raw.get("id") != case_id:
            issues.append(
                f"{entry['file']}: id {raw.get('id')!r} does not match "
                f"index id {case_id!r}")
    return {"ok": not issues, "issues": issues}


def list_cases(genre: str | None = None) -> list[dict]:
    """Case summaries ({id, title, genres, tags}) in index order,
    optionally filtered to one genre key."""
    out = []
    for case in CASES.values():
        if genre is not None and genre not in case["genres"]:
            continue
        out.append({"id": case["id"], "title": case["title"],
                    "genres": list(case["genres"]),
                    "tags": list(case["tags"])})
    return out


def load_case(case_id: str) -> dict:
    """One full case by exact id (a copy; callers may mutate it)."""
    if case_id not in CASES:
        raise KeyError(
            f"unknown case id: {case_id!r} (have {sorted(CASES)})")
    return copy.deepcopy(CASES[case_id])


def _match_keys(case: dict) -> list[str]:
    keys = [case["id"], case["title"], *case.get("aliases", [])]
    return [k for k in keys if k]


def resolve_reference(text) -> dict | None:
    """Resolve a free-text reference to a case, or None.

    Accepts a case dict (returned as-is), an exact id/title/alias,
    or free text containing one — 「参考牛奶浪那条」 resolves to the
    milk-wave case. Matching is case-insensitive; when several keys
    match, the longest key wins (the most specific mention).
    """
    if text is None:
        return None
    if isinstance(text, dict):
        return text if isinstance(text.get("technique"), dict) else None
    needle = str(text).strip()
    if not needle:
        return None
    lowered = needle.lower()
    for case in CASES.values():
        if lowered == case["id"].lower():
            return copy.deepcopy(case)
    best: tuple[int, dict] | None = None
    for case in CASES.values():
        for key in _match_keys(case):
            if key.lower() == lowered or key.lower() in lowered:
                if best is None or len(key) > best[0]:
                    best = (len(key), case)
    return copy.deepcopy(best[1]) if best else None


def coerce_reference(reference) -> dict | None:
    """Normalise a builder ``reference`` argument to a case dict.

    None stays None (no injection). A dict with a technique block is
    used as-is. A string must resolve — an unknown reference raises
    ValueError rather than silently producing an un-referenced
    prompt the caller believes is technique-guided.
    """
    if reference is None:
        return None
    case = resolve_reference(reference)
    if case is None:
        raise ValueError(
            f"unknown reference case: {reference!r} "
            f"(have {sorted(CASES)}; free text like '参考牛奶浪' works)")
    return case


def technique_lines(case: dict) -> dict:
    """Injectable technique fragments for one case.

    Returns {camera, lighting, composition, motion, guardrails,
    negative, post} as strings (list fields joined with "; "),
    ready to drop into prompt slots. Empty fields stay empty so
    consumers can skip them.
    """
    technique = (case or {}).get("technique") or {}
    lines = {field: (technique.get(field) or "").strip()
             for field in _TECHNIQUE_STR_FIELDS}
    for field in _TECHNIQUE_LIST_FIELDS:
        lines[field] = "; ".join(
            x.strip() for x in technique.get(field) or [] if x.strip())
    return lines
