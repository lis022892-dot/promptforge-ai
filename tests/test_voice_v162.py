"""v1.6.2: reference-qc, voice-design spec, license guard, dub_plan."""
import json
import math
import random
import struct
import wave

from promptforge.voice import (direct_line, direct_scene, dub_plan,
                               engine_markup, license_guard, reference_qc,
                               reference_report, voice_design_spec)


def _write(path, samples, sr=16000):
    frames = [max(-32768, min(32767, int(s))) for s in samples]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(struct.pack(f"<{len(frames)}h", *frames))
    return str(path)


def _tone_bursts(sr=16000, bursts=6, burst_s=0.7, gap_s=0.3, amp=12000,
                 f0=200):
    out, phase = [], 0.0
    for _ in range(bursts):
        for i in range(int(sr * burst_s)):
            phase += 2 * math.pi * (f0 + 30 * math.sin(i / 900)) / sr
            out.append(amp * math.sin(phase))
        out.extend([0] * int(sr * gap_s))
    return out


# ---------------------------------------------------------------------------
# reference-qc
# ---------------------------------------------------------------------------

def test_ref_qc_clean_speech_is_ready(tmp_path):
    p = _write(tmp_path / "clean.wav", _tone_bursts())
    r = reference_qc(p)
    assert r["verdict"] == "ready", r
    assert r["voiced_s"] >= 3.0
    assert r["clipped_samples"] == 0
    assert r["snr_db_estimate"] >= 15
    assert r["best_window"]["end_s"] <= r["duration_s"] + 0.01


def test_ref_qc_heavy_clipping_is_unusable(tmp_path):
    sr = 16000
    samples = [42000 * math.sin(2 * math.pi * 200 * i / sr)
               for i in range(int(sr * 4))]
    p = _write(tmp_path / "clipped.wav", samples)
    r = reference_qc(p)
    assert r["clipped_samples"] > 0
    assert r["clip_ratio"] > 0.02
    assert r["verdict"] == "unusable"
    assert any("gain" in f for f in r["fixes"])


def test_ref_qc_silence_heavy_needs_more_speech(tmp_path):
    samples = _tone_bursts(bursts=2, burst_s=0.4, gap_s=0.2)
    samples.extend([0] * (16000 * 8))
    p = _write(tmp_path / "sparse.wav", samples)
    r = reference_qc(p)
    assert r["silence_ratio"] > 0.55
    assert r["verdict"] in ("fixable", "unusable")
    assert any("speech" in f or "silence" in f for f in r["fixes"])


def test_ref_qc_noise_buried_speech_is_flagged(tmp_path):
    rng = random.Random(7)
    clean = _tone_bursts(amp=6000)
    noisy = [s + rng.uniform(-9000, 9000) for s in clean]
    p = _write(tmp_path / "noisy.wav", noisy)
    r = reference_qc(p)
    assert r["snr_db_estimate"] < 15
    assert r["verdict"] in ("fixable", "unusable")
    assert any("quieter" in f or "noise" in f for f in r["fixes"])


def test_ref_qc_best_window_finds_dense_stretch(tmp_path):
    sr = 16000
    samples = [0] * (sr * 10) + _tone_bursts(bursts=10) + [0] * (sr * 10)
    p = _write(tmp_path / "long.wav", samples)
    r = reference_qc(p)
    bw = r["best_window"]
    assert bw["start_s"] >= 8.0
    assert bw["end_s"] - bw["start_s"] <= 15.0
    assert bw["voiced_density"] > 0.5
    assert r["verdict"] == "fixable"  # trim advice for the silence


def test_ref_report_mentions_verdict_and_window(tmp_path):
    p = _write(tmp_path / "clean.wav", _tone_bursts())
    report = reference_report(p)
    assert "READY" in report
    assert "Best window" in report


# ---------------------------------------------------------------------------
# voice-design spec
# ---------------------------------------------------------------------------

