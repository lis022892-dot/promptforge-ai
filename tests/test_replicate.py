"""Replication pack: routing, segmentation, sound-layer gate,
ASCII naming, pack completeness, CLI round-trip."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys

import pytest

from promptforge.replicate import (
    TRACK_MICRO,
    TRACK_STRONG,
    ascii_lint,
    build_pack,
    coordinates_template,
    plan_segments,
    render_markdown,
    route_track,
    stitch_commands,
)


def _measurements(duration=8.0, cuts=(), motion=(), audio=None,
                  width=720, height=1280):
    return {
        "source": "ref.mp4",
        "probe": {"ok": True, "duration_seconds": duration,
                  "width": width, "height": height, "fps": 24.0,
                  "codec": "h264"},
        "scene_cuts": list(cuts),
        "single_shot": not cuts,
        "motion_series": list(motion),
        "audio": audio if audio is not None else {
            "has_audio": True, "bpm": 120.0, "engine": "stdlib",
            "peaks": [{"t": 1.0, "db": -12.0},
                      {"t": 3.5, "db": -9.0},
                      {"t": 12.0, "db": -10.0}]},
    }


# --- routing -------------------------------------------------------

def test_route_micro_for_short_single_shot_closeup():
    r = route_track(8.0, [], scale="close")
    assert r["track"] == TRACK_MICRO


def test_route_micro_auto_single_shot_flags_assumption():
    r = route_track(9.5, [], scale="auto")
    assert r["track"] == TRACK_MICRO
    assert "assumed" in r["reason"]


def test_route_strong_for_long_video():
    assert route_track(19.7, [], scale="close")["track"] == TRACK_STRONG


def test_route_strong_for_cuts_and_full_body():
    assert route_track(8.0, [4.0])["track"] == TRACK_STRONG
    assert route_track(8.0, [], scale="full")["track"] == TRACK_STRONG


def test_route_rejects_bad_scale():
    with pytest.raises(ValueError):
        route_track(8.0, [], scale="medium")


# --- segmentation --------------------------------------------------

def test_segments_respect_scene_cuts():
    segs = plan_segments(19.7, [10.0])
    assert [(s["start"], s["end"]) for s in segs] == [
        (0.0, 10.0), (10.0, 19.7)]
    assert segs[1]["cut_reason"] == "scene_cut"


def test_long_shot_splits_at_motion_minimum_not_apex():
    motion = [{"t": 4.0, "motion": 9.0}, {"t": 7.5, "motion": 0.5},
              {"t": 12.0, "motion": 8.0}]
    segs = plan_segments(15.0, [], motion)
    assert len(segs) == 2
    assert segs[0]["end"] == 7.5
    assert segs[1]["cut_reason"] == "motion_minimum"
    assert all(s["duration"] <= 10.0 for s in segs)


def test_segments_fill_toward_max_len():
    # quiet bin at 3s must not fragment a 19.7s shot into a 3s stub;
    # the split lands in the back half of the 10s window
    motion = [{"t": 3.0, "motion": 0.1}, {"t": 6.0, "motion": 5.0},
              {"t": 9.0, "motion": 2.0}, {"t": 14.0, "motion": 3.0}]
    segs = plan_segments(19.7, [], motion)
    assert segs[0]["end"] == 9.0
    assert all(s["duration"] <= 10.0 for s in segs)


def test_soft_seam_detects_dip_then_spike():
    from promptforge.replicate import soft_seam_candidates
    motion = [{"t": 0.5, "motion": 20.0}, {"t": 5.0, "motion": 22.0},
              {"t": 10.5, "motion": 10.0}, {"t": 11.0, "motion": 7.0},
              {"t": 11.5, "motion": 63.0}, {"t": 15.0, "motion": 25.0}]
    assert soft_seam_candidates(motion, 19.7) == [11.5]


def test_soft_seam_ignores_plain_motion():
    from promptforge.replicate import soft_seam_candidates
    motion = [{"t": float(i), "motion": 20.0 + i} for i in range(1, 10)]
    assert soft_seam_candidates(motion, 19.7) == []


def test_segments_never_exceed_ten_seconds():
    segs = plan_segments(35.0, [20.0], [])
    assert all(s["duration"] <= 10.0 for s in segs)
    assert segs[0]["start"] == 0.0 and segs[-1]["end"] == 35.0


# --- sound-layer gate ----------------------------------------------

def test_missing_sound_layer_is_an_error():
    m = _measurements(audio={"has_audio": False, "bpm": None,
                             "peaks": [], "engine": "none"})
    with pytest.raises(ValueError, match="sound layer is required"):
        build_pack(m)


def test_explicit_sound_layer_satisfies_gate_without_audio():
    m = _measurements(audio={"has_audio": False, "bpm": None,
                             "peaks": [], "engine": "none"})
    pack = build_pack(m, sound_layer="room tone and breathing only, "
                                     "no music")
    assert "room tone" in pack["sound_layer"]


def test_sound_layer_derived_from_measurements():
    pack = build_pack(_measurements())
    assert "120.0 BPM" in pack["sound_layer"]
    assert "strong-beat peaks" in pack["sound_layer"]
    assert "room tone" in pack["sound_layer"]


# --- pack completeness ---------------------------------------------

def test_pack_fields_and_continuation_sentence():
    pack = build_pack(_measurements(duration=19.7, cuts=[10.0]),
                      idea="girl turns to camera at golden hour",
                      subject="young woman, cream knit sweater")
    assert pack["routing"]["track"] == TRACK_STRONG
    assert len(pack["segments"]) == 2
    first, second = pack["segments"]
    for seg in (first, second):
        text = seg["prompt"]
        assert "Frame 0 lock" in text
        assert "Exact timing" in text
        assert "viewer perspective" in text
        assert "Sound layer (required)" in text
        assert "Negative constraints" in text
        assert "gaze shifts first" in text  # physiology order
    assert "Continuation:" not in first["prompt"]
    assert "Continuation:" in second["prompt"]
    # beats are filtered per segment window
    assert "3.50s" in first["prompt"]
    assert "12.00s" in second["prompt"]
    assert "12.00s" not in first["prompt"]


def test_micro_pack_carries_micro_physiology_detail():
    pack = build_pack(_measurements(duration=8.0), scale="close")
    assert pack["routing"]["track"] == TRACK_MICRO
    assert "Micro-physiology detail" in pack["segments"][0]["prompt"]


def test_coordinates_flow_into_prompt():
    coords = coordinates_template()
    coords["head_top_pct"] = {"x": 50, "y": 12}
    coords["left_eye_pct"] = {"x": 44, "y": 30}
    coords["anchor"] = {"name": "left shoulder strap", "x_pct": 38,
                        "y_pct": 46}
    pack = build_pack(_measurements(), coordinates=coords)
    text = pack["segments"][0]["prompt"]
    assert "head top at 50% across, 12% down" in text
    assert "left shoulder strap" in text


def test_stitch_commands_shape():
    stitch = stitch_commands(3, 1.25)
    assert "libx264" in stitch["concat"] and "-crf 18" in stitch["concat"]
    assert "aac" in stitch["concat"]
    assert "atrim=start=1.250" in stitch["audio_align"]
    assert stitch["segments_list"].count("file 'seg_") == 3


def test_ascii_lint_renames_non_ascii():
    result = ascii_lint(["参考帧.png", "seg_01.mp4"])
    assert result["names"][1] == "seg_01.mp4"
    assert all(all(ord(c) < 128 for c in n) for n in result["names"])
    assert "参考帧.png" in result["renames"]


def test_markdown_render_has_all_sections():
    md = render_markdown(build_pack(_measurements(duration=19.7,
                                                   cuts=[10.0])))
    for marker in ("# Replication pack", "## Segments",
                   "Segment 2", "## Stitch", "## Coordinates",
                   "720p/24fps"):
        assert marker in md


# --- CLI -----------------------------------------------------------

def test_cli_replicate_from_measurements(tmp_path):
    mpath = tmp_path / "measurements.json"
    mpath.write_text(json.dumps(_measurements(duration=19.7,
                                              cuts=[10.0])),
                     encoding="utf-8")
    out = tmp_path / "pack"
    proc = subprocess.run(
        [sys.executable, "-m", "promptforge.cli", "replicate",
         "--measurements", str(mpath), "--out", str(out),
         "--idea", "seaside turn"],
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr
    pack = json.loads((out / "replication_pack.json").read_text(
        encoding="utf-8"))
    assert pack["kind"] == "replication_pack"
    assert (out / "replication_pack.md").exists()


def test_cli_replicate_sound_gate_exit_code(tmp_path):
    mpath = tmp_path / "measurements.json"
    mpath.write_text(json.dumps(_measurements(
        audio={"has_audio": False, "bpm": None, "peaks": [],
               "engine": "none"})), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "-m", "promptforge.cli", "replicate",
         "--measurements", str(mpath)],
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 2
    assert "sound layer is required" in proc.stderr


@pytest.mark.skipif(not shutil.which("ffmpeg"),
                    reason="ffmpeg not available")
def test_measure_and_pack_on_generated_video(tmp_path):
    video = tmp_path / "ref.mp4"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-y",
         "-f", "lavfi", "-i", "testsrc2=size=320x568:rate=24:duration=6",
         "-f", "lavfi", "-i",
         "sine=frequency=440:sample_rate=16000:duration=6",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
         "-shortest", str(video)],
        capture_output=True, timeout=180, check=True)
    from promptforge.replicate import measure_video
    m = measure_video(video)
    assert m["probe"]["width"] == 320
    assert m["audio"]["has_audio"] is True
    pack = build_pack(m, scale="close")
    assert pack["segments"]
    assert pack["sound_layer"]
