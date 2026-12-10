"""v2.2 QC additions: safe_area + upscale_plan checks (Karloeb0 round).

v2.3 additions (okapi 18-repo round): the first_frame check
judges frame 1 as the feed thumbnail, and the review sampling
plan mandates a t=0 pick plus a mid-shot pause-frame pick.
"""
from promptforge.core import make_storyboard
from promptforge.qc import (build_qc_checklist, evaluate_qc,
                            review_sampling_plan)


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


def test_first_frame_check_judges_thumbnail():
    board = make_storyboard("a cat chef", 10, 1, "short")
    report = build_qc_checklist(board)
    check = [c for c in report["checks"] if c["check"] == "first_frame"][0]
    text = check["instruction"]
    assert "thumbnail" in text
    assert "mid-action" in text  # original snapshot contract kept
    assert "subject" in text and "hook" in text
    assert "without motion" in text  # frozen readability criterion
    # still one first_frame check per shot — the 18-item QC
    # contract gains no new check kinds in v2.3
    assert _kinds(report).count("first_frame") == 1


def test_sampling_plan_mandates_t0_and_midshot():
    board = {"shots": [
        {"index": 1, "start": 0.0, "end": 4.0, "seconds": 4.0,
         "cut_point": {"progress_pct": 40}},
        {"index": 2, "start": 4.0, "end": 9.0, "seconds": 5.0,
         "cut_point": {"progress_pct": 45}},
    ]}
    plan = review_sampling_plan(board)
    frames = plan["frames"]
    t0 = [f for f in frames if f["time_s"] == 0.0]
    assert t0 and "首帧缩略图" in t0[0]["why"]
    mids = [f for f in frames if "暂停帧人作感" in f["why"]]
    assert {f["shot"] for f in mids} == {1, 2}  # every shot, not only beauty
    assert 2.0 in [f["time_s"] for f in mids]  # shot 1 midpoint
    assert any("thumbnail" in q for q in plan["questions"])
    assert any("paused" in q for q in plan["questions"])
