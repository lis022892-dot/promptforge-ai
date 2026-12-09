"""Voice gender/identity gate: transcription checks words, ears
check identity. Median F0 is sanity-checked against the expected
speaker band, and every take requires a human listen test."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import promptforge.voice as voice
from promptforge.voice import gender_sanity, score_take, score_takes, takes_report

LINE = "So did you read the ending"


def _metrics(f0):
    return {"path": "take.wav", "duration_s": 2.0, "median_f0_hz": f0,
            "f0_range_semitones": 5.0, "voiced_fraction": 0.8,
            "voiced_s": 2.0, "pauses_s": [0.3], "pause_count": 1,
            "loudness_dynamics_db": 6.0, "terminal_rise": 1.0}


def test_gender_sanity_female_match():
    g = gender_sanity(210, "female")
    assert g["verdict"] == "match"
    assert g["expected_band_hz"] == [170, 260]
    assert g["expected_gender"] == "female"
    assert g["age_band"] == "young adult"


def test_gender_sanity_female_borderline_within_15_percent():
    # band 170-260; 15% below 170 is 144.5, so 150 is borderline
    assert gender_sanity(150, "female")["verdict"] == "borderline"
    # 15% above 260 is 299, so 290 is borderline too
    assert gender_sanity(290, "female")["verdict"] == "borderline"


def test_gender_sanity_female_mismatch_sounds_male_range():
    g = gender_sanity(110, "female")
    assert g["verdict"] == "mismatch"
    assert "male" in g["reason"]


def test_gender_sanity_male_match_and_mismatch():
    assert gender_sanity(120, "male")["verdict"] == "match"
    g = gender_sanity(210, "male")
    assert g["verdict"] == "mismatch"
    assert "female" in g["reason"]


def test_gender_sanity_unknown_cases():
    assert gender_sanity(210, "unspecified")["verdict"] == "unknown"
    assert gender_sanity(0, "female")["verdict"] == "unknown"
    assert gender_sanity(210, "robot")["verdict"] == "unknown"
    assert gender_sanity(210, "robot")["expected_gender"] == "unspecified"


def test_gender_sanity_normalizes_case_and_age_band():
    g = gender_sanity(120, "Male", "senior")
    assert g["verdict"] == "match"
    assert g["expected_band_hz"] == [80, 130]


def test_score_take_gender_mismatch_drops_40():
    baseline = score_take(_metrics(110), LINE)
    gated = score_take(_metrics(110), LINE, expected_gender="female")
    assert baseline["score"] - gated["score"] >= 40
    assert any("gender" in r for r in gated["reasons"])
    assert gated["gender_check"]["verdict"] == "mismatch"


def test_score_take_gender_borderline_drops_10():
    baseline = score_take(_metrics(150), LINE)
    gated = score_take(_metrics(150), LINE, expected_gender="female")
    assert baseline["score"] - gated["score"] == 10
    assert gated["gender_check"]["verdict"] == "borderline"


def test_score_take_gender_match_no_drop():
    baseline = score_take(_metrics(210), LINE)
    gated = score_take(_metrics(210), LINE, expected_gender="female")
    assert gated["score"] == baseline["score"]
    assert gated["gender_check"]["verdict"] == "match"


def test_listen_test_required_always():
    plain = score_take(_metrics(210), LINE)
    assert plain["gender_check"] is None
    assert plain["listen_test_required"] is True
    assert "机器查台词" in plain["listen_test_note"]
    gated = score_take(_metrics(110), LINE, expected_gender="female")
    assert gated["listen_test_required"] is True
    assert gated["listen_test_note"] == plain["listen_test_note"]


def test_score_takes_carries_gender_check(monkeypatch):
    monkeypatch.setattr(voice, "analyze_wav", lambda p: _metrics(110))
    rows = score_takes(["a.wav"], LINE, expected_gender="female")
    assert rows[0]["gender_check"]["verdict"] == "mismatch"
    assert rows[0]["listen_test_required"] is True
    # positional backward compatibility: score_takes(paths, line)
    rows = score_takes(["a.wav"], LINE)
    assert rows[0]["gender_check"] is None
    assert rows[0]["listen_test_required"] is True


def test_takes_report_gender_line_and_listen_section(monkeypatch):
    monkeypatch.setattr(voice, "analyze_wav", lambda p: _metrics(110))
    report = takes_report(["a.wav"], LINE, expected_gender="female")
    assert "Gender check" in report
    assert "mismatch" in report
    assert "Listen test required" in report
    assert "机器查台词" in report


def test_takes_report_listen_section_without_gender(monkeypatch):
    monkeypatch.setattr(voice, "analyze_wav", lambda p: _metrics(210))
    report = takes_report(["a.wav"], LINE)
    assert "Gender check" not in report
    assert "Listen test required" in report
    assert report.rstrip().endswith("机器查台词，人耳查像不像）。")
