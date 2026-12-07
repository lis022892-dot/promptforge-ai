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


def test_engine_markup_renders_per_engine():
    from promptforge.voice import engine_markup
    d = direct_line("So, did you read the ending?", beat="Hook")
    mk = engine_markup(d, "young woman, early twenties")
    assert mk["dia"].startswith("[S1]")
    assert "ending" in mk["qwen_instruct"]
    assert mk["chatterbox"]["exaggeration"] == 0.65
    d2 = direct_line("Wait, really?!", beat="Reaction")
    assert "(gasps)" in engine_markup(d2)["dia"] or d2["emotion"] == "energized"


def test_direct_scene_alternates_speakers_and_gaps():
    from promptforge.voice import direct_scene
    scene = direct_scene([
        ("female", "So, did you read the ending?"),
        ("female", "I mean the very last page."),
        ("male", "Twice. I still can't decide... if she should have stayed."),
    ])
    turns = scene["turns"]
    assert turns[0]["gap_before_s"] == 0.0
    assert turns[1]["gap_before_s"] == 0.3   # same speaker breath
    assert turns[2]["gap_before_s"] == 0.75  # speaker change reaction
    assert scene["dia_transcript"].count("[S1]") == 2
    assert "[S2]" in scene["dia_transcript"]
    assert "Voice scene direction" in scene["markdown"]


def test_qc_v2_loudness_and_terminal_rise(tmp_path):
    # loudness-varying take with rising ending (question shape)
    sr = 16000
    frames = []
    import math as _m
    phase = 0.0
    for i in range(int(sr * 2.0)):
        t = i / sr
        f = 200 + 60 * max(0.0, t - 1.4) / 0.6  # rise at the end
        amp = 4000 + 8000 * (0.5 + 0.5 * _m.sin(2 * _m.pi * 2 * t))
        phase += 2 * _m.pi * f / sr
        frames.append(int(amp * _m.sin(phase)))
    import struct as _s, wave as _w
    p = tmp_path / "rise.wav"
    with _w.open(str(p), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(_s.pack(f"<{len(frames)}h", *frames))
    m = analyze_wav(str(p))
    assert m["loudness_dynamics_db"] > 4
    assert m["terminal_rise"] > 1.03
    flat = _write_wav(tmp_path / "flat2.wav", [(200, 200, 2.0)])
    mf = analyze_wav(flat)
    assert mf["loudness_dynamics_db"] < 3.0
    rows = score_takes([flat, str(p)], "did you read the ending?")
    assert rows[0]["path"].endswith("rise.wav")