def test_design_spec_parses_young_woman_british():
    d = direct_line("So, did you read the ending?", beat="Hook",
                    speaker="young woman, early twenties, british accent")
    spec = d["voice_design"]
    assert spec["gender_presentation"] == "female"
    assert spec["age_band"] == "young adult"
    assert spec["pitch_range_hz"] == [170, 260]
    assert spec["accent"] == "british"
    assert spec["arc_shape"] == "rising at the end"
    assert "british" in spec["rendered"]["qwen_instruct"].lower()
    assert "170-260" in spec["rendered"]["qwen_instruct"]
    assert spec["rendered"]["chatterbox"]["exaggeration"] == 0.65


def test_design_spec_senior_man_low_pitch():
    d = direct_line("Back in my day, we walked.", beat="Callback")
    spec = voice_design_spec(d, "elderly man, in his seventies")
    assert spec["gender_presentation"] == "male"
    assert spec["age_band"] == "senior"
    assert spec["pitch_range_hz"] == [80, 130]
    assert "senior male voice" in spec["profile_text"]


def test_engine_markup_uses_design_spec():
    d = direct_line("Twice. I still can't decide.", beat="Turn",
                    speaker="young man, early twenties")
    mk = engine_markup(d, "young man, early twenties")
    assert "95-160" in mk["qwen_instruct"]
    assert mk["dia"].startswith("[S1]")
    assert "young adult male voice" in mk["cosyvoice_instruct"]


# ---------------------------------------------------------------------------
# license guard
# ---------------------------------------------------------------------------

def test_guard_blocks_omnivoice_commercial():
    g = license_guard("omnivoice", "commercial")
    assert g["verdict"] == "blocked"
    assert "CC-BY-NC" in g["license"]
    assert g["alternative"] == "qwen3-tts"
    assert "NOT" in g["warning"]


def test_guard_personal_use_downgrades_to_caution():
    g = license_guard("f5-tts", "personal")
    assert g["verdict"] == "caution"
    assert "personal" in g["warning"]


def test_guard_clears_permissive_engines():
    for name in ("chatterbox", "qwen3-tts", "cosyvoice3", "dia", "kokoro"):
        g = license_guard(name, "commercial")
        assert g["verdict"] == "cleared", name
        assert g["warning"] == ""


def test_guard_indextts_caution_and_unknown_engine():
    g = license_guard("indextts", "commercial")
    assert g["verdict"] == "caution"
    assert g["alternative"] == "chatterbox"
    g2 = license_guard("some-new-engine", "commercial")
    assert g2["verdict"] == "caution"
    assert "not in the license registry" in g2["warning"]


def test_direct_line_carries_guard_when_engine_given():
    d = direct_line("We made it!", engine="chattts", use="commercial")
    assert d["license"]["verdict"] == "blocked"
    d2 = direct_line("We made it!")
    assert "license" not in d2


def test_direct_scene_warns_in_markdown():
    scene = direct_scene([("female", "Ready?"), ("male", "Ready.")],
                         engine="omnivoice", use="commercial")
    assert scene["license"]["verdict"] == "blocked"
    assert "License warning" in scene["markdown"]


# ---------------------------------------------------------------------------
# dub_plan
# ---------------------------------------------------------------------------

def test_dub_plan_fits_and_gates():
    plan = dub_plan([
        {"speaker": "female", "start_s": 0.0, "end_s": 4.0,
         "text": "So did you read the ending", "target_lang": "en"},
    ])
    line = plan["lines"][0]
    assert line["verdict"] == "fits"
    assert 1.0 < line["required_wps"] <= 3.2
    assert line["required_cps"] > 0
    assert line["engine"] == "chatterbox"
    assert any("whisper" in g for g in line["qc_gates"])
    assert any("mouth-window" in g for g in line["qc_gates"])
    assert plan["summary"]["ready_to_generate"] is True


def test_dub_plan_overfull_suggests_trim():
    plan = dub_plan([
        {"speaker": "male", "start_s": 0.0, "end_s": 3.0,
         "text": " ".join(["word"] * 30), "target_lang": "en"},
    ])
    line = plan["lines"][0]
    assert line["verdict"] == "overfull"
    assert "cut about" in line["advice"]
    assert plan["summary"]["overfull"] == 1
    assert plan["summary"]["ready_to_generate"] is False


