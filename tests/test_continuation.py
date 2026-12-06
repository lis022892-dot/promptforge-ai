"""Continuation segments: a film grows segment by segment with the
context carried across the seam — end state verbatim, SNAP numbering
continued, axis and asset locks inherited, the tail cut action resumed
from a new viewpoint."""
import json

from promptforge.auto import build_auto_package
from promptforge.core import (
    continuation_suggestions, make_continuation, make_storyboard,
    validate_continuation, validate_snapshot_chain, validate_state_chain,
)

IDEA = "a boy rides a bicycle carrying a girl along the sea"


def _seg1():
    return make_storyboard(IDEA, 25, 5, "short")


def test_continuation_carries_the_seam():
    b1 = _seg1()
    b2 = make_continuation(b1, "they stop at a small seaside café", 15, 3)
    assert b2["grammar"]["continuation_problems"] == []
    assert b2["grammar"]["problems"] == []
    # state chain across the segment seam, verbatim
    assert b2["shots"][0]["start_state"] == b1["shots"][-1]["end_state"]
    # SNAP numbering continues from the tail
    assert b2["shots"][0]["start_snapshot_id"] == b1["tail_frame"]["snapshot_id"]
    assert b2["shots"][-1]["end_snapshot_id"] == "SNAP-08"
    # axis + assets inherited unchanged
    assert b2["axis"] == b1["axis"]
    assert [a["id"] for a in b2["assets"]] == ["C01", "S01", "P01"]
    assert b2["assets"] == b1["assets"]
    # genre inherited (style continuity), segment index advances
    assert b2["genre"] == b1["genre"]
    assert b2["continuity"]["segment_index"] == 2
    # first shot resumes the tail action and says so in its prompt
    assert b2["shots"][0]["verb_task"] == b1["tail_frame"]["action"]
    assert "resumes at" in b2["shots"][0]["visual_prompt"]
    # chains validate inside the new board too
    assert validate_snapshot_chain(b2) == []
    assert validate_state_chain(b2) == []


def test_three_segment_chain():
    b1 = _seg1()
    b2 = make_continuation(b1, "they stop at a small seaside café", 15, 3)
    b3 = make_continuation(b2, "the light turns golden as they reach the pier", 15, 3)
    assert b3["continuity"]["segment_index"] == 3
    assert b3["shots"][0]["start_snapshot_id"] == "SNAP-08"
    assert b3["shots"][-1]["end_snapshot_id"] == "SNAP-11"
    assert validate_continuation(b2, b3) == []
    total = b1["total_seconds"] + b2["total_seconds"] + b3["total_seconds"]
    assert total == 55  # a 55s film from three segments


def test_time_skip_enters_on_dissolve():
    b1 = _seg1()
    b2 = make_continuation(b1, "the next morning, the same road", 15, 3,
                           time_skip=True)
    assert b2["shots"][0]["transition_in"]["type"] == "dissolve"
    assert b2["continuity"]["time_skip"] is True
    assert b2["grammar"]["continuation_problems"] == []


def test_default_entry_is_jcut_on_resumed_action():
    b2 = make_continuation(_seg1(), "they stop at a small seaside café", 15, 3)
    tr = b2["shots"][0]["transition_in"]
    assert tr["type"] == "j_cut" and tr["audio_offset_s"] == 0.5


def test_validator_catches_broken_seam():
    b1 = _seg1()
    b2 = make_continuation(b1, "they stop at a small seaside café", 15, 3)
    broken = json.loads(json.dumps(b2))
    broken["shots"][0]["start_state"]["posture"] = "standing still, posed"
    problems = validate_continuation(b1, broken)
    assert any("motion chain breaks" in p for p in problems)
    flipped = json.loads(json.dumps(b2))
    flipped["axis"] = dict(flipped["axis"], travel_direction="right to left")
    assert any("axis changed" in p for p in validate_continuation(b1, flipped))


def test_suggestions_exist_per_genre():
    b1 = _seg1()
    s = continuation_suggestions(b1)
    assert len(s) == 3 and all(s)


def test_auto_package_continuation():
    b1 = _seg1()
    result = build_auto_package("they stop at a small seaside café",
                                seconds=15, write=False, from_board=b1)
    board = json.loads(result["files"]["storyboard.json"])
    assert board["continuity"]["segment_index"] == 2
    assert board["shots"][0]["start_snapshot_id"] == "SNAP-05"
    assert board["grammar"]["continuation_problems"] == []
    shot1 = result["files"]["shots/shot-01.txt"]
    assert "SNAP-05" in shot1  # prompt opens on the inherited snapshot
