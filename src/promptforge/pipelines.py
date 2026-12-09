"""Pipeline presets — production flows as declarative data.

Method note (v1.8): treating a pipeline as a declarative manifest —
ordered stages, each declaring the artifacts it consumes and
produces, the backends it may use, whether it checkpoints, whether
it gates on a human, what reviewers look at and what "done" means —
follows the pipeline-manifest method of OpenMontage (AGPL-3.0;
method studied, no code copied). The five presets, the JSON format
and the validator here are PromptForge's own, written around our
tools (storyboard/narrative layer, budget guard, asset ledger,
segment checkpoints, ClipForge for cutting).

A preset is a plan, not an executor: it tells an agent (or a human)
what stages exist, what each stage must produce, and where the
gates are. ``validate_pipeline`` checks the plan itself — artifact
chain continuity, backend names against the registry, budget and
gate sanity — so a broken plan fails before any money moves.
"""
from __future__ import annotations

import json
from pathlib import Path

from .backends import BACKENDS

_DATA_DIR = Path(__file__).parent / "data" / "pipelines"

REQUIRED_STAGE_FIELDS = ("name", "purpose", "inputs", "outputs",
                         "checkpoint", "human_gate",
                         "review_focus", "success_criteria")

# Director review discipline (v1.9): a stage may declare
# ``director_gate: true`` — a named director must approve its output
# before the pipeline proceeds — and ``max_review_rounds`` (default
# 2, hard cap 2: a third revise round is a process failure, not a
# review outcome; see meta.bump_review / checkpoint.review).
DEFAULT_MAX_REVIEW_ROUNDS = 2
MAX_REVIEW_ROUNDS_CAP = 2


def stage_director_gate(stage: dict) -> bool:
    return bool(stage.get("director_gate")) if isinstance(stage, dict) \
        else False


def stage_max_review_rounds(stage: dict) -> int:
    """The stage's director review budget (default 2). Assumes the
    stage passed validate_pipeline; invalid values fall back to the
    default rather than raising here."""
    rounds = stage.get("max_review_rounds") if isinstance(stage, dict) \
        else None
    if isinstance(rounds, int) and not isinstance(rounds, bool) \
            and 1 <= rounds <= MAX_REVIEW_ROUNDS_CAP:
        return rounds
    return DEFAULT_MAX_REVIEW_ROUNDS


def list_pipelines() -> list[str]:
    return sorted(p.stem for p in _DATA_DIR.glob("*.json"))


