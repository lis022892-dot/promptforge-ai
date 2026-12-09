"""v2.2 QC additions: safe_area + upscale_plan checks (Karloeb0 round)."""
from promptforge.core import make_storyboard
from promptforge.qc import build_qc_checklist, evaluate_qc


def _kinds(report, shot=1):
    return [c["check"] for c in report["checks"] if c["shot"] == shot]


def test_safe_area_check_from_declaration():
    board = make_storyboard("a milk wave commercial", 10, 1, "short")
    board["shots"][0]["safe_area"] = "top 26% clean for typography"
    report = build_qc_checklist(board)
    assert "safe_area" in _kinds(report)
    check = [c for c in report["checks"] if c["check"] == "safe_area"][0]
    assert "top 26%" in check["instruction"]
    assert "post" in check["instruction"]  # fix route is post, not blind regen


def test_safe_area_check_from_prompt_keyword():
    board = make_storyboard("a product shot", 10, 1, "short")
    board["shots"][0]["visual_prompt"] += " clean top band, title-safe typography zone"
    report = build_qc_checklist(board)
    assert "safe_area" in _kinds(report)


def test_no_safe_area_check_when_undeclared():
    board = make_storyboard("a cat chef", 10, 1, "short")
    report = build_qc_checklist(board)
    assert "safe_area" not in _kinds(report)
    assert "upscale_plan" not in _kinds(report)


def test_upscale_plan_check_when_delivery_exceeds_source():
    board = make_storyboard("a seaside walk", 10, 1, "short")
    board["source_resolution"] = "704x1248"
    board["delivery_resolution"] = "1080x1920"
    report = build_qc_checklist(board)
    assert "upscale_plan" in _kinds(report)
    check = [c for c in report["checks"] if c["check"] == "upscale_plan"][0]
    assert check["expect"] == "704x1248 -> 1080x1920"
    assert "BEFORE" in check["instruction"]


def test_safe_area_fail_is_post_fix_not_regenerate():
    board = make_storyboard("a milk wave commercial", 10, 1, "short")
    board["shots"][0]["safe_area"] = "top 26% clean"
    report = build_qc_checklist(board)
    obs = {"shots": {"1": {c["check"]: "pass" for c in report["checks"]}}}
    obs["shots"]["1"]["safe_area"] = {"verdict": "fail",
                                      "note": "spray crosses the 26% line"}
    scored = evaluate_qc(board, obs)
    assert scored["summary"]["verdict"] == "post_fix"
    assert scored["summary"]["post_fix_shots"] == [1]
    assert scored["summary"]["regenerate_shots"] == []
