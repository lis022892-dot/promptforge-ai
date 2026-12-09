"""Motion catalog layer (v2.0): catalog shape, matching, look
consistency, fallback flagging, validation blocking, dry-run
integration and CLI wiring."""
import copy
import json

import pytest

from promptforge.core import make_storyboard
from promptforge.dryrun import dry_run
from promptforge.motion import (CATEGORIES, FALLBACKS, LOOKS,
                                MATCH_FLOOR, TEMPLATES, choose_look,
                                list_looks, list_templates,
                                match_motion, validate_motion_match)


def _tech_board():
    return make_storyboard(
        "a free local tool turns one line into a storyboard "
        "in seconds", total_seconds=30, shots=5, genre="tech")


# --- catalog shape -------------------------------------------------

def test_catalog_covers_six_categories_with_fallbacks():
    cats = {t["category"] for t in TEMPLATES.values()}
    assert cats == set(CATEGORIES)
    for cat in CATEGORIES:
        assert FALLBACKS[cat] in TEMPLATES
        assert TEMPLATES[FALLBACKS[cat]]["fallback"] is True
    assert len(TEMPLATES) >= 18


def test_looks_at_least_six_with_palettes():
    assert len(LOOKS) >= 6
    assert "ember-dark" in LOOKS
    for look in LOOKS.values():
        for key in ("bg", "fg", "accent"):
            assert look["palette"][key]
        assert look["typography"]["voice"]
        assert look["motion_feel"]["easing"]


def test_every_template_declares_production_contract():
    for t in TEMPLATES.values():
        assert t["required_fields"], t["id"]
        assert t["beats"], t["id"]
        assert t["keywords"], t["id"]
        low, high = t["duration_range"]
        assert 0 < low <= high
        assert t["motion"]["entrance"] and t["motion"]["exit"]


def test_list_helpers_filter_and_sort():
    assert [t["id"] for t in list_templates("hook-title")] == \
        sorted(t["id"] for t in list_templates("hook-title"))
    assert all(t["category"] == "data-chart"
               for t in list_templates("data-chart"))
    assert [lk["id"] for lk in list_looks()] == sorted(LOOKS)


# --- matching ------------------------------------------------------

def test_match_covers_every_shot_with_one_look():
    board = _tech_board()
    table = match_motion(board)
    assert table["summary"]["shots"] == len(board["shots"])
    assert {m["shot"] for m in table["matches"]} == \
        {s["index"] for s in board["shots"]}
    assert {m["look"] for m in table["matches"]} == {table["look"]}
    for m in table["matches"]:
        assert m["template_id"] in TEMPLATES
        assert m["reason"]
        assert m["required_fields"] == \
            TEMPLATES[m["template_id"]]["required_fields"]


def test_first_shot_lands_hook_last_shot_lands_cta():
    table = match_motion(_tech_board())
    assert table["matches"][0]["category"] == "hook-title"
    assert table["matches"][-1]["category"] == "end-cta"


def test_genre_affinity_picks_look_and_pin_overrides():
    look, reason = choose_look({"genre": "history"})
    assert look == "paper-ink"
    assert "history" in reason
    pinned, _ = choose_look({"genre": "history"}, "neon-grid")
    assert pinned == "neon-grid"
    table = match_motion(_tech_board(), look="clean-light")
    assert {m["look"] for m in table["matches"]} == {"clean-light"}


def test_no_genre_affinity_keeps_house_default_look():
    look, reason = choose_look({"genre": "asmr"})
    # asmr has an affinity (sunset-pop); a genre no look claims
    # must land on ember-dark, not the alphabetically first look.
    assert look == "sunset-pop"
    look, reason = choose_look({})
    assert look == "ember-dark"
    assert "house default" in reason
    look, _ = choose_look({"genre": "not-a-genre"})
    assert look == "ember-dark"


def test_unknown_look_and_empty_board_raise():
    with pytest.raises(ValueError):
        match_motion(_tech_board(), look="no-such-look")
    with pytest.raises(ValueError):
        match_motion({"shots": []})
    with pytest.raises(ValueError):
        match_motion("not a board")


def test_match_is_deterministic_and_does_not_mutate_board():
    board = _tech_board()
    before = copy.deepcopy(board)
    first = match_motion(board)
    second = match_motion(board)
    assert first == second
    assert board == before


def test_unmatchable_shot_gets_flagged_fallback():
    board = {
        "genre": "horror",
        "shots": [
            {"index": 1, "beat": "Reaction", "seconds": 42,
             "visual_prompt": "mist over a still lake at dawn",
             "voiceover_en": "", "note": ""},
            {"index": 2, "beat": "Reaction", "seconds": 42,
             "visual_prompt": "a corridor of closed doors",
             "voiceover_en": "", "note": ""},
            {"index": 3, "beat": "Reaction", "seconds": 42,
             "visual_prompt": "footprints ending mid-room",
             "voiceover_en": "", "note": ""},
        ],
    }
    table = match_motion(board)
    mid = table["matches"][1]
    assert mid["fallback"] is True
    assert mid["score"] < MATCH_FLOOR
    assert "fallback" in mid["reason"]
    assert mid["template_id"] == FALLBACKS[mid["category"]]
    assert table["summary"]["fallbacks"] >= 1
    # Fallback matches still validate clean.
    assert validate_motion_match(table, board) == []


