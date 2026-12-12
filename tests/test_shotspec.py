"""v2.6 single-shot spec: second-by-second timeline, camera
trajectories, beat map, element-derived negatives, light
zones, and the single-shot storyboard integration (shot-spec
block, no Want/Need fill, indoor lighting guard) with
multi-shot regression."""
from __future__ import annotations

import pytest

from promptforge import __version__
from promptforge.core import make_storyboard, to_markdown
from promptforge.shotspec import (
    ELEMENT_NEGATIVES, GENERIC_NEGATIVES, SEGMENT_MAX_S,
    SEGMENT_MIN_S, TRAJECTORIES, beat_times, derive_negatives,
    detect_elements, format_shot_spec, is_indoor,
    select_trajectory, shot_spec, validate_shot_spec,
)

SELFIE_IDEA = (
    "young woman hotel room window selfie, black crop top and "
    "grey jeans, phone swings down to her hand on the waistband "
    "then arcs back to her face")


def test_version_is_260():
    assert __version__ == "2.6.1"


# ------------------------------------------------------------ timeline

def test_segments_cover_full_duration_without_gaps():
    spec = shot_spec(SELFIE_IDEA, 8, bpm=115)
    segs = spec["segments"]
    assert segs[0]["start"] == 0.0
    assert segs[-1]["end"] == 8.0
    for a, b in zip(segs, segs[1:]):
        assert b["start"] == a["end"], "segments must abut"
    assert validate_shot_spec(spec) == []


def test_segment_lengths_in_band():
    for seconds in (5, 8, 10, 3):
        spec = shot_spec("a vase on a table", seconds)
        for seg in spec["segments"]:
            length = seg["end"] - seg["start"]
            assert SEGMENT_MIN_S - 0.02 <= length <= \
                SEGMENT_MAX_S + 0.02, (seconds, seg)


def test_every_segment_has_content_and_perception():
    spec = shot_spec(SELFIE_IDEA, 8)
    for seg in spec["segments"]:
        assert seg["content"].strip()
        assert seg["perception"].strip()
        assert seg["camera"].strip()
        assert isinstance(seg["roll_deg"], int)


def test_timeline_phases_progress_through_trajectory():
    spec = shot_spec(SELFIE_IDEA, 8)
    phases = [s["phase"] for s in spec["segments"]]
    assert phases[0] == "open-cropped"
    assert phases[-1] == "settle-face"
    assert "land-close" in phases


# ------------------------------------------------------------ beat map

def test_beat_times_match_bpm_arithmetic():
    beats = beat_times(115, 8)
    interval = 60.0 / 115
    assert beats[0] == 0.0
    for x, y in zip(beats, beats[1:]):
        assert y - x == pytest.approx(interval, abs=0.002)
    assert beats[-1] <= 8
    assert len(beats) == 16  # 0 .. 7.826 at 115 BPM


def test_turns_align_to_nearest_beat():
    spec = shot_spec(SELFIE_IDEA, 8, bpm=115)
    beats = spec["beat_map"]["beats"]
    interval = 60.0 / 115
    assert spec["beat_map"]["alignment"]
    for entry in spec["beat_map"]["alignment"]:
        assert entry["beat_s"] in beats
        nearest = min(beats, key=lambda b: abs(b - entry["turn_s"]))
        assert entry["beat_s"] == nearest
        assert abs(entry["delta_s"]) <= interval / 2 + 0.002


def test_assumed_bpm_is_marked():
    spec = shot_spec(SELFIE_IDEA, 8)
    assert spec["beat_map"]["assumed"] is True
    assert spec["beat_map"]["bpm"] == 120.0
    spec2 = shot_spec(SELFIE_IDEA, 8, bpm=115)
    assert spec2["beat_map"]["assumed"] is False


# ------------------------------------------------------------ negatives

def test_selfie_elements_trigger_specific_negatives():
    spec = shot_spec(SELFIE_IDEA, 8)
    text = "; ".join(spec["negatives"])
    assert "no bent or warped window frames" in text
    assert "no auto-leveled horizon" in text
    assert "no phone body blocking the frame" in text
    assert "no extra fingers" in text
    assert "no texture drift on close fabric" in text
    # generic negatives kept at the tail
    assert spec["negatives"][-len(GENERIC_NEGATIVES):] == \
        GENERIC_NEGATIVES


def test_negatives_do_not_misfire():
    spec = shot_spec("a ceramic vase on a wooden table, camera "
                     "orbits around it", 5)
    text = "; ".join(spec["negatives"])
    assert "no phone body blocking the frame" not in text
    assert "no bent or warped window frames" not in text
    assert "reflection must match" not in text
    assert "reversed or uphill water flow" not in text


def test_mirror_element_derives_reflection_negative():
    spec = shot_spec("woman taking a mirror selfie in a "
                     "dressing room", 6)
    assert "mirror" in spec["elements"]
    assert ELEMENT_NEGATIVES["mirror"] in spec["negatives"]


def test_explicit_elements_override_and_validate():
    spec = shot_spec("anything", 5, elements=["water"])
    assert spec["elements"] == ["water"]
    assert ELEMENT_NEGATIVES["water"] in spec["negatives"]
    with pytest.raises(ValueError):
        shot_spec("anything", 5, elements=["bogus"])
    with pytest.raises(ValueError):
        derive_negatives(["bogus"]) if False else \
            detect_elements("x", "push_orbit", ["bogus"])


# ------------------------------------------------------------ trajectories

