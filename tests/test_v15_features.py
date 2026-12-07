"""v1.5: prop state chain, asset_refs consistency, force-sequence
override, Python continuation parity (character lock / light
inheritance / tail-frame reference), and the dance genre pack.

The prop and asset_refs validators exist because of a real measured
failure: the fixed-mug sample shipped shot 2 naming P01 in its cut
contract while asset_refs omitted it, and the mug had no structured
state at all. These tests pin the bug class shut.
"""
import copy
import json

import pytest

from promptforge.auto import build_auto_package
from promptforge.character import (
    FORCE_PRESETS, make_character_sheet, resolve_force_sequence,
)
from promptforge.cinematic import (
    GENRE_PACKS, build_cinematic_json, build_cinematic_prompt, lint_prompt,
)
from promptforge.core import (
    make_continuation, make_storyboard, named_asset_ids, prop_arc,
    validate_asset_refs, validate_continuation, validate_dance,
    validate_prop_chain, validate_storyboard_grammar,
)

SEA = "a boy rides a bicycle carrying a girl along the sea"
DANCE_IDEA = "a young woman in a flowing white skirt dances ballet-modern in soft window light"


# --- prop state chain -----------------------------------------------------

def test_prop_arc_rest_pickup_putback():
    states = prop_arc(["Hook", "Build", "Detail", "Turn", "Payoff"])
    holders = [(s["start"]["holder"], s["end"]["holder"]) for s in states]
    assert holders[0][1].startswith("none")          # hook: rests
    assert holders[1] == (holders[1][0], "C01")      # build: picked up
    assert holders[1][0].startswith("none")
    assert holders[-1][1].startswith("none")        # payoff: put back
    assert "set back down" in states[-1]["action"]
    # chain continuity by construction
    for prev, nxt in zip(states, states[1:]):
        assert nxt["start"] == prev["end"]


def test_fixed_prop_holds_one_state():
    board = make_storyboard("two people talk at a table", 15, 3, "youtube",
                            prop="the red mug", prop_fixed=True)
    states = {json.dumps(s["start_prop_state"], sort_keys=True)
              for s in board["shots"]}
    assert len(states) == 1
    assert board["prop_lock"] == {"prop": "P01", "label": "the red mug",
                                  "fixed": True}
    assert board["grammar"]["problems"] == []
    for s in board["shots"]:
        assert "Prop lock @P01: the red mug — fixed at its anchor" \
            in s["visual_prompt"]
        assert s["cut_point"]["prop_state"] == s["end_prop_state"]


def test_prop_validator_catches_teleport():
    board = make_storyboard(SEA, 25, 5, "short")
    broken = copy.deepcopy(board)
    broken["shots"][2]["start_prop_state"]["position"] = "on the floor"
    problems = validate_prop_chain(broken)
    assert any("teleport" in p or "across the cut" in p for p in problems)


def test_prop_validator_catches_unshown_change_and_contract_drift():
    board = make_storyboard(SEA, 25, 5, "short")
    broken = copy.deepcopy(board)
    # state changes inside the shot but the action says none
    broken["shots"][0]["end_prop_state"] = dict(
        broken["shots"][0]["end_prop_state"], condition="cracked")
    broken["shots"][0]["prop_action"] = "none — nothing happens"
    problems = validate_prop_chain(broken)
    assert any("no on-screen prop action" in p for p in problems)
    assert any("cut contract" in p for p in problems)


def test_prop_validator_catches_fixed_prop_moving():
    board = make_storyboard("two people talk at a table", 15, 3, "youtube",
                            prop="the red mug", prop_fixed=True)
    broken = copy.deepcopy(board)
    broken["shots"][1]["start_prop_state"] = dict(
        broken["shots"][1]["start_prop_state"], position="moved left")
    broken["shots"][1]["end_prop_state"] = dict(
        broken["shots"][1]["start_prop_state"])
    problems = validate_prop_chain(broken)
    assert any("fixed prop moved" in p for p in problems)


