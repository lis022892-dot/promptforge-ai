"""Narrative beat layer (v1.7): spine fields, N1-N5 rules, SNAP
narrative state, seg1/seg2 Gap split, MCP/CLI surface.

The two reference structures are real: the seaside ride film (only
pictures, no change — must be caught by N3/N4) and the cafe morning
dialogue film (a small exchange that reframes — must pass).
"""
import copy
import json

import pytest

from promptforge.core import (make_continuation, make_storyboard,
                              validate_snapshot_chain, validate_state_chain)
from promptforge.narrative import (build_narrative, choose_shape,
                                   narrative_check, retell_sentence,
                                   sentence_units, text_similarity)


def _errors(report, rule=None):
    return [f for f in report["findings"]
            if f["severity"] == "error"
            and (rule is None or f["rule"] == rule)]


def _seaside_board():
    """The seaside ride as it was: scenery shots, no value change,
    no hook contract — pictures without change."""
    return {
        "title": "seaside ride", "genre": "healing", "total_seconds": 20,
        "narrative": {
            "story_sentence": "a boy rides a bicycle carrying a girl "
                              "along the sea",
            "shape": "kishotenketsu", "value_name": "closeness",
            "value_start": "0",
            "want": "a pleasant ride along the sea", "need": "",
            "obstacle": "", "reframe": "",
            "stakes": "the ride ends", "turn": "",
            "opening_image": "a boy rides a bicycle carrying a girl "
                             "along the sea",
            "final_image": "a boy rides a bicycle carrying a girl "
                           "along the sea",
            "hook": {"type": "visual", "open_loop": "", "close_beat": 3,
                     "first_frame_mid_action": False},
            "segment": "full", "turn_done": False, "setups": [],
        },
        "shots": [
            {"index": 1, "start": 0.0, "end": 10.0, "seconds": 10.0,
             "beat_role": "setup", "value_name": "closeness",
             "value_before": "0", "value_after": "0",
             "causal_link": "and_then", "info_gap": 0.0,
             "open_question": "", "setup_ref": "", "payoff_ref": "",
             "micro_reward": "", "micro_reward_times": [],
             "obstacle_intro": False},
            {"index": 2, "start": 10.0, "end": 15.0, "seconds": 5.0,
             "beat_role": "attempt", "value_name": "closeness",
             "value_before": "0", "value_after": "0",
             "causal_link": "and_then", "info_gap": 0.0,
             "open_question": "", "setup_ref": "", "payoff_ref": "",
             "micro_reward": "", "micro_reward_times": [],
             "obstacle_intro": False},
            {"index": 3, "start": 15.0, "end": 20.0, "seconds": 5.0,
             "beat_role": "attempt", "value_name": "closeness",
             "value_before": "0", "value_after": "0",
             "causal_link": "and_then", "info_gap": 0.0,
             "open_question": "", "setup_ref": "", "payoff_ref": "",
             "micro_reward": "", "micro_reward_times": [],
             "obstacle_intro": False},
        ],
    }