def test_chinese_keywords_match():
    board = {
        "genre": "tech",
        "shots": [
            {"index": 1, "beat": "Hook", "seconds": 3,
             "visual_prompt": "免费工具一句话出分镜",
             "voiceover_en": "", "note": ""},
            {"index": 2, "beat": "Button", "seconds": 3,
             "visual_prompt": "点关注收藏链接",
             "voiceover_en": "", "note": ""},
        ],
    }
    table = match_motion(board)
    assert table["matches"][0]["template_id"] == "hook-promise-line"
    assert table["matches"][0]["fallback"] is False
    assert table["matches"][-1]["category"] == "end-cta"


def test_look_incompatible_template_is_penalized():
    # hook-big-number does not support paper-ink; with paper-ink
    # pinned, the hook slot must not silently take it.
    table = match_motion(_tech_board(), look="paper-ink")
    for m in table["matches"]:
        template = TEMPLATES[m["template_id"]]
        assert template["looks"] == "all" or \
            "paper-ink" in template["looks"] or m["fallback"]
    assert validate_motion_match(table, _tech_board()) == []


# --- validation ----------------------------------------------------

def test_validate_clean_table_passes():
    board = _tech_board()
    assert validate_motion_match(match_motion(board), board) == []


def test_validate_unknown_template_blocks():
    board = _tech_board()
    table = match_motion(board)
    table["matches"][0]["template_id"] = "no-such-template"
    findings = validate_motion_match(table, board)
    assert any(f["rule"] == "motion.template"
               and f["level"] == "error" for f in findings)


def test_validate_look_drift_blocks():
    board = _tech_board()
    table = match_motion(board)
    other = next(k for k in LOOKS if k != table["look"])
    table["matches"][1]["look"] = other
    findings = validate_motion_match(table, board)
    assert any(f["rule"] == "motion.look"
               and "drift" in f["msg"] for f in findings)


def test_validate_missing_required_fields_blocks():
    board = _tech_board()
    table = match_motion(board)
    table["matches"][0]["required_fields"] = []
    findings = validate_motion_match(table, board)
    assert any(f["rule"] == "motion.required" for f in findings)
    table = match_motion(board)
    table["matches"][0]["reason"] = ""
    findings = validate_motion_match(table, board)
    assert any(f["rule"] == "motion.required" for f in findings)


def test_validate_coverage_gaps_block():
    board = _tech_board()
    table = match_motion(board)
    table["matches"] = table["matches"][:-1]
    findings = validate_motion_match(table, board)
    assert any(f["rule"] == "motion.coverage" for f in findings)
    table = match_motion(board)
    table["matches"].append(dict(table["matches"][0]))
    findings = validate_motion_match(table, board)
    assert any(f["rule"] == "motion.coverage" for f in findings)


def test_validate_bad_shape_blocks():
    assert validate_motion_match("nope")[0]["rule"] == "motion.shape"
    assert validate_motion_match({"matches": []})[0]["rule"] == \
        "motion.shape"


# --- dry-run integration -------------------------------------------

def test_dry_run_motion_group_blocks_on_error():
    board = _tech_board()
    table = match_motion(board)
    table["matches"][0]["template_id"] = "ghost-template"
    report = dry_run(board=board, motion=table)
    assert report["ok"] is False
    assert any(f["rule"] == "motion.template"
               for f in report["findings"])


def test_dry_run_motion_group_clean_table_adds_no_errors():
    board = _tech_board()
    report = dry_run(board=board, motion=match_motion(board))
    assert not [f for f in report["findings"]
                if f["rule"].startswith("motion.")]


# --- CLI -----------------------------------------------------------

def test_cli_motion_match_list_looks(tmp_path, capsys):
    from promptforge.cli import main

    board_path = tmp_path / "board.json"
    board_path.write_text(
        json.dumps(_tech_board(), ensure_ascii=False),
        encoding="utf-8")
    out_path = tmp_path / "motion.json"
    assert main(["motion", "match", str(board_path),
                 "--out", str(out_path)]) == 0
    printed = capsys.readouterr().out
    assert "motion match: look=" in printed
    table = json.loads(out_path.read_text(encoding="utf-8"))
    assert table["summary"]["shots"] == 5

    assert main(["motion", "list", "--category", "data-chart"]) == 0
    assert "chart-bar-race" in capsys.readouterr().out
    assert main(["motion", "looks"]) == 0
    assert "ember-dark" in capsys.readouterr().out


def test_cli_motion_match_unknown_look_exits_2(tmp_path):
    from promptforge.cli import main

    board_path = tmp_path / "board.json"
    board_path.write_text(
        json.dumps(_tech_board(), ensure_ascii=False),
        encoding="utf-8")
    assert main(["motion", "match", str(board_path),
                 "--look", "nope"]) == 2


def test_cli_dry_run_motion_flag(tmp_path, capsys):
    from promptforge.cli import main

    board = _tech_board()
    board_path = tmp_path / "board.json"
    board_path.write_text(json.dumps(board, ensure_ascii=False),
                          encoding="utf-8")
    table = match_motion(board)
    table["matches"][0]["template_id"] = "ghost-template"
    motion_path = tmp_path / "motion.json"
    motion_path.write_text(json.dumps(table, ensure_ascii=False),
                           encoding="utf-8")
    code = main(["dry-run", str(board_path), "--motion",
                 str(motion_path), "--format", "json"])
    assert code == 1
    report = json.loads(capsys.readouterr().out)
    assert any(f["rule"] == "motion.template"
               for f in report["findings"])
