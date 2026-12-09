"""Director gates (v1.9): pipeline stage fields + checkpoint review.

Method adapted from LuoJiangYong/muse-video-skill's director
review discipline (MIT — structure studied, code original): a
director gets at most two revise rounds, round 2 forces a
decision, and a reject at the cap blocks the work instead of
looping. Pipelines declare the gate (``director_gate`` /
``max_review_rounds``); checkpoints enforce it per segment
(``review``), on top of — never instead of — the generation
attempt budget.
"""
import json

import pytest

from promptforge.checkpoint import CheckpointState
from promptforge.pipelines import (list_pipelines, load_pipeline,
                                   stage_director_gate,
                                   stage_max_review_rounds,
                                   validate_pipeline)


def _pipeline_with_stage(**stage_overrides):
    stage = {"name": "storyboard", "purpose": "p", "inputs": ["idea"],
             "outputs": ["board"], "checkpoint": True,
             "human_gate": True, "review_focus": ["spine retells"],
             "success_criteria": ["narrative not blocked"],
             "backends": [], "max_retries": 3}
    stage.update(stage_overrides)
    return {"name": "t", "version": "1.0", "description": "x",
            "external_inputs": ["idea"], "stages": [stage]}


def _errors(report):
    return [p["msg"] for p in report["problems"]
            if p["level"] == "error"]


# ---- pipeline declaration ----

def test_all_presets_carry_director_gate_on_human_gates():
    for name in list_pipelines():
        pipeline = load_pipeline(name)
        report = validate_pipeline(pipeline)
        assert report["ok"], (name, report["problems"])
        for stage in pipeline["stages"]:
            if stage.get("human_gate"):
                assert stage.get("director_gate") is True, (
                    name, stage["name"])
                assert stage["review_focus"]


def test_max_review_rounds_over_cap_is_error():
    report = validate_pipeline(
        _pipeline_with_stage(max_review_rounds=3))
    assert not report["ok"]
    assert any("max_review_rounds" in m for m in _errors(report))


def test_max_review_rounds_bounds():
    for bad in (0, -1, 2.5, "2", True):
        report = validate_pipeline(
            _pipeline_with_stage(max_review_rounds=bad))
        assert not report["ok"], bad
    for good in (1, 2):
        report = validate_pipeline(
            _pipeline_with_stage(director_gate=True,
                                 max_review_rounds=good))
        assert report["ok"], (good, report["problems"])


def test_director_gate_requires_review_focus():
    report = validate_pipeline(
        _pipeline_with_stage(director_gate=True, review_focus=[]))
    assert not report["ok"]
    assert any("director_gate" in m and "review_focus" in m
               for m in _errors(report))
    # without the gate, an empty focus is the pre-existing warning
    # territory, not a director-gate error
    report = validate_pipeline(_pipeline_with_stage(review_focus=[]))
    assert not any("director_gate" in m for m in _errors(report))


def test_director_gate_must_be_bool():
    report = validate_pipeline(
        _pipeline_with_stage(director_gate="yes"))
    assert not report["ok"]
    assert any("director_gate" in m for m in _errors(report))


def test_stage_helpers_default_to_two_rounds():
    assert stage_max_review_rounds({}) == 2
    assert stage_max_review_rounds({"max_review_rounds": 1}) == 1
    assert stage_max_review_rounds({"max_review_rounds": 9}) == 2
    assert stage_director_gate({"director_gate": True}) is True
    assert stage_director_gate({}) is False


# ---- checkpoint enforcement ----

def _state(tmp_path, segments=("shot-1", "shot-2")):
    state = CheckpointState("proj", path=tmp_path / "state.json")
    state.init_segments(list(segments))
    return state


def test_new_segments_start_at_review_round_zero(tmp_path):
    state = _state(tmp_path)
    for seg in state.segments:
        assert seg["review_round"] == 0
        assert seg["review_verdict"] == ""


def test_revise_rounds_then_approve(tmp_path):
    state = _state(tmp_path)
    artifact = tmp_path / "shot-1.mp4"
    artifact.write_bytes(b"v1")
    seg = state.review("shot-1", "revise")
    assert seg["review_round"] == 1 and seg["status"] == "pending"
    state.start("shot-1")
    state.mark_done("shot-1", artifact)
    seg = state.review("shot-1", "approve")
    assert seg["status"] == "done"
    assert seg["review_round"] == 1  # approval spends no round
    assert state.segment_state("shot-1") == "done"
    assert "shot-1" in state.resume_plan()["done"]


def test_reject_at_cap_blocks_and_resume_lists_it(tmp_path):
    state = _state(tmp_path)
    state.review("shot-1", "revise")            # round 1
    seg = state.review("shot-1", "reject")      # round 2 -> blocked
    assert seg["review_round"] == 2
    assert seg["status"] == "blocked"
    plan = state.resume_plan()
    assert [b["id"] for b in plan["blocked"]] == ["shot-1"]
    assert plan["blocked"][0]["review_round"] == 2
    assert plan["next"] == "shot-2"
    assert not plan["complete"]
    assert "BLOCKED" in state.format_status()
    with pytest.raises(ValueError, match="blocked"):
        state.start("shot-1")


def test_revise_beyond_cap_raises_reject_at_cap_blocks(tmp_path):
    state = _state(tmp_path)
    state.review("shot-1", "revise")
    state.review("shot-1", "revise")            # round 2, still open
    with pytest.raises(ValueError, match="review rounds"):
        state.review("shot-1", "revise")
    seg = state.review("shot-1", "reject")      # forced decision
    assert seg["status"] == "blocked"
    assert seg["review_round"] == 2


def test_approve_unblocks_at_round_two(tmp_path):
    state = _state(tmp_path)
    artifact = tmp_path / "shot-1.mp4"
    artifact.write_bytes(b"v3")
    state.review("shot-1", "revise")
    state.review("shot-1", "reject")
    assert state.segment_state("shot-1") == "blocked"
    seg = state.review("shot-1", "approve_conditions")
    assert seg["status"] == "done"
    state.mark_done("shot-1", artifact)
    assert state.resume_plan()["blocked"] == []


def test_reset_wipes_review_slate(tmp_path):
    state = _state(tmp_path)
    state.review("shot-1", "revise")
    state.review("shot-1", "reject")
    seg = state.reset("shot-1")
    assert seg["status"] == "pending"
    assert seg["review_round"] == 0
    assert seg["review_verdict"] == ""


def test_review_rejects_unknown_verdict(tmp_path):
    state = _state(tmp_path)
    with pytest.raises(ValueError, match="verdict"):
        state.review("shot-1", "meh")
    with pytest.raises(KeyError):
        state.review("shot-99", "approve")


def test_review_rounds_do_not_touch_generation_attempts(tmp_path):
    state = _state(tmp_path)
    state.start("shot-1")
    state.review("shot-1", "revise")
    seg = state.segments[0]
    assert seg["attempts"] == 1
    assert seg["review_round"] == 1


def test_old_state_file_without_review_fields_loads(tmp_path):
    old = {"version": "1.0", "project": "legacy", "max_attempts": 3,
           "segments": [{"id": "shot-1", "status": "pending",
                         "attempts": 1, "artifact": "", "sha256": "",
                         "error": "",
                         "updated_at": "2026-12-08T00:00:00+00:00"}]}
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps(old), encoding="utf-8")
    state = CheckpointState(path=path)
    assert state.segments[0]["review_round"] == 0
    seg = state.review("shot-1", "revise")
    assert seg["review_round"] == 1
    # and the upgraded file round-trips
    reloaded = CheckpointState(path=path)
    assert reloaded.segments[0]["review_round"] == 1