def test_prop_lock_line_in_cinematic_and_auto():
    out = build_cinematic_prompt("two people at a table", genre="healing",
                                 prop="the red mug", prop_fixed=True)
    assert "Prop lock @P01: the red mug — fixed at its anchor" in out
    assert lint_prompt(out)["score"] == 18
    shot2 = build_cinematic_prompt("two people at a table", genre="healing",
                                   prop="the red mug", shot=2)
    # shot 2 opens resting (the pick-up happens inside it); shot 3
    # opens held
    assert "rests at its anchor, untouched" in shot2
    shot3 = build_cinematic_prompt("two people at a table", genre="healing",
                                   prop="the red mug", shot=3)
    assert "stays in C01's hand" in shot3
    result = build_auto_package("two people at a table, a red mug between them",
                                prop="the red mug", prop_fixed=True,
                                write=False)
    assert "Prop lock @P01: the red mug" in result["files"]["shots/shot-01.txt"]
    assert result["manifest"]["prop_lock"]["fixed"] is True


# --- asset_refs consistency ------------------------------------------------

def test_asset_refs_derived_complete():
    board = make_storyboard(SEA, 25, 5, "short")
    for s in board["shots"]:
        assert s["asset_refs"] == ["C01", "S01", "P01"]
        assert named_asset_ids(s) == s["asset_refs"]
    assert validate_asset_refs(board) == []


def test_asset_refs_validator_catches_the_mug_bug():
    """The exact v1.4.1 sample bug: shot names P01, refs omit it."""
    board = make_storyboard("two people talk at a table", 15, 3, "youtube",
                            prop="the red mug", prop_fixed=True)
    broken = copy.deepcopy(board)
    broken["shots"][1]["asset_refs"] = ["C01", "S01"]
    problems = validate_asset_refs(broken)
    assert any("asset_refs misses P01" in p for p in problems)
    assert any("asset_refs misses P01" in p
               for p in validate_storyboard_grammar(broken))


def test_asset_refs_validator_catches_unknown_id():
    board = make_storyboard(SEA, 15, 3, "short")
    broken = copy.deepcopy(board)
    broken["shots"][0]["asset_refs"] = ["C01", "S01", "P01", "X99"]
    assert any("unknown asset X99" in p for p in validate_asset_refs(broken))


# --- force-sequence override ----------------------------------------------

def test_force_presets_resolve():
    assert resolve_force_sequence("wrist").startswith("wrist first")
    assert resolve_force_sequence("hips").startswith("hips first")
    assert resolve_force_sequence("breath").startswith("breath first")
    assert resolve_force_sequence("custom", "tail first: tail -> spine") \
        == "tail first: tail -> spine"
    assert resolve_force_sequence("custom", "") == FORCE_PRESETS["ground"]
    assert resolve_force_sequence("nonsense") == FORCE_PRESETS["ground"]


def test_character_sheet_carries_force_choice():
    sheet = make_character_sheet("Kael", "scarred swordsman", "black coat",
                                 force_sequence="wrist")
    assert sheet["force_sequence"] == "wrist"
    assert "wrist first" in sheet["consistency_lock_prompt"]
    assert sheet["action_signature"]["force_sequence"].startswith("wrist first")


def test_storyboard_force_override_and_inheritance():
    b1 = make_storyboard("a swordsman draws his blade in the rain", 25, 5,
                         "short", force_sequence="wrist")
    assert b1["action_signature"]["force_sequence"].startswith("wrist first")
    assert "wrist first" in b1["shots"][0]["visual_prompt"]
    b2 = make_continuation(b1, "the opponent answers", 15, 3)
    assert b2["action_signature"] == b1["action_signature"]
    assert b2["grammar"]["continuation_problems"] == []
    broken = copy.deepcopy(b2)
    broken["action_signature"]["force_sequence"] = FORCE_PRESETS["ground"]
    assert any("action signature changed" in p
               for p in validate_continuation(b1, broken))


def test_auto_wrist_force_reaches_shot_prompts():
    result = build_auto_package("a swordsman draws his blade in the rain",
                                force_sequence="wrist", write=False)
    assert "wrist first" in result["files"]["shots/shot-01.txt"]
    assert result["manifest"]["force_sequence"]["preset"] == "wrist"
    assert all(r["lint_score"] == 18
               for r in result["manifest"]["shot_reports"])


# --- continuation parity ---------------------------------------------------

