import math
import struct
import wave

from promptforge.voice import (analyze_wav, direct_line, score_takes,
                               takes_report, voice_plan, voice_spec)


def _write_wav(path, segments, sr=16000):
    """segments: list of (f0_start, f0_end, seconds); f0 0 = silence."""
    frames = []
    for f0a, f0b, secs in segments:
        n = int(sr * secs)
        phase = 0.0
        for i in range(n):
            if f0a <= 0:
                frames.append(0)
                continue
            f = f0a + (f0b - f0a) * (i / max(1, n - 1))
            phase += 2 * math.pi * f / sr
            frames.append(int(12000 * math.sin(phase)))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(struct.pack(f"<{len(frames)}h", *frames))
    return str(path)


def test_question_line_is_curious_with_stress():
    d = direct_line("So, did you read the ending?", beat="Hook")
    assert d["emotion"] == "curious"
    assert d["stress_word"] == "ending"
    assert "rising" in d["emotion_text"]


def test_ellipsis_line_is_hesitant_with_pause():
    d = direct_line("Twice. I still can't decide... if she should have stayed.",
                    beat="Turn")
    assert d["emotion"] == "hesitant"
    assert d["stress_word"] == "can't"
    assert any(p["at"] == "ellipsis" for p in d["pauses"])
    assert d["chatterbox"]["exaggeration"] == 0.45


def test_exclamation_is_energized():
    d = direct_line("We made it!", beat="Payoff")
    assert d["emotion"] == "energized"
    assert d["pace_wps"] > 3.0


def test_voice_spec_carries_direction():
    d = direct_line("So, did you read the ending?", beat="Hook")
    spec = voice_spec(d, "young woman, early twenties")
    assert "young woman" in spec
    assert "stress on 'ending'" in spec
    assert "curious" in spec


def test_flat_take_scores_below_gliding_take(tmp_path):
    flat = _write_wav(tmp_path / "flat.wav", [(200, 200, 2.4)])
    alive = _write_wav(tmp_path / "alive.wav",
                       [(180, 240, 1.0), (0, 0, 0.4), (250, 190, 1.0)])
    rows = score_takes([flat, alive], "So did you read the ending")
    assert rows[0]["path"].endswith("alive.wav")
    flat_row = [r for r in rows if r["path"].endswith("flat.wav")][0]
    assert flat_row["f0_range_semitones"] < 2.0
    assert any("flat" in r for r in flat_row["reasons"])
    alive_row = rows[0]
    assert alive_row["pause_count"] >= 1


def test_analyze_reports_pitch_and_duration(tmp_path):
    p = _write_wav(tmp_path / "a.wav", [(220, 220, 1.5)])
    m = analyze_wav(p)
    assert abs(m["duration_s"] - 1.5) < 0.05
    assert 200 < m["median_f0_hz"] < 240
    assert m["voiced_fraction"] > 0.8


def test_takes_report_picks_best(tmp_path):
    flat = _write_wav(tmp_path / "flat.wav", [(200, 200, 2.0)])
    alive = _write_wav(tmp_path / "alive.wav", [(170, 260, 2.0)])
    report = takes_report([flat, alive], "did you read the ending")
    assert "Pick:" in report and "alive.wav" in report.split("Pick:")[1]


def test_voice_plan_lists_directed_lines():
    board = {"shots": [{"index": 2, "beat": "Hook"}, {"index": 3, "beat": "Turn"}]}
    plan = voice_plan(board, {2: "So, did you read the ending?",
                              3: "Twice. I still can't decide... if she should have stayed."})
    assert "curious" in plan and "hesitant" in plan
    assert "voice-qc" in plan
    assert "exaggeration 0.45" in plan


def test_auto_audio_plan_carries_voice_direction(tmp_path):
    from promptforge.auto import build_auto_package
    result = build_auto_package(
        "two friends talk over coffee about a book ending",
        seconds=20, out_dir=str(tmp_path / "pkg"), write=True)
    plan = (tmp_path / "pkg" / "audio-plan.md").read_text(encoding="utf-8")
    assert "Voice direction (per line)" in plan
    prompt_files = sorted((tmp_path / "pkg" / "shots").glob("shot-*.txt"))
    assert prompt_files
