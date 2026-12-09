"""Production layer (v1.8): backend registry, budget guard, pipeline
presets, asset license ledger, segment checkpoints.

Methods adapted from OpenMontage's budget governance / pipeline
manifests / checkpoint discipline (AGPL-3.0 — method studied, no
code copied); these tests pin our own implementation's contracts:
the guard refuses over-threshold and over-cap spend with readable
reasons, pipeline validation catches broken artifact chains, the
ledger blocks publishing without provenance, and resume re-runs
only unfinished or checksum-stale segments.
"""
import json

import pytest

from promptforge.assets import (scaffold_from_board, summarize_assets,
                                validate_assets)
from promptforge.backends import (BACKENDS, backend_to_dict,
                                  estimate_cost, get_backend,
                                  list_backends)
from promptforge.budget import (ApprovalRequiredError, BudgetExceededError,
                                BudgetGuard)
from promptforge.checkpoint import CheckpointState, segments_from_board
from promptforge.cli import main
from promptforge.dialects import capability_card
from promptforge.pipelines import (list_pipelines, load_pipeline,
                                   validate_pipeline)


def _board(shots=4, seconds=5):
    return {"title": "test film", "total_seconds": shots * seconds,
            "shots": [{"index": i + 1, "duration_seconds": seconds,
                       "dialogue": "we made it home at last"}
                      for i in range(shots)]}


# ---- backend registry ----

def test_registry_covers_dialects_and_free_paths():
    names = set(BACKENDS)
    assert {"seedance", "kling", "veo", "sora"} <= names
    assert {"stock-pexels", "public-domain-archive",
            "ffmpeg-local", "chatterbox-local"} <= names
    for backend in BACKENDS.values():
        assert backend.price_basis  # every price states its basis
        assert backend.cost_usd >= 0
        if backend.free:
            assert backend.cost_usd == 0.0


def test_estimate_cost_units():
    per_clip = estimate_cost("kling", seconds=12)
    assert per_clip["units"] == 3  # 12s on 5s clips rounds up
    per_second = estimate_cost("seedance", seconds=10)
    assert per_second["total_usd"] == pytest.approx(0.70)
    free = estimate_cost("ffmpeg-local", seconds=999)
    assert free["total_usd"] == 0.0 and free["free"]
    override = estimate_cost("kling", seconds=5, overrides={"kling": 1.0})
    assert override["total_usd"] == 1.0
    assert override["price_basis"] == "project override"


def test_unknown_backend_is_a_clear_error():
    with pytest.raises(ValueError, match="unknown backend"):
        get_backend("nope")
    with pytest.raises(ValueError, match="kind must be"):
        list_backends("hologram")


def test_capability_card_carries_registry_cost_model():
    card = capability_card("kling")
    assert card["cost_model"]["backend"] == "kling"
    assert card["cost_model"]["cost_unit"] == "per_clip"
    assert backend_to_dict(get_backend("kling"))["dialect"] == "kling"


# ---- budget guard ----

def test_guard_blocks_over_threshold_without_approval():
    guard = BudgetGuard(total_usd=10.0, single_action_approval_usd=0.50)
    entry = guard.estimate("veo", "hero shot", seconds=5)  # $2.00
    verdict = guard.check(entry)
    assert not verdict["ok"]
    assert any("approval threshold" in r for r in verdict["reasons"])
    with pytest.raises(ApprovalRequiredError, match="approval required"):
        guard.reserve(entry)
    reserved = guard.reserve(entry, approved=True)
    assert reserved["status"] == "reserved"
    assert guard.reserved_usd == pytest.approx(2.0)


def test_guard_first_paid_use_needs_approval():
    guard = BudgetGuard(total_usd=10.0, single_action_approval_usd=99.0)
    entry = guard.estimate("seedance", "shot 1", seconds=5)
    with pytest.raises(ApprovalRequiredError, match="first paid use"):
        guard.reserve(entry)
    guard.approve_backend("seedance")
    assert guard.reserve(entry)["status"] == "reserved"