def test_continuation_inherits_lock_lights_prop_and_reference_frame():
    b1 = make_storyboard(SEA, 25, 5, "short")
    # no character given anywhere: segment 1 locks the idea itself
    assert b1["character_lock"] == SEA
    b2 = make_continuation(b1, "they stop at a small seaside café", 15, 3)
    assert b2["grammar"]["continuation_problems"] == []
    assert b2["character_lock"] == b1["character_lock"]
    assert b2["lights"] == b1["lights"]
    assert b2["prop_lock"] == b1["prop_lock"]
    assert b2["shots"][0]["start_prop_state"] == \
        b1["shots"][-1]["end_prop_state"]
    prompt = b2["shots"][0]["visual_prompt"]
    assert "same character as the previous segment's final frame" in prompt
    assert "Reference frame: generate this segment image-to-video" in prompt
    assert "SNAP-05" in prompt


def test_continuation_time_skip_keeps_key_light():
    b1 = make_storyboard(SEA, 25, 5, "short")
    b2 = make_continuation(b1, "the next morning, the same road", 15, 3,
                           time_skip=True)
    assert b2["grammar"]["continuation_problems"] == []
    assert b2["lights"]["key"] == b1["lights"]["key"]
    assert "time has passed" in b2["lights"]["setting"]


def test_continuation_validator_catches_lock_and_light_changes():
    b1 = make_storyboard(SEA, 25, 5, "short")
    b2 = make_continuation(b1, "they stop at a café", 15, 3)
    relocked = copy.deepcopy(b2)
    relocked["character_lock"] = "a completely different person"
    assert any("character lock changed" in p
               for p in validate_continuation(b1, relocked))
    relit = copy.deepcopy(b2)
    relit["lights"] = dict(relit["lights"], key="a different key light")
    assert any("light list changed" in p
               for p in validate_continuation(b1, relit))
    teleported = copy.deepcopy(b2)
    teleported["shots"][0]["start_prop_state"] = dict(
        teleported["shots"][0]["start_prop_state"], position="elsewhere")
    assert any("prop state teleports" in p
               for p in validate_continuation(b1, teleported))


def test_pre_v15_board_still_continues():
    """A v1.4.1-shaped board (no lock/lights/prop fields) continues
    cleanly: the lock derives from the C01 asset label."""
    b1 = make_storyboard(SEA, 25, 5, "short")
    old = copy.deepcopy(b1)
    for key in ("character_lock", "lights", "action_signature", "prop_lock"):
        old.pop(key, None)
    for s in old["shots"]:
        for key in ("start_prop_state", "end_prop_state", "prop_action",
                    "choreography"):
            s.pop(key, None)
        s["cut_point"].pop("prop_state", None)
    b2 = make_continuation(old, "they stop at a café", 15, 3)
    assert b2["character_lock"] == SEA
    assert b2["grammar"]["continuation_problems"] == []
    assert b2["grammar"]["problems"] == []


def test_auto_from_board_carries_locks():
    first = build_auto_package(SEA, write=False)
    board1 = json.loads(first["files"]["storyboard.json"])
    second = build_auto_package("they stop at a small seaside café",
                                from_board=board1, write=False)
    board2 = json.loads(second["files"]["storyboard.json"])
    assert board2["character_lock"] == board1["character_lock"]
    assert board2["grammar"]["continuation_problems"] == []
    assert "Reference frame:" in second["files"]["shots/shot-01.txt"]
    assert second["manifest"]["continuation"] is True


# --- dance genre ------------------------------------------------------------

def test_dance_pack_and_detection():
    assert "dance" in GENRE_PACKS
    board = make_storyboard(DANCE_IDEA, 30, 3, "youtube")
    assert board["genre"] == "dance"
    assert board["grammar"]["problems"] == []
    assert board["dance"]["style"] == "ballet"  # elegant default
    assert board["dance"]["bars"] == 3


def test_dance_choreography_accents_and_camera():
    board = make_storyboard(DANCE_IDEA, 30, 3, "youtube")
    bars = [s["choreography"]["bar"] for s in board["shots"]]
    assert bars == [1, 2, 3]
    for s in board["shots"]:
        acc = s["cut_point"]["musical_accent"]
        assert acc["time_s"] == s["end"]
        assert s["choreography"]["phrase"]
        assert "musical accent" in s["visual_prompt"]
        assert "Costume in motion" in s["visual_prompt"]
    moves = [s["camera_move"] for s in board["shots"]]
    assert "slow orbit" in moves[0]
    assert "accent" in moves[-1]
    # dance signature: hips lead
    assert board["action_signature"]["force_sequence"].startswith("hips first")
    assert board["music_direction"].startswith("lyrical piano")