def test_dub_plan_tight_band():
    # 13 words in 4 s: pause budget 0.5 s -> 13/3.5 = 3.71 wps -> tight
    plan = dub_plan([
        {"speaker": "female", "start_s": 1.0, "end_s": 5.0,
         "text": " ".join(["word"] * 13), "target_lang": "en"},
    ])
    assert plan["lines"][0]["verdict"] == "tight"


def test_dub_plan_chinese_suggests_qwen_and_counts_cjk():
    plan = dub_plan([
        {"speaker": "female", "start_s": 0.0, "end_s": 4.0,
         "text": "你读到最后了吗", "target_lang": "zh"},
    ])
    line = plan["lines"][0]
    assert line["engine"] == "qwen3-tts"
    assert line["chars"] == 7
    assert line["verdict"] == "fits"


def test_dub_plan_blocked_engine_swaps_to_alternative():
    plan = dub_plan([
        {"speaker": "female", "start_s": 0.0, "end_s": 4.0,
         "text": "So did you read the ending", "target_lang": "en"},
    ], engine="omnivoice", use="commercial")
    line = plan["lines"][0]
    assert line["license"]["verdict"] == "blocked"
    assert line["engine"] == "qwen3-tts"


def test_dub_plan_multi_speaker_note():
    plan = dub_plan([
        {"speaker": "female", "start_s": 0.0, "end_s": 3.0,
         "text": "Ready when you are", "target_lang": "en"},
        {"speaker": "male", "start_s": 3.5, "end_s": 6.0,
         "text": "Then lets go", "target_lang": "en"},
    ])
    assert plan["summary"]["speakers"] == ["female", "male"]
    assert "Dia" in plan["summary"]["scene_note"]


# ---------------------------------------------------------------------------
# MCP + CLI surfaces
# ---------------------------------------------------------------------------

def test_mcp_tools_listed_and_callable(tmp_path):
    from promptforge.mcp_server import handle
    listing = handle({"method": "tools/list", "id": 1})
    names = [t["name"] for t in listing["result"]["tools"]]
    assert "reference_qc" in names and "dub_plan" in names

    p = _write(tmp_path / "ref.wav", _tone_bursts())
    resp = handle({"method": "tools/call", "id": 2, "params": {
        "name": "reference_qc", "arguments": {"path": p}}})
    out = json.loads(resp["result"]["content"][0]["text"])
    assert out["verdict"] == "ready"

    resp = handle({"method": "tools/call", "id": 3, "params": {
        "name": "dub_plan", "arguments": {
            "segments": [{"speaker": "female", "start_s": 0, "end_s": 4,
                          "text": "So did you read the ending",
                          "target_lang": "en"}],
            "engine": "f5-tts", "use": "commercial"}}})
    out = json.loads(resp["result"]["content"][0]["text"])
    assert out["lines"][0]["engine"] == "chatterbox"

    resp = handle({"method": "tools/call", "id": 4, "params": {
        "name": "direct_voice", "arguments": {
            "line": "So, did you read the ending?",
            "speaker": "young woman, early twenties",
            "engine": "omnivoice"}}})
    out = json.loads(resp["result"]["content"][0]["text"])
    assert out["voice_design"]["pitch_range_hz"] == [170, 260]
    assert out["license"]["verdict"] == "blocked"


def test_cli_voice_ref_qc_and_design(tmp_path, capsys):
    from promptforge.cli import main
    p = _write(tmp_path / "ref.wav", _tone_bursts())
    assert main(["voice-ref-qc", p, "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "ready"

    assert main(["voice-direct", "So, did you read the ending?",
                 "--speaker", "young woman, early twenties",
                 "--design"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["age_band"] == "young adult"

    assert main(["voice-direct", "We made it!", "--engine", "omnivoice"]) == 0
    text = capsys.readouterr().out
    assert "WARNING" in text and "blocked" in text

    assert main(["voice-engines"]) == 0
    text = capsys.readouterr().out
    assert "omnivoice" in text and "BLOCKED" in text