def test_guard_cap_refuses_over_budget_even_when_approved():
    guard = BudgetGuard(total_usd=1.0, single_action_approval_usd=99.0,
                        reserve_pct=0.10)
    guard.approve_backend("veo")
    entry = guard.estimate("veo", "long take", seconds=5)  # $2 > $0.90 usable
    with pytest.raises(BudgetExceededError, match="budget exceeded"):
        guard.reserve(entry, approved=True)


def test_guard_warn_mode_reserves_with_warning():
    guard = BudgetGuard(total_usd=1.0, single_action_approval_usd=99.0,
                        mode="warn")
    guard.approve_backend("veo")
    entry = guard.estimate("veo", "long take", seconds=5)
    reserved = guard.reserve(entry, approved=True)
    assert reserved["status"] == "reserved"
    assert "exceeds usable budget" in reserved["budget_warning"]


def test_guard_reconcile_refund_and_ledger_roundtrip(tmp_path):
    ledger = tmp_path / "cost.json"
    guard = BudgetGuard(total_usd=10.0, ledger_path=ledger)
    e1 = guard.estimate("kling", "shot 1", seconds=5)
    guard.reserve(e1, approved=True)
    guard.reconcile(e1, 0.35)
    e2 = guard.estimate("kling", "shot 2", seconds=5)
    guard.reserve(e2)
    guard.refund(e2)
    assert guard.spent_usd == pytest.approx(0.35)
    assert guard.reserved_usd == 0.0
    reopened = BudgetGuard(ledger_path=ledger)
    assert reopened.spent_usd == pytest.approx(0.35)
    assert "kling" in reopened.snapshot()["approved_backends"]
    summary = reopened.summary()
    assert summary["by_backend"]["kling"]["entries"] == 2
    assert "$0.35 actual" in summary["cost_line"]


def test_estimate_from_board_itemizes_and_ranges():
    guard = BudgetGuard(total_usd=10.0)
    plan = guard.estimate_from_board(_board(shots=4, seconds=5),
                                     backend="kling")
    video = [l for l in plan["line_items"] if l["backend"] == "kling"]
    assert len(video) == 4
    assert video[0]["total_usd"] == pytest.approx(0.35 * 1.3)
    assert plan["total_range_usd"]["low"] < plan["total_usd"] \
        < plan["total_range_usd"]["high"]
    assert plan["dialogue_words"] == 24
    assert plan["verdict"]["ok"] is False  # total > $0.50 threshold
    assert any("per shot" in r for r in plan["verdict"]["reasons"])


def test_guard_rejects_bad_config():
    with pytest.raises(ValueError, match="mode must be"):
        BudgetGuard(mode="yolo")
    with pytest.raises(ValueError, match="reserve_pct"):
        BudgetGuard(reserve_pct=1.0)


# ---- pipeline presets ----

def test_all_presets_validate_clean():
    assert set(list_pipelines()) == {"ai-short-film", "stock-documentary",
                                     "clip-factory", "podcast-clips",
                                     "localize-dub", "ugc-matrix"}
    for name in list_pipelines():
        report = validate_pipeline(load_pipeline(name))
        assert report["ok"], (name, report["problems"])
        assert report["stages"] >= 5


def test_pipeline_validation_catches_broken_chain_and_backend():
    broken = {
        "name": "broken", "version": "1.0", "description": "x",
        "budget_default_usd": 1.0, "external_inputs": ["idea"],
        "stages": [
            {"name": "a", "purpose": "p", "inputs": ["idea"],
             "outputs": ["board"], "checkpoint": True, "human_gate": True,
             "review_focus": [], "success_criteria": ["done"],
             "backends": ["not-a-backend"], "max_retries": 3},
            {"name": "b", "purpose": "p", "inputs": ["missing_artifact"],
             "outputs": ["film"], "checkpoint": True, "human_gate": False,
             "review_focus": [], "success_criteria": ["done"],
             "backends": [], "max_retries": 3},
        ],
    }
    report = validate_pipeline(broken)
    assert not report["ok"]
    messages = " ".join(p["msg"] for p in report["problems"])
    assert "unknown backend" in messages
    assert "missing_artifact" in messages