def _cafe_board():
    """The cafe morning film: he remarks on the light, she reveals
    she comes early for it — a small reframe that closes the loop."""
    return {
        "title": "cafe morning", "genre": "healing", "total_seconds": 11,
        "narrative": {
            "story_sentence": "a girl at a cafe: an ordinary morning "
                              "turns — the light was the point",
            "shape": "kishotenketsu", "value_name": "closeness",
            "value_start": "-",
            "want": "a girl wants one shared, unhurried moment",
            "need": "underneath, a girl needs to be quietly accompanied",
            "obstacle": "",
            "reframe": "the morning light she arrives early for is "
                       "the real subject of the scene",
            "stakes": "if it fails, the morning ends with the distance "
                      "still between them",
            "turn": "her reply reveals she comes early for this light",
            "opening_image": "a girl alone with her coffee in morning "
                             "light, a man across the table",
            "final_image": "a girl and a man sharing the morning light "
                           "she came early for",
            "hook": {"type": "mid_action",
                     "open_loop": "why does she come early?",
                     "close_beat": 3, "first_frame_mid_action": True},
            "segment": "full", "turn_done": True, "setups": ["S1"],
        },
        "shots": [
            {"index": 1, "start": 0.0, "end": 4.0, "seconds": 4.0,
             "beat_role": "hook", "value_name": "closeness",
             "value_before": "-", "value_after": "-",
             "causal_link": "therefore", "info_gap": 0.8,
             "open_question": "why does she come early?",
             "setup_ref": "S1", "payoff_ref": "",
             "micro_reward": "morning light on the table",
             "micro_reward_times": [0.8], "obstacle_intro": False},
            {"index": 2, "start": 4.0, "end": 8.0, "seconds": 4.0,
             "beat_role": "turn", "value_name": "closeness",
             "value_before": "-", "value_after": "+",
             "causal_link": "but", "info_gap": 0.3,
             "open_question": "the answer is arriving",
             "setup_ref": "", "payoff_ref": "",
             "micro_reward": "her reply lands",
             "micro_reward_times": [5.2], "obstacle_intro": False},
            {"index": 3, "start": 8.0, "end": 11.0, "seconds": 3.0,
             "beat_role": "final_image", "value_name": "closeness",
             "value_before": "+", "value_after": "+",
             "causal_link": "therefore", "info_gap": 0.0,
             "open_question": "", "setup_ref": "",
             "payoff_ref": "S1",
             "micro_reward": "shared light, kettle clicks off",
             "micro_reward_times": [9.0], "obstacle_intro": False},
        ],
    }


# --- builder ---------------------------------------------------------------

def test_shape_selection():
    assert choose_shape("a quiet morning", "healing", 25, 5) == "kishotenketsu"
    assert choose_shape("a duel", "epic", 25, 5) == "spine"
    assert choose_shape("a duel", "epic", 10, 2) == "single_reversal"
    assert choose_shape("a duel", "epic", 60, 8) == "story_circle"
    assert choose_shape("黄昏海边骑行", "general", 20, 3) == "kishotenketsu"


def test_generated_board_carries_full_narrative():
    board = make_storyboard("a lone swordsman duels at dawn on a cliff",
                            total_seconds=25, shots=5, genre="epic")
    nv = board["narrative"]
    for key in ("story_sentence", "shape", "want", "need", "obstacle",
                "stakes", "turn", "opening_image", "final_image", "hook"):
        assert nv[key], key
    assert sentence_units(nv["story_sentence"]) <= 60
    assert nv["hook"]["open_loop"] and nv["hook"]["first_frame_mid_action"]
    for shot in board["shots"]:
        assert shot["beat_role"]
        assert shot["value_before"] in "+-0"
        assert shot["causal_link"] in ("therefore", "but", "and_then")
    report = narrative_check(board)
    assert report["verdict"] == "pass", report["findings"]
    assert report["score"] == 100


@pytest.mark.parametrize("genre,idea", [
    ("epic", "a lone swordsman duels at dawn on a cliff"),
    ("healing", "a boy rides a bicycle carrying a girl along the sea"),
    ("comedy", "a chef juggles eggs in a tiny kitchen"),
    ("horror", "a girl walks a dark corridor with a candle"),
    ("dance", "a dancer in white performs a classical dance"),
    ("sports", "a sprinter explodes off the blocks"),
])
@pytest.mark.parametrize("seconds,shots", [(15, 2), (15, 3), (25, 5),
                                           (30, 3), (60, 8), (10, 1)])
def test_generated_boards_pass_narrative_gate(genre, idea, seconds, shots):
    board = make_storyboard(idea, total_seconds=seconds, shots=shots,
                            genre=genre)
    report = narrative_check(board)
    assert not report["blocked"], (genre, seconds, shots, report["findings"])
    assert report["score"] >= 90


def test_kishotenketsu_has_reframe_not_obstacle():
    board = make_storyboard("a girl drinks coffee in morning light",
                            total_seconds=20, shots=3, genre="healing")
    nv = board["narrative"]
    assert nv["shape"] == "kishotenketsu"
    assert nv["reframe"] and nv["obstacle"] == ""
    assert not _errors(narrative_check(board))