def test_dance_styles_and_tempos():
    classical = make_storyboard("a dancer performs with water sleeves", 30, 3,
                                "youtube", dance_style="classical")
    assert classical["dance"]["style"] == "classical"
    assert "water sleeves" in classical["shots"][0]["visual_prompt"]
    assert classical["action_signature"]["force_sequence"].startswith("waist first")
    kpop = make_storyboard("a stage dance with sharp isolations", 30, 3,
                           "youtube", dance_style="kpop")
    assert kpop["dance"]["tempo"] == "fast"
    latin = make_storyboard("a latin dancer spins", 30, 3, "youtube",
                            dance_style="latin", tempo="slow")
    assert latin["dance"]["tempo"] == "slow"
    assert "figure-eight" in latin["shots"][0]["visual_prompt"]


def test_dance_validator_catches_violations():
    board = make_storyboard(DANCE_IDEA, 30, 3, "youtube")
    off_accent = copy.deepcopy(board)
    off_accent["shots"][1]["cut_point"]["musical_accent"]["time_s"] += 1.0
    assert any("misses the musical accent" in p
               for p in validate_dance(off_accent))
    no_phrase = copy.deepcopy(board)
    no_phrase["shots"][0]["choreography"]["phrase"] = ""
    assert any("no choreography phrase" in p for p in validate_dance(no_phrase))
    bar_jump = copy.deepcopy(board)
    bar_jump["shots"][2]["choreography"]["bar"] = 9
    assert any("bars do not advance" in p for p in validate_dance(bar_jump))
    peak = copy.deepcopy(board)
    peak["shots"][-1]["camera_move"] = "locked frame"
    assert any("peak shot camera" in p for p in validate_dance(peak))


def test_dance_continuation_inherits_identity_and_bars():
    b1 = make_storyboard(DANCE_IDEA, 30, 3, "youtube")
    b2 = make_continuation(b1, "the second phrase widens", 15, 3)
    assert b2["grammar"]["continuation_problems"] == []
    assert b2["dance"]["style"] == "ballet"
    assert [s["choreography"]["bar"] for s in b2["shots"]] == [4, 5, 6]
    broken = copy.deepcopy(b2)
    broken["dance"]["tempo"] = "fast"
    assert any("dance style/tempo changed" in p
               for p in validate_continuation(b1, broken))


def test_dance_cinematic_prompt_full_score():
    out = build_cinematic_prompt(
        "a dancer in a red silk costume performs with water sleeves",
        genre="dance", dance_style="classical")
    assert lint_prompt(out)["score"] == 18
    assert "Classical Chinese dance" in out
    assert "no reversed feet" in out
    assert "no acne" in out  # beauty skin guardrails
    obj = build_cinematic_json("a dancer spins", genre="dance",
                               dance_style="latin")
    assert obj["dance"]["style"] == "latin"
    assert obj["timeline"][0]["choreography"]["bar"] == 1
    assert lint_prompt(json.dumps(obj))["score"] == 18


def test_auto_dance_package():
    result = build_auto_package(
        "a K-pop stage dance in a neon-lit studio, sharp isolations",
        model="kling", write=False)
    manifest = result["manifest"]
    assert manifest["genre"] == "dance"
    assert manifest["dance"]["style"] == "kpop"
    assert all(r["lint_score"] == 18 for r in manifest["shot_reports"])
    assert "musical accent" in result["files"]["shots/shot-01.txt"]
    assert "no reversed feet" in result["files"]["shots/shot-01.negative.txt"]
    decisions = json.loads(result["files"]["edit-decisions.json"])
    assert decisions["dance"]["style"] == "kpop"
    assert any("musical accent" in v for v in decisions["verification"])
    assert "Dance music" in result["files"]["audio-plan.md"]


def test_cli_dance_and_force_flags(capsys):
    from promptforge.cli import main
    assert main(["cinematic", "a dancer spins in a ruffled skirt",
                 "--genre", "dance", "--dance-style", "latin",
                 "--self-check"]) == 0
    out = capsys.readouterr().out
    assert "18/18" in out and "Latin" in out
    assert main(["character", "Kael", "scarred swordsman", "black coat",
                 "--force-sequence", "wrist", "--format", "json"]) == 0
    sheet = json.loads(capsys.readouterr().out)
    assert sheet["force_sequence"] == "wrist"