def test_trajectory_templates_exist_and_select():
    assert len(TRAJECTORIES) >= 4
    assert select_trajectory(SELFIE_IDEA) == "selfie_whip_arc"
    assert select_trajectory("camera orbits the vase") == \
        "push_orbit"
    assert select_trajectory("a plain idea with no cues") == \
        "push_orbit"  # deterministic default
    assert select_trajectory("anything", "dolly_reveal") == \
        "dolly_reveal"
    with pytest.raises(ValueError):
        select_trajectory("anything", "nope")


def test_trajectory_physics_in_output():
    text = format_shot_spec(shot_spec(SELFIE_IDEA, 8, bpm=115))
    assert "00.00–" in text
    assert "Perception:" in text
    assert "Parallax:" in text
    assert "roll -" in text  # roll travel is numeric
    assert "Beat map (115 BPM" in text
    assert "turn at" in text and "lands on beat" in text
    assert "Negative:" in text
    assert "no auto-leveled horizon" in text


def test_light_zones_follow_trajectory():
    spec = shot_spec(SELFIE_IDEA, 8)
    zones = [z["zone"] for z in spec["light_zones"]]
    assert zones[0] == "window_side"
    assert "interior" in zones
    assert "never in a jump" in spec["light_sentence"]


def test_indoor_detection():
    assert is_indoor(SELFIE_IDEA)
    assert is_indoor("a quiet bedroom at dawn")
    assert not is_indoor("a lighthouse on a rocky coast")


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        shot_spec("idea", 0)
    with pytest.raises(ValueError):
        shot_spec("idea", -3)
    with pytest.raises(ValueError):
        beat_times(0, 8)


# ------------------------------------------------------------ storyboard

def test_single_shot_board_carries_shot_spec():
    board = make_storyboard(SELFIE_IDEA, total_seconds=8,
                            shots=1, platform="douyin")
    assert "shot_spec" in board
    assert board["shot_spec"]["trajectory"] == "selfie_whip_arc"
    md = to_markdown(board)
    assert "## Shot spec (v2.6 single-shot)" in md
    assert "00.00–" in md
    assert "Beat map" in md


def test_single_shot_negative_replaced_with_specific():
    board = make_storyboard(SELFIE_IDEA, total_seconds=8,
                            shots=1, platform="douyin")
    neg = board["shots"][0]["negative_prompt"]
    assert "no bent or warped window frames" in neg
    assert "no auto-leveled horizon" in neg
    # generic tail survives the replacement
    assert "extra fingers" in neg
    assert "low quality" in neg


def test_single_shot_skips_want_need_fill():
    board = make_storyboard(SELFIE_IDEA, total_seconds=8,
                            shots=1, platform="douyin")
    md = to_markdown(board)
    assert "- Want:" not in md
    assert "- Need:" not in md
    assert "- Shot intent:" in md
    assert "one clear change" not in board["narrative"]["want"]
    assert "camera move itself is the event" in \
        board["narrative"]["want"]
    # the narrative machinery still scores the board clean
    from promptforge.narrative import narrative_check
    report = narrative_check(board)
    assert not report.get("blocked")


def test_single_shot_indoor_lighting_not_dusk_exterior():
    board = make_storyboard(SELFIE_IDEA, total_seconds=8,
                            shots=1, platform="douyin")
    assert "open exterior at dusk" not in board["lights"]["setting"]
    assert "window" in board["lights"]["setting"]
    md = to_markdown(board)
    assert "open exterior at dusk" not in md


def test_single_shot_outdoor_keeps_genre_rig():
    board = make_storyboard(
        "a swordsman crossing a windswept plain at dusk",
        total_seconds=8, shots=1, platform="short")
    assert "shot_spec" in board
    assert "window" not in board["lights"]["setting"]


def test_multi_shot_board_unchanged():
    board = make_storyboard(SELFIE_IDEA, total_seconds=15,
                            shots=3, platform="douyin")
    assert "shot_spec" not in board
    md = to_markdown(board)
    assert "## Shot spec" not in md
    assert "- Want:" in md
    # indoor guard is single-shot only: the genre rig stands
    assert "open exterior at dusk" in board["lights"]["setting"]
    assert board["shots"][0]["negative_prompt"].startswith(
        "extra fingers")


# ------------------------------------------------------------ CLI / MCP

def test_cli_shotspec(capsys):
    from promptforge.cli import main
    rc = main(["shotspec", SELFIE_IDEA, "--seconds", "8",
               "--bpm", "115"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Timeline:" in out
    assert "00.00–" in out
    assert "Beat map (115 BPM" in out


def test_cli_shotspec_json_and_errors(capsys):
    import json as _json
    from promptforge.cli import main
    rc = main(["shotspec", SELFIE_IDEA, "--seconds", "8",
               "--format", "json"])
    assert rc == 0
    spec = _json.loads(capsys.readouterr().out)
    assert spec["trajectory"] == "selfie_whip_arc"
    assert spec["segments"]
    rc = main(["shotspec", "idea", "--trajectory", "nope"])
    assert rc == 2


def test_mcp_shot_spec_tool():
    from promptforge.mcp_server import TOOLS, handle
    names = [t["name"] for t in TOOLS]
    assert "shot_spec" in names
    assert len(names) == 33
    resp = handle({"method": "tools/call", "id": 1,
                   "params": {"name": "shot_spec",
                              "arguments": {
                                  "idea": SELFIE_IDEA,
                                  "seconds": 8, "bpm": 115}}})
    text = resp["result"]["content"][0]["text"]
    assert "Timeline:" in text
    assert "selfie_whip_arc" in text
