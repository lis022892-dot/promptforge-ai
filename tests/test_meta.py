"""Stage traceability stamps (v1.9): _meta shape, deterministic
timestamps, and the two-round director review discipline.

Method adapted from LuoJiangYong/muse-video-skill's per-section
_meta + director-gate structure (MIT — structure studied, code
original): every artifact says which stage made it, which review
round it is on, and whether a director approved it; a reject at
round 2 blocks instead of looping, and round 3 does not exist.
"""
from datetime import datetime, timezone

import pytest

from promptforge import __version__
from promptforge.meta import (MAX_REVIEW_ROUNDS, META_FIELDS, VERDICTS,
                              bump_review, read_meta, stamp)

NOW = "2026-12-09T00:00:00+00:00"


def _stamped(**kw):
    obj = {"title": "demo"}
    stamp(obj, stage="storyboard", source="make_storyboard",
          now=NOW, **kw)
    return obj


def test_stamp_writes_full_meta_block():
    obj = _stamped()
    meta = read_meta(obj)
    assert set(meta) == set(META_FIELDS)
    assert meta["stage"] == "storyboard"
    assert meta["review_round"] == 0
    assert meta["source"] == "make_storyboard"
    assert meta["director_approved"] is False
    assert meta["promptforge_version"] == __version__
    assert meta["created_at"] == NOW


def test_stamp_returns_obj_for_chaining_and_keeps_payload():
    obj = {"shots": []}
    out = stamp(obj, stage="manifest", source="auto", now=NOW)
    assert out is obj
    assert obj["shots"] == []


def test_stamp_now_accepts_datetime_and_defaults_to_utc():
    obj = {}
    stamp(obj, stage="s", source="x",
          now=datetime(2026, 12, 9, 8, 0, tzinfo=timezone.utc))
    assert read_meta(obj)["created_at"] == "2026-12-09T08:00:00+00:00"
    stamp(obj, stage="s", source="x")  # naive default: real UTC now
    created = read_meta(obj)["created_at"]
    assert created.endswith("+00:00")
    datetime.fromisoformat(created)  # parses


def test_stamp_rejects_bad_inputs():
    with pytest.raises(TypeError):
        stamp([], stage="s", source="x")
    with pytest.raises(ValueError, match="stage"):
        stamp({}, stage="", source="x")
    with pytest.raises(ValueError, match="source"):
        stamp({}, stage="s", source="  ")
    with pytest.raises(ValueError, match="review_round"):
        stamp({}, stage="s", source="x", review_round=3)
    with pytest.raises(ValueError, match="review_round"):
        stamp({}, stage="s", source="x", review_round=-1)
    with pytest.raises(ValueError, match="review_round"):
        stamp({}, stage="s", source="x", review_round=True)


def test_read_meta_none_for_unstamped_and_returns_a_copy():
    assert read_meta({}) is None
    assert read_meta({"_meta": "nope"}) is None
    assert read_meta(None) is None
    obj = _stamped()
    copy = read_meta(obj)
    copy["stage"] = "tampered"
    assert read_meta(obj)["stage"] == "storyboard"


def test_bump_revise_consumes_a_round_without_approving():
    obj = _stamped()
    meta = bump_review(obj, "revise")
    assert meta["review_round"] == 1
    assert meta["director_approved"] is False
    assert meta["blocked"] is False
    assert read_meta(obj)["review_round"] == 1


def test_bump_approve_sets_approval_and_spends_no_round():
    obj = _stamped()
    bump_review(obj, "revise")
    meta = bump_review(obj, "approve")
    assert meta["review_round"] == 1
    assert meta["director_approved"] is True
    assert meta["blocked"] is False
    meta = bump_review(obj, "approve_conditions")
    assert meta["director_approved"] is True
    assert meta["review_round"] == 1


def test_reject_landing_on_round_two_blocks():
    obj = _stamped()
    bump_review(obj, "revise")          # round 1
    meta = bump_review(obj, "reject")   # round 2 + reject = blocked
    assert meta["review_round"] == MAX_REVIEW_ROUNDS == 2
    assert meta["blocked"] is True
    assert meta["director_approved"] is False
    assert read_meta(obj)["blocked"] is True


def test_reject_at_round_two_stays_blocked_not_round_three():
    obj = _stamped(review_round=2)
    meta = bump_review(obj, "reject")
    assert meta["review_round"] == 2
    assert meta["blocked"] is True


def test_revise_beyond_round_two_raises():
    obj = _stamped()
    bump_review(obj, "revise")
    bump_review(obj, "revise")
    with pytest.raises(ValueError, match="round"):
        bump_review(obj, "revise")
    # the failed bump must not have mutated the round
    assert read_meta(obj)["review_round"] == 2


def test_approve_after_block_unblocks():
    obj = _stamped()
    bump_review(obj, "revise")
    bump_review(obj, "reject")
    meta = bump_review(obj, "approve")
    assert meta["blocked"] is False
    assert meta["director_approved"] is True
    assert meta["review_round"] == 2


def test_bump_rejects_unknown_verdict_and_unstamped():
    with pytest.raises(ValueError, match="verdict"):
        bump_review(_stamped(), "shrug")
    with pytest.raises(ValueError, match="unstamped"):
        bump_review({}, "approve")
    assert set(VERDICTS) == {"approve", "approve_conditions",
                             "revise", "reject"}


def test_bump_verdict_is_case_and_space_tolerant():
    obj = _stamped()
    assert bump_review(obj, " REVISE ")["review_round"] == 1
