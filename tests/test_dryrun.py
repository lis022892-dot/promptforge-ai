"""Compilation dry run (v1.9): one battery, one release semantics.

Method adapted from LuoJiangYong/muse-video-skill's compilation
validation (MIT — method studied, code original): dialect limits,
the 18-item lint, the static-word ban, continuity contracts, the
N1-N5 narrative gate, required fields, the asset ledger and
subtitle mounts run as one gate; any error-level finding blocks
generation, warnings only report. These tests pin the good board
passing and each bad-board class being caught by its own rule
group.
"""
import copy

import pytest

from promptforge.cinematic import build_cinematic_prompt
from promptforge.core import make_storyboard
from promptforge.dryrun import dry_run, format_dry_run

IDEA = "a lighthouse keeper watches a storm roll in"


def _good_board():
    return make_storyboard(IDEA, total_seconds=15, shots=3)


def _good_prompts(board):
    return [build_cinematic_prompt(IDEA, genre="epic", duration=5)
            for _ in board["shots"]]


def _errors(report, prefix=None):
    return [f for f in report["findings"] if f["level"] == "error"
            and (prefix is None or f["rule"].startswith(prefix))]


def test_good_board_and_prompts_pass():
    board = _good_board()
    report = dry_run(board=board, prompts=_good_prompts(board),
                     target="seedance")
    assert report["ok"], format_dry_run(report)
    assert report["findings"] == []
    assert report["scores"] == {"lint_min": 18, "narrative": 100}
    assert report["summary"]["errors"] == 0
    assert report["summary"]["shots_checked"] == 3
    assert report["summary"]["prompts_checked"] == 3


def test_good_board_passes_with_no_target():
    board = _good_board()
    report = dry_run(board=board, prompts=_good_prompts(board))
    assert report["ok"], format_dry_run(report)


def test_board_only_strict_lint_blocks_sketch_prompts():
    # Storyboard visual_prompts are sketches, not compiled prompts:
    # strict lint must refuse them, non-strict only warns.
    board = _good_board()
    strict = dry_run(board=board)
    assert not strict["ok"]
    assert _errors(strict, "lint.")
    assert strict["scores"]["lint_min"] < 18
    lax = dry_run(board=board, strict_lint=False)
    assert lax["ok"]
    assert [f for f in lax["findings"] if f["rule"] == "lint.score"
            and f["level"] == "warning"]


def test_missing_shot_field_is_required_error():
    board = _good_board()
    del board["shots"][1]["camera"]
    board["shots"][0]["cut_point"] = {}
    report = dry_run(board=board, prompts=_good_prompts(board))
    assert not report["ok"]
    errs = _errors(report, "required.")
    assert {f["shot"] for f in errs} == {1, 2}
    assert any("camera" in f["msg"] for f in errs)


def test_missing_board_fields_are_required_errors():
    board = _good_board()
    board["genre"] = ""
    board["total_seconds"] = 0
    report = dry_run(board=board, prompts=_good_prompts(board))
    assert not report["ok"]
    msgs = " ".join(f["msg"] for f in _errors(report, "required."))
    assert "genre" in msgs and "total_seconds" in msgs


def test_static_wording_is_caught_and_not_rewritten():
    board = _good_board()
    prompts = _good_prompts(board)
    prompts[0] += " The keeper stands motionless in a frozen pose."
    report = dry_run(board=board, prompts=prompts)
    assert not report["ok"]
    errs = _errors(report, "static.")
    assert errs and all(f["shot"] == 1 for f in errs)
    assert any("motionless" in f["msg"] for f in errs)
    assert all(f["fix"] for f in errs)
    # detection only: the caller's prompt is untouched
    assert "motionless" in prompts[0]


def test_dialect_over_limit_is_error():
    board = _good_board()
    # The full cinematic prompt is ~3.7k chars: over Kling's 2,500 cap.
    report = dry_run(board=board, prompts=_good_prompts(board),
                     target="kling")
    assert not report["ok"]
    errs = _errors(report, "dialect.")
    assert any("2,500" in f["msg"] or "2500" in f["msg"] for f in errs)


def test_unknown_target_is_dialect_error_not_crash():
    report = dry_run(prompts=["a short prompt"], target="runway",
                     strict_lint=False)
    assert not report["ok"]
    assert _errors(report, "dialect.unknown_target")