def test_pipeline_validation_warns_on_missing_checkpoint():
    lax = {
        "name": "lax", "version": "1.0", "description": "x",
        "external_inputs": [],
        "stages": [{"name": "only", "purpose": "p", "inputs": [],
                    "outputs": ["film"], "checkpoint": False,
                    "human_gate": False, "review_focus": [],
                    "success_criteria": [], "backends": [],
                    "max_retries": 1}],
    }
    report = validate_pipeline(lax)
    assert report["ok"]  # warnings only
    assert any("checkpoint" in p["msg"] for p in report["problems"])
    assert any("human" in p["msg"] for p in report["problems"])


# ---- asset ledger ----

def test_ledger_blocks_stock_without_provenance():
    ledger = {"version": "1.0", "assets": [
        {"id": "clip-1", "type": "video", "source": "stock",
         "usage": "opening slot"}]}
    report = validate_assets(ledger)
    assert not report["ok"]
    messages = " ".join(i["msg"] for i in report["issues"])
    assert "no license" in messages
    assert "no provider" in messages
    assert "original_url" in messages


def test_ledger_passes_with_provenance_and_summarizes():
    ledger = {"version": "1.0", "assets": [
        {"id": "clip-1", "type": "video", "source": "stock",
         "provider": "Pexels", "license": "Pexels License",
         "original_url": "https://www.pexels.com/video/1",
         "usage": "opening slot", "cost_usd": 0},
        {"id": "shot-1", "type": "video", "source": "generated",
         "provider": "Kuaishou", "model": "kling",
         "license": "model-output: Kuaishou terms",
         "usage": "shot 1", "cost_usd": 0.35}]}
    report = validate_assets(ledger)
    assert report["ok"], report["issues"]
    summary = summarize_assets(ledger)
    assert summary["publishable"] is True
    assert summary["by_source"] == {"stock": 1, "generated": 1}
    assert summary["total_cost_usd"] == pytest.approx(0.35)


def test_ledger_scaffold_from_board():
    ledger = scaffold_from_board(_board(shots=3), provider="Kuaishou",
                                 model="kling")
    assert [a["id"] for a in ledger["assets"]] == ["shot-1", "shot-2", "shot-3"]
    assert validate_assets(ledger)["ok"]


# ---- checkpoints ----

def test_checkpoint_resume_skips_done_and_flags_stale(tmp_path):
    state = CheckpointState(project="demo", path=tmp_path / "state.json")
    state.init_segments(["shot-1", "shot-2", "shot-3"])
    artifact = tmp_path / "shot1.mp4"
    artifact.write_bytes(b"fake video bytes")
    state.start("shot-1")
    state.mark_done("shot-1", artifact)
    state.start("shot-2")
    state.mark_failed("shot-2", "identity drift")
    plan = state.resume_plan()
    assert plan["done"] == ["shot-1"]
    assert plan["next"] == "shot-2"
    assert [t["id"] for t in plan["todo"]] == ["shot-2", "shot-3"]
    # Tampering with the artifact makes the segment stale, not done.
    artifact.write_bytes(b"different bytes")
    assert state.segment_state("shot-1") == "stale"
    assert "shot-1" in [t["id"] for t in state.resume_plan()["todo"]]


def test_checkpoint_attempt_cap_blocks(tmp_path):
    state = CheckpointState(path=tmp_path / "s.json", max_attempts=2)
    state.init_segments(["shot-1"])
    for _ in range(2):
        state.start("shot-1")
        state.mark_failed("shot-1", "boom")
    with pytest.raises(ValueError, match="exhausted"):
        state.start("shot-1")
    plan = state.resume_plan()
    assert plan["blocked"][0]["id"] == "shot-1"
    assert plan["complete"] is False


def test_checkpoint_done_requires_existing_artifact(tmp_path):
    state = CheckpointState(path=tmp_path / "s.json")
    state.init_segments(["shot-1"])
    with pytest.raises(ValueError, match="does not exist"):
        state.mark_done("shot-1", tmp_path / "missing.mp4")
    assert segments_from_board(_board(shots=2)) == ["shot-1", "shot-2"]


def test_checkpoint_state_roundtrip(tmp_path):
    path = tmp_path / "s.json"
    state = CheckpointState(project="p", path=path)
    state.init_segments(["a"])
    artifact = tmp_path / "a.bin"
    artifact.write_bytes(b"x")
    state.start("a")
    state.mark_done("a", artifact)
    reopened = CheckpointState(path=path)
    assert reopened.resume_plan()["complete"] is True


