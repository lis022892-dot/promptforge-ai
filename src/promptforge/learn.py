"""Learn from past packages — `promptforge learn`.

Every `promptforge auto` package records its own repairs and weak
spots (manifest.json + LEARN.md). This module aggregates those
records across packages: which lint items keep needing repair,
which vividness/aesthetic signals keep missing, which dialects keep
warning — and turns the counts into concrete generator-improvement
suggestions. Deterministic and zero-dependency: the same folders
always produce the same report.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path


def _load_manifests(paths: list[str | Path]) -> list[dict]:
    manifests = []
    for raw in paths:
        path = Path(raw)
        candidates = [path] if path.is_file() else sorted(path.rglob("manifest.json"))
        for candidate in candidates:
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and "shot_reports" in data:
                data["_source"] = str(candidate)
                manifests.append(data)
    return manifests


def learn_report(paths: list[str | Path]) -> dict:
    """Aggregate package manifests into improvement suggestions."""
    manifests = _load_manifests(paths)
    lint_missing: Counter = Counter()
    vivid_misses: Counter = Counter()
    aes_misses: Counter = Counter()
    repair_rounds = 0
    shots = 0
    low_vivid = 0
    warnings_by_model: Counter = Counter()
    for m in manifests:
        for r in m.get("shot_reports", []):
            shots += 1
            repair_rounds += r.get("repair_rounds", 0)
            lint_missing.update(r.get("lint_missing", []))
            vivid_misses.update(r.get("vividness_misses", []))
            aes_misses.update(r.get("aesthetic_misses", []))
            if r.get("vividness_score", 100) < 80:
                low_vivid += 1
        if m.get("dialect_warnings"):
            warnings_by_model[m.get("model", "generic")] += len(m["dialect_warnings"])

    suggestions = []
    for item, count in lint_missing.most_common():
        suggestions.append(
            f"Lint item '{item}' still missing {count} time(s) after "
            "repairs: strengthen its generator sentence or repair text.")
    if repair_rounds:
        suggestions.append(
            f"{repair_rounds} lint repair round(s) across {shots} shot(s): "
            "the most-repaired items should be generated correctly the "
            "first time; fold their repair sentences into the base prompt.")
    for signal, count in vivid_misses.most_common():
        suggestions.append(
            f"Vividness signal '{signal}' missing {count} time(s): add a "
            "scene-tied sentence for it to the vividness block.")
    if low_vivid:
        suggestions.append(
            f"{low_vivid} shot(s) below vividness 80: stiff shots need "
            "concrete secondary motion (wind, water, fabric), not more "
            "adjectives.")
    for signal, count in aes_misses.most_common():
        suggestions.append(
            f"Tier-0 aesthetic signal '{signal}' missing {count} "
            "time(s): the generator should state it by construction.")
    for model, count in warnings_by_model.most_common():
        suggestions.append(
            f"{count} dialect warning(s) for {model}: consider routing "
            "or a dialect-specific prompt variant instead of rewriting.")
    if not suggestions:
        suggestions.append(
            "No recurring weaknesses found: keep generating, keep "
            "filling QC checklists, and re-run learn after real takes.")

    return {
        "packages": len(manifests),
        "shots": shots,
        "repair_rounds": repair_rounds,
        "lint_missing": dict(lint_missing.most_common()),
        "vividness_misses": dict(vivid_misses.most_common()),
        "aesthetic_misses": dict(aes_misses.most_common()),
        "low_vividness_shots": low_vivid,
        "dialect_warnings_by_model": dict(warnings_by_model.most_common()),
        "suggestions": suggestions,
    }


def format_learn(report: dict) -> str:
    lines = [
        f"learn: {report['packages']} package(s), {report['shots']} shot(s), "
        f"{report['repair_rounds']} repair round(s)",
    ]
    if report["lint_missing"]:
        lines.append("lint items still missing: " + ", ".join(
            f"{k} x{v}" for k, v in report["lint_missing"].items()))
    if report["vividness_misses"]:
        lines.append("vividness signals missing: " + ", ".join(
            f"{k} x{v}" for k, v in report["vividness_misses"].items()))
    if report["aesthetic_misses"]:
        lines.append("aesthetic signals missing: " + ", ".join(
            f"{k} x{v}" for k, v in report["aesthetic_misses"].items()))
    if report["dialect_warnings_by_model"]:
        lines.append("dialect warnings: " + ", ".join(
            f"{k} x{v}" for k, v in report["dialect_warnings_by_model"].items()))
    lines.append("")
    lines.append("Suggestions:")
    lines += [f"- {s}" for s in report["suggestions"]]
    return "\n".join(lines)