def test_snap_chain_carries_narrative_state():
    board = make_storyboard("a lone swordsman duels at dawn",
                            total_seconds=25, shots=5, genre="epic")
    assert validate_state_chain(board) == []
    assert validate_snapshot_chain(board) == []
    first, last = board["shots"][0], board["shots"][-1]
    assert first["start_state"]["value_charge"] == "-"
    assert last["end_state"]["value_charge"] == "+"
    assert last["end_state"]["want_progress"] > \
        first["start_state"]["want_progress"]
    assert board["tail_frame"]["narrative"]["turn_done"] is True


def test_seg1_ends_with_gap_open_seg2_closes_it():
    seg1 = make_storyboard("a lone swordsman duels at dawn on a cliff",
                           total_seconds=15, shots=3, genre="epic",
                           narrative_segment="seg1")
    assert [s["beat_role"] for s in seg1["shots"]] == \
        ["hook", "want", "obstacle"]
    r1 = narrative_check(seg1)
    assert not r1["blocked"]
    assert seg1["shots"][-1]["value_after"] == "-"
    assert seg1["shots"][-1]["open_question"]

    seg2 = make_continuation(seg1, "the swordsman commits to the "
                                   "final strike",
                             total_seconds=15, shots=3)
    assert [s["beat_role"] for s in seg2["shots"]] == \
        ["turn", "payoff", "final_image"]
    r2 = narrative_check(seg2)
    assert r2["verdict"] == "pass", r2["findings"]
    assert 0.40 <= r2["metrics"]["turn_position_pct"] <= 0.75
    assert seg2["shots"][0]["start_state"] == seg1["shots"][-1]["end_state"]


def test_continuation_after_completed_turn():
    full = make_storyboard("a lone swordsman duels at dawn",
                           total_seconds=25, shots=5, genre="epic")
    cont = make_continuation(full, "the swordsman sheathes the sword",
                             total_seconds=15, shots=3)
    report = narrative_check(cont)
    assert not report["blocked"], report["findings"]
    assert cont["shots"][0]["value_before"] == "+"


# --- reference structures ----------------------------------------------------

def test_seaside_counterexample_is_caught_by_n3_n4():
    report = narrative_check(_seaside_board())
    assert report["blocked"]
    assert _errors(report, "N3"), report["findings"]
    assert _errors(report, "N4"), report["findings"]
    assert report["metrics"]["dead_shots"] == [2, 3]
    assert report["score"] < 60


def test_cafe_positive_passes():
    report = narrative_check(_cafe_board())
    assert not report["blocked"], report["findings"]
    assert report["verdict"] in ("pass", "warnings")
    assert report["metrics"]["mirror_ok"] is True


def test_missing_narrative_block_is_guidance_not_crash():
    board = make_storyboard("a lone swordsman duels at dawn",
                            total_seconds=25, shots=5, genre="epic")
    del board["narrative"]
    report = narrative_check(board)
    assert report["verdict"] == "no_narrative"
    assert report["score"] is None
    assert "regenerate" in report["findings"][0]["message"]


# --- N1-N5 unit cases ---------------------------------------------------------

def _board():
    return make_storyboard("a lone swordsman duels at dawn on a cliff",
                           total_seconds=25, shots=5, genre="epic")


def test_n1_missing_spine_field_fails():
    board = _board()
    board["narrative"]["obstacle"] = ""
    assert _errors(narrative_check(board), "N1")


def test_n1_copypasted_spine_fails():
    board = _board()
    board["narrative"]["turn"] = board["narrative"]["want"]
    assert _errors(narrative_check(board), "N1")


def test_n1_similarity_measure():
    assert text_similarity("the cat sleeps", "the cat sleeps") == 1.0
    assert text_similarity("the cat sleeps", "a sword falls") < 0.8


def test_n2_turn_too_early_fails():
    board = _board()
    shots = board["shots"]
    turn = next(s for s in shots if s["beat_role"] == "turn")
    turn["beat_role"] = "attempt"
    turn["value_after"] = turn["value_before"]
    shots[1]["beat_role"] = "turn"
    shots[1]["value_before"], shots[1]["value_after"] = "-", "+"
    assert _errors(narrative_check(board), "N2")


def test_n2_two_turns_fail():
    board = _board()
    board["shots"][1]["beat_role"] = "turn"
    assert _errors(narrative_check(board), "N2")


def test_n2_turn_without_flip_fails():
    board = _board()
    turn = next(s for s in board["shots"] if s["beat_role"] == "turn")
    turn["value_after"] = turn["value_before"]
    assert _errors(narrative_check(board), "N2")


