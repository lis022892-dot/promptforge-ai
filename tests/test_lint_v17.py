"""v1.7 lints from the zahT3/china study: subject-native anchor and
material-motion. The production behind them: one imposed arc rule
squeezed a handscroll, a granite peak and terraces into the same dome
(three "looks fake" complaints, one root cause), and warped-still
fake motion was the top rejection reason in candidate scoring."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.cinematic import lint_prompt

ANCHOR = "composition anchor is the subject's own shape"
MOTION = "material-motion rule (moving matter moves; fast-cut stills ≤0.6s)"


def test_imposed_arc_fails_anchor_lint():
    text = ("Wide shot. The main convex curved edge runs across the full "
            "width like a horizon, highest at the horizontal centre, "
            "forming a semicircular dome over the terraced fields.")
    r = lint_prompt(text)
    assert ANCHOR in r["missing"], r


def test_native_anchor_declaration_passes():
    text = ("Wide shot. The arc spans the full width because the arc is "
            "the subject's own shape: the hill's own rounded crest "
            "carries the line, highest at the horizontal centre.")
    r = lint_prompt(text)
    assert ANCHOR in r["passed"], r


def test_no_anchor_language_passes():
    r = lint_prompt("A swordsman waits in a rainy alley, rain drifting "
                    "through the light.")
    assert ANCHOR in r["passed"], r


def test_frozen_fire_fails_motion_lint():
    text = ("Close-up of a kiln mouth: the flame is frozen, perfectly "
            "still, a static shot of fire and smoke.")
    r = lint_prompt(text)
    assert MOTION in r["missing"], r


def test_moving_fire_passes_motion_lint():
    text = ("Close-up of a kiln mouth: flames flicker and smoke curls "
            "upward, embers drifting in the heat.")
    r = lint_prompt(text)
    assert MOTION in r["passed"], r


def test_static_stone_passes_motion_lint():
    text = ("A porcelain plate on a turntable, perfectly still, "
            "soft window light.")
    r = lint_prompt(text)
    assert MOTION in r["passed"], r


def test_long_still_in_fast_cut_fails():
    text = ("Fast-cut montage of 36 shots, hard cuts every half second; "
            "the porcelain plate holds a static shot for 2s in the middle.")
    r = lint_prompt(text)
    assert MOTION in r["missing"], r


def test_short_still_in_fast_cut_passes():
    text = ("Fast-cut montage, hard cuts throughout; the porcelain "
            "plate is a still frame for 0.4s between two moving shots.")
    r = lint_prompt(text)
    assert MOTION in r["passed"], r


def test_long_still_without_fast_cut_passes():
    text = ("A slow contemplative piece: the porcelain plate holds a "
            "static shot for 6s while the light changes.")
    r = lint_prompt(text)
    assert MOTION in r["passed"], r
