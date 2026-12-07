"""Storyboard grammar v2: the planner must produce boards that obey
professional shot-sequencing rules, and the validator must catch boards
that break them. Rules parameterised from film-school canon (Arijon,
Murch, StudioBinder continuity rules) — see
promptforge-research/film-grammar-round.md."""
import copy

from promptforge.core import (
    SIZE_BANDS, make_storyboard, validate_storyboard_grammar,
)

IDEAS = [
    "a boy rides a bicycle carrying a girl along the sea",
    "a swordsman duels in the rain",
    "a funny cat chef slips on a banana peel",
    "how to bake bread, a tutorial",
    "a detective in the rain",
]


def test_every_plan_is_grammar_clean():
    for idea in IDEAS:
        for shots in range(1, 11):
            for total in (10, 25, 60):
                board = make_storyboard(idea, total, shots, "short")
                assert board["grammar"]["problems"] == [], (idea, shots, total,
                                                            board["grammar"]["problems"])
                assert validate_storyboard_grammar(board) == []


def test_durations_sum_and_pacing_varies():
    board = make_storyboard(IDEAS[0], 25, 5, "short")
    durations = [s["seconds"] for s in board["shots"]]
    assert abs(sum(durations) - 25) < 0.11
    assert len(set(durations)) >= 3  # energy curve, not a metronome
    assert board["shots"][0]["seconds"] <= 3.0  # hook change within 3s
    assert durations[-1] == max(durations)  # payoff held longest


def test_tightening_arc_and_beauty_closeup():
    board = make_storyboard(IDEAS[0], 25, 7, "short")
    bands = [s["size_band"] for s in board["shots"]]
    assert len(set(bands)) >= 3
    beauty = [s for s in board["shots"] if s["is_beauty_closeup"]]
    assert len(beauty) == 1
    assert beauty[0]["beat"] == "Payoff"
    assert beauty[0]["seconds"] >= 1.5
    assert beauty[0]["shot_size"] in ("CU", "ECU")


def test_axis_lock_and_eyelines():
    board = make_storyboard(IDEAS[0], 25, 7, "short")
    assert board["axis"]["travel_direction"] == "left to right"
    for s in board["shots"]:
        assert s["screen_direction"] in ("left to right", "neutral (on-axis reset)")
        assert s["eyeline"]
    reaction = [s for s in board["shots"] if s["is_reaction"]][0]
    assert "frame-left" in reaction["eyeline"]  # opposed glance
    assert reaction["transition_in"]["type"] == "l_cut"


def test_seams_are_motivated_and_typed():
    board = make_storyboard(IDEAS[1], 25, 5, "short")
    for s in board["shots"][1:]:
        assert s["cut_reason"] in ("new_information", "reaction", "action_phase",
                                   "thought_completion", "rhythm", "eyeline")
        assert s["transition_in"]["type"] in ("j_cut", "l_cut", "match_cut",
                                              "dissolve", "hard_cut")
    for s in board["shots"]:
        cp = s["cut_point"]
        assert 33 <= cp["progress_pct"] <= 50
        assert 60 <= cp["action_overlap_pct"] <= 80
        assert cp["size_jump"] in ("default", "burst", "impact", "settle",
                                   "segment_bridge")
        # v1.5 prop state chain: the cut contract carries the chained
        # end state (holder is C01 while held, resting otherwise)
        assert cp["prop_state"] == s["end_prop_state"]
        assert cp["prop_state"]["holder"] == "C01" or \
            cp["prop_state"]["holder"].startswith("none")


def test_concrete_actions_not_placeholders():
    board = make_storyboard(IDEAS[0], 25, 5, "short")
    actions = {s["cut_point"]["action"] for s in board["shots"]}
    assert any("pedalling" in a for a in actions)
    assert not any(a.startswith("the hook action") for a in actions)


def test_validator_catches_violations():
    board = make_storyboard(IDEAS[0], 25, 5, "short")

    flipped = copy.deepcopy(board)
    flipped["shots"][1]["screen_direction"] = "right to left"
    assert any("screen direction" in p for p in validate_storyboard_grammar(flipped))

    jump = copy.deepcopy(board)
    jump["shots"][1]["size_band"] = jump["shots"][0]["size_band"]
    jump["shots"][1]["camera_angle_deg"] = jump["shots"][0]["camera_angle_deg"] + 5
    assert any("jump" in p for p in validate_storyboard_grammar(jump))

    metro = copy.deepcopy(board)
    for s in metro["shots"]:
        s["seconds"] = 5.0
    assert any("metronome" in p for p in validate_storyboard_grammar(metro))

    no_beauty = copy.deepcopy(board)
    for s in no_beauty["shots"]:
        s["is_beauty_closeup"] = False
    assert any("beauty" in p for p in validate_storyboard_grammar(no_beauty))

    bad_dissolve = copy.deepcopy(board)
    bad_dissolve["shots"][1]["transition_in"] = {"type": "dissolve"}
    assert any("dissolve" in p for p in validate_storyboard_grammar(bad_dissolve))

    late_cut = copy.deepcopy(board)
    late_cut["shots"][0]["cut_point"]["progress_pct"] = 90
    assert any("33-50%" in p for p in validate_storyboard_grammar(late_cut))


def test_move_specs_are_sealed():
    board = make_storyboard(IDEAS[0], 25, 5, "short")
    for s in board["shots"]:
        spec = s["move_spec"]
        assert spec["move"] and spec["start"] and spec["end"] and spec["invariant"]
        assert s["verb_task"] and s["rhythm"]


def test_spare_insert_and_situation_present():
    board = make_storyboard(IDEAS[0], 25, 5, "short")
    assert board["spare_insert"]["seconds"] == 1.5
    assert board["situation"]