# ---- CLI + MCP surface ----

def test_cli_budget_estimate_and_guard_flow(tmp_path, capsys):
    board_path = tmp_path / "board.json"
    board_path.write_text(json.dumps(_board()), encoding="utf-8")
    rc = main(["budget", "estimate", str(board_path),
               "--backend", "kling", "--format", "json"])
    out = capsys.readouterr().out
    plan = json.loads(out)
    assert plan["total_usd"] > 0
    assert rc == 1  # over the $0.50 single-action threshold: guard blocks

    ledger = tmp_path / "cost.json"
    rc = main(["budget", "reserve", "--ledger", str(ledger),
               "--backend", "veo", "--operation", "hero",
               "--seconds", "5"])
    assert rc == 1  # $2.00 needs approval
    rc = main(["budget", "reserve", "--ledger", str(ledger),
               "--backend", "veo", "--operation", "hero",
               "--seconds", "5", "--approved"])
    assert rc == 0
    entry = json.loads(capsys.readouterr().out)
    rc = main(["budget", "reconcile", "--ledger", str(ledger),
               "--entry", entry["id"], "--actual", "2.0"])
    assert rc == 0
    rc = main(["budget", "summary", "--ledger", str(ledger)])
    assert rc == 0
    assert "$2.00 actual" in capsys.readouterr().out


def test_cli_pipeline_assets_checkpoint(tmp_path, capsys):
    assert main(["pipeline", "list"]) == 0
    assert "ai-short-film" in capsys.readouterr().out
    assert main(["pipeline", "validate", "stock-documentary"]) == 0
    capsys.readouterr()

    board_path = tmp_path / "board.json"
    board_path.write_text(json.dumps(_board(shots=2)), encoding="utf-8")
    ledger_path = tmp_path / "assets.json"
    assert main(["assets", "scaffold", "--board", str(board_path),
                 "--provider", "Kuaishou", "--model", "kling",
                 "-o", str(ledger_path)]) == 0
    capsys.readouterr()
    assert main(["assets", "validate", str(ledger_path)]) == 0
    capsys.readouterr()

    state_path = tmp_path / "state.json"
    assert main(["checkpoint", "init", "--state", str(state_path),
                 "--board", str(board_path)]) == 0
    capsys.readouterr()
    artifact = tmp_path / "shot1.mp4"
    artifact.write_bytes(b"bytes")
    assert main(["checkpoint", "start", "--state", str(state_path),
                 "shot-1"]) == 0
    assert main(["checkpoint", "done", "--state", str(state_path),
                 "shot-1", "--artifact", str(artifact)]) == 0
    capsys.readouterr()
    assert main(["checkpoint", "resume", "--state", str(state_path),
                 "--format", "json"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["done"] == ["shot-1"] and plan["next"] == "shot-2"


def test_cli_backends_json(capsys):
    assert main(["backends", "--kind", "stock", "--format", "json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert {r["name"] for r in rows} == {"stock-pexels", "stock-pixabay",
                                         "public-domain-archive"}


def test_mcp_production_tools(tmp_path):
    from promptforge.mcp_server import handle

    def call(name, args):
        resp = handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": name, "arguments": args}})
        assert "result" in resp, resp
        return resp["result"]["content"][0]["text"]

    plan = json.loads(call("estimate_budget",
                           {"board": _board(), "backend": "seedance"}))
    assert plan["total_usd"] > 0
    backends = json.loads(call("list_backends", {"kind": "video"}))
    assert any(b["name"] == "kling" for b in backends)
    info = json.loads(call("pipeline_info", {"name": "clip-factory"}))
    assert info["validation"]["ok"] is True
    assets = json.loads(call("check_assets", {"ledger": {
        "assets": [{"id": "c1", "type": "video", "source": "stock",
                    "usage": "slot"}]}}))
    assert assets["summary"]["publishable"] is False
    state = CheckpointState(path=tmp_path / "s.json")
    state.init_segments(["shot-1"])
    resume = json.loads(call("resume_plan",
                             {"state_path": str(tmp_path / "s.json")}))
    assert resume["resume"]["next"] == "shot-1"