def load_pipeline(name_or_path: str) -> dict:
    """Load a preset by name, or a pipeline JSON file by path."""
    path = Path(name_or_path)
    if not path.exists():
        path = _DATA_DIR / f"{name_or_path}.json"
    if not path.exists():
        raise ValueError(
            f"unknown pipeline {name_or_path!r}; known: {list_pipelines()}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_pipeline(pipeline: dict) -> dict:
    """Validate a pipeline definition; returns problems, never raises
    on shape issues (a bad plan is data to report, not a crash)."""
    problems: list[dict] = []

    def err(msg: str) -> None:
        problems.append({"level": "error", "msg": msg})

    def warn(msg: str) -> None:
        problems.append({"level": "warning", "msg": msg})

    if not isinstance(pipeline, dict):
        return {"ok": False, "problems": [
            {"level": "error", "msg": "pipeline must be a JSON object"}]}
    for field in ("name", "version", "description", "stages"):
        if not pipeline.get(field):
            err(f"missing required field {field!r}")
    budget = pipeline.get("budget_default_usd")
    if budget is not None and (not isinstance(budget, (int, float))
                               or budget < 0):
        err("budget_default_usd must be a number >= 0")
    stages = pipeline.get("stages")
    if not isinstance(stages, list) or not stages:
        err("stages must be a non-empty list")
        return {"ok": False, "problems": problems}

    external = set(pipeline.get("external_inputs") or [])
    available = set(external)
    seen_names: set[str] = set()
    produced_by: dict[str, str] = {}
    for idx, stage in enumerate(stages):
        where = f"stage {idx + 1}"
        if not isinstance(stage, dict):
            err(f"{where}: stage must be an object")
            continue
        name = stage.get("name", "")
        where = f"stage {name!r}" if name else where
        for field in REQUIRED_STAGE_FIELDS:
            if field not in stage:
                err(f"{where}: missing field {field!r}")
        if name in seen_names:
            err(f"{where}: duplicate stage name")
        seen_names.add(name)
        for artifact in stage.get("inputs") or []:
            if artifact not in available:
                err(f"{where}: input {artifact!r} is not produced by an "
                    f"earlier stage and is not an external input")
        for artifact in stage.get("outputs") or []:
            if artifact in produced_by:
                warn(f"{where}: output {artifact!r} also produced by "
                     f"{produced_by[artifact]!r} (later stage overwrites)")
            produced_by[artifact] = name
            available.add(artifact)
        for backend in stage.get("backends") or []:
            if backend not in BACKENDS:
                err(f"{where}: unknown backend {backend!r} "
                    f"(not in the backend registry)")
        retries = stage.get("max_retries")
        if retries is not None and (not isinstance(retries, int)
                                    or retries < 1):
            err(f"{where}: max_retries must be an integer >= 1")
        director_gate = stage.get("director_gate", False)
        if not isinstance(director_gate, bool):
            err(f"{where}: director_gate must be true or false")
            director_gate = False
        rounds = stage.get("max_review_rounds")
        if rounds is not None and (
                not isinstance(rounds, int) or isinstance(rounds, bool)
                or not 1 <= rounds <= MAX_REVIEW_ROUNDS_CAP):
            err(f"{where}: max_review_rounds must be an integer "
                f"1-{MAX_REVIEW_ROUNDS_CAP} (got {rounds!r}) — a "
                f"director gets at most {MAX_REVIEW_ROUNDS_CAP} "
                f"revise rounds; round 3 means the brief, not the "
                f"work, needs fixing")
        if director_gate and not stage.get("review_focus"):
            err(f"{where}: director_gate is true but review_focus "
                f"is missing or empty — a director gate must say "
                f"what the director reviews")
        if stage.get("checkpoint") is not True:
            warn(f"{where}: checkpoint is not true — a failure here "
                 f"restarts the pipeline instead of resuming")
        if not stage.get("success_criteria"):
            warn(f"{where}: no success_criteria — the stage has no "
                 f"definition of done")
    if not any(s.get("human_gate") for s in stages if isinstance(s, dict)):
        warn("no stage gates on a human — fully unattended pipelines "
             "should be a deliberate choice")
    return {"ok": not any(p["level"] == "error" for p in problems),
            "problems": problems,
            "stages": len(stages),
            "artifacts": sorted(produced_by)}


def stage_order(pipeline: dict) -> list[str]:
    return [s["name"] for s in pipeline.get("stages", [])]


def format_pipeline(pipeline: dict) -> str:
    lines = [f"{pipeline.get('name')} v{pipeline.get('version')} — "
             f"{pipeline.get('category', '')}",
             pipeline.get("description", ""),
             f"default budget: ${pipeline.get('budget_default_usd', 0):.2f}"]
    for i, stage in enumerate(pipeline.get("stages", []), 1):
        gates = []
        if stage.get("checkpoint"):
            gates.append("checkpoint")
        if stage.get("human_gate"):
            gates.append("human gate")
        if stage.get("director_gate"):
            gates.append(
                f"director gate (≤{stage_max_review_rounds(stage)} "
                f"review rounds)")
        lines.append(f"\n{i}. {stage['name']} ({', '.join(gates) or 'no gates'}"
                     f"; max retries {stage.get('max_retries', '-')})")
        lines.append(f"   {stage.get('purpose', '')}")
        lines.append(f"   in: {', '.join(stage.get('inputs') or []) or '-'}"
                     f"  ->  out: {', '.join(stage.get('outputs') or [])}")
        if stage.get("backends"):
            lines.append(f"   backends: {', '.join(stage['backends'])}")
        for focus in stage.get("review_focus") or []:
            lines.append(f"   review: {focus}")
        for crit in stage.get("success_criteria") or []:
            lines.append(f"   done when: {crit}")
    return "\n".join(lines)


def format_validation(report: dict) -> str:
    lines = [f"pipeline validation: {'OK' if report['ok'] else 'FAILED'} "
             f"({report.get('stages', 0)} stages)"]
    for p in report["problems"]:
        lines.append(f"  [{p['level']}] {p['msg']}")
    if not report["problems"]:
        lines.append("  (no problems)")
    return "\n".join(lines)