def test_n3_one_dead_shot_warns_two_block():
    board = _board()
    shot = board["shots"][1]
    shot["causal_link"] = "and_then"
    shot["value_after"] = shot["value_before"]
    report = narrative_check(board)
    assert not _errors(report, "N3")
    assert any(f["rule"] == "N3" and f["severity"] == "warning"
               for f in report["findings"])
    shot2 = board["shots"][2]
    shot2["causal_link"] = "and_then"
    shot2["value_after"] = shot2["value_before"]
    assert _errors(narrative_check(board), "N3")


def test_n3_mirror_without_shared_subject_fails():
    board = _board()
    board["narrative"]["final_image"] = "an empty road under grey skies"
    assert _errors(narrative_check(board), "N3")


def test_n4_unclosed_loop_fails():
    board = _board()
    for s in board["shots"]:
        s["payoff_ref"] = ""
    assert _errors(narrative_check(board), "N4")


def test_n4_late_first_reward_fails():
    board = _board()
    for s in board["shots"]:
        s["micro_reward_times"] = [t + 4.0 for t in s["micro_reward_times"]]
    assert _errors(narrative_check(board), "N4")


def test_n5_orphan_setup_warns_unearned_payoff_blocks():
    board = _board()
    board["shots"][1]["setup_ref"] = "S9"
    report = narrative_check(board)
    assert any(f["rule"] == "N5" and f["severity"] == "warning"
               for f in report["findings"])
    board2 = _board()
    board2["shots"][3]["payoff_ref"] = "S7"
    assert _errors(narrative_check(board2), "N5")


def test_n5_causal_ratio_fails():
    board = _board()
    for s in board["shots"][1:]:
        s["causal_link"] = "and_then"
    assert _errors(narrative_check(board), "N5")


def test_n5_reward_gap_warns():
    board = _board()
    board["shots"][1]["micro_reward_times"] = []
    board["shots"][1]["micro_reward"] = ""
    board["shots"][2]["micro_reward_times"] = []
    board["shots"][2]["micro_reward"] = ""
    report = narrative_check(board)
    assert any(f["rule"] == "N5" and f["severity"] == "warning"
               and "gap" in f["message"] for f in report["findings"])


# --- surfaces ------------------------------------------------------------------

def test_auto_package_manifest_carries_narrative():
    from promptforge.auto import build_auto_package

    result = build_auto_package("a lone swordsman duels at dawn",
                                seconds=25, write=False)
    nv = result["manifest"]["narrative"]
    assert nv["score"] == 100 and nv["blocked"] is False
    assert "Narrative: 100/100" in result["summary"]
    assert "## Narrative (N1-N5 beat layer)" in result["files"]["MANIFEST.md"]
    assert "Narrative beat:" in result["files"]["shots/shot-01.txt"]
    assert all(r["lint_score"] == 18
               for r in result["manifest"]["shot_reports"])


def test_mcp_narrative_check_tool():
    from promptforge.mcp_server import handle

    board = _board()
    resp = handle({"method": "tools/call", "id": 1,
                   "params": {"name": "narrative_check",
                              "arguments": {"board": board}}})
    report = json.loads(resp["result"]["content"][0]["text"])
    assert report["score"] == 100
    resp = handle({"method": "tools/call", "id": 2,
                   "params": {"name": "narrative_check",
                              "arguments": {"board_json": json.dumps(board)}}})
    assert json.loads(resp["result"]["content"][0]["text"])["verdict"] == "pass"


def test_cli_narrative_check_file_and_dir(tmp_path):
    from promptforge.cli import main

    board = _board()
    path = tmp_path / "board.json"
    path.write_text(json.dumps(board), encoding="utf-8")
    assert main(["narrative-check", str(path)]) == 0
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")
    assert main(["narrative-check", str(pkg), "--format", "json"]) == 0
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(_seaside_board()), encoding="utf-8")
    assert main(["narrative-check", str(bad)]) == 1


def test_retell_sentence_uses_spine():
    board = _board()
    retell = retell_sentence(board["narrative"])
    assert "wants" in retell and "but" in retell
    assert board["narrative"]["final_image"][:20] in retell