def test_narrative_blocked_board_is_error():
    board = _good_board()
    board["narrative"]["want"] = ""
    board["narrative"]["turn"] = ""
    report = dry_run(board=board, prompts=_good_prompts(board))
    assert not report["ok"]
    assert _errors(report, "narrative.")
    assert report["scores"]["narrative"] is not None


def test_board_without_narrative_block_is_error():
    board = _good_board()
    del board["narrative"]
    report = dry_run(board=board, prompts=_good_prompts(board))
    assert not report["ok"]
    assert _errors(report, "narrative.")
    assert report["scores"]["narrative"] is None


def test_broken_state_chain_is_continuity_error():
    board = _good_board()
    board["shots"][1]["start_state"] = dict(
        board["shots"][1]["start_state"], posture="teleported")
    report = dry_run(board=board, prompts=_good_prompts(board))
    assert not report["ok"]
    assert _errors(report, "continuity.state_chain")


def test_orphan_subtitle_is_error_and_mounted_one_passes():
    board = _good_board()
    board["subtitles"] = [{"panel_id": "shot-99", "text": "lost"}]
    report = dry_run(board=board, prompts=_good_prompts(board))
    assert not report["ok"]
    assert _errors(report, "subtitle.orphan")

    board["subtitles"] = [{"shot": 2, "text": "the storm arrives"},
                          {"panel_id": "shot-1", "text": "dusk"}]
    report = dry_run(board=board, prompts=_good_prompts(board))
    assert report["ok"], format_dry_run(report)


def test_subtitles_absent_skips_group():
    board = _good_board()
    assert "subtitles" not in board
    report = dry_run(board=board, prompts=_good_prompts(board))
    assert not [f for f in report["findings"]
                if f["rule"].startswith("subtitle.")]


def test_ledger_errors_block_and_clean_ledger_passes():
    board = _good_board()
    bad_ledger = {"assets": [{
        "id": "a1", "type": "video", "source": "stock",
        "usage": "shot 1"}]}  # no license/provider/original_url
    report = dry_run(board=board, prompts=_good_prompts(board),
                     ledger=bad_ledger)
    assert not report["ok"]
    assert _errors(report, "assets.")

    good_ledger = {"assets": [{
        "id": "a1", "type": "video", "source": "stock",
        "usage": "shot 1", "license": "Pexels License",
        "provider": "Pexels", "original_url": "https://example.com/a1"}]}
    report = dry_run(board=board, prompts=_good_prompts(board),
                     ledger=good_ledger)
    assert report["ok"], format_dry_run(report)


def test_prompts_only_run_and_dict_prompts():
    prompt = build_cinematic_prompt(IDEA, genre="epic", duration=5)
    report = dry_run(prompts=[{"text": prompt}, {"visual_prompt": prompt}])
    assert report["ok"], format_dry_run(report)
    assert report["scores"]["narrative"] is None
    assert report["summary"]["prompts_checked"] == 2


def test_nothing_to_check_is_error():
    report = dry_run()
    assert not report["ok"]
    assert _errors(report, "required.input")
    assert report["scores"] == {"lint_min": None, "narrative": None}


def test_findings_shape_and_input_not_mutated():
    board = _good_board()
    del board["shots"][0]["camera"]
    snapshot = copy.deepcopy(board)
    report = dry_run(board=board, prompts=_good_prompts(board))
    assert board == snapshot
    for f in report["findings"]:
        assert set(f) == {"level", "rule", "shot", "msg", "fix"}
        assert f["level"] in ("error", "warning")
        assert f["rule"].split(".")[0] in (
            "dialect", "lint", "static", "continuity", "narrative",
            "required", "assets", "subtitle")


def test_format_dry_run_human_text():
    board = _good_board()
    ok_text = format_dry_run(
        dry_run(board=board, prompts=_good_prompts(board)))
    assert ok_text.startswith("dry run: PASS")
    assert "✓" in ok_text

    board["shots"][0]["visual_prompt"] = ""
    fail_text = format_dry_run(
        dry_run(board=board, prompts=_good_prompts(board)))
    assert fail_text.startswith("dry run: FAIL")
    assert "✗ [required.shot_field] shot 1" in fail_text
    assert "blocked" in fail_text
