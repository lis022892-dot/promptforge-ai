"""Dialect layer v2: Veo + Sora documented limits, discrete durations."""
import pytest

from promptforge.cli import main
from promptforge.dialects import (
    TARGETS, dialect_doc, get_dialect, validate_prompt_text,
)


def test_veo_limits_match_google_documentation():
    d = get_dialect("veo")
    assert d.allowed_durations == frozenset({4, 6, 8})
    assert (d.min_seconds, d.max_seconds) == (4, 8)
    assert set(d.aspects) == {"16:9", "9:16"}
    assert d.negative_mode == "separate_field"
    assert d.negative_field == "negativePrompt"
    assert d.max_prompt_chars is None  # no documented prompt cap


def test_sora_limits_match_openai_documentation():
    d = get_dialect("sora")
    assert d.allowed_durations == frozenset({4, 8, 12, 16, 20})
    assert (d.min_seconds, d.max_seconds) == (4, 20)
    assert set(d.aspects) == {"16:9", "9:16"}
    assert d.negative_mode == "inline"  # no negative-prompt parameter exists


def test_v2_docs_carry_key_facts():
    v = dialect_doc("veo")
    assert "negativePrompt" in v and "4 s, 6 s or 8 s" in v
    s = dialect_doc("sora")
    assert "4, 8, 12, 16 or 20" in s and "Dialogue" in s


def test_discrete_duration_validation():
    for ok in (4, 6, 8):
        assert validate_prompt_text("x", "veo", duration=ok) == []
    w = validate_prompt_text("x", "veo", duration=5)
    assert any("not a documented generation length" in x for x in w)
    assert validate_prompt_text("x", "sora", duration=12) == []
    w = validate_prompt_text("x", "sora", duration=10)
    assert any("4s/8s/12s/16s/20s" in x for x in w)
    # Range models (seedance/kling) accept any in-range duration.
    assert validate_prompt_text("x", "seedance", duration=7) == []
    assert validate_prompt_text("x", "kling", duration=7) == []


def test_veo_inline_negative_names_negative_prompt_parameter():
    w = validate_prompt_text("A beach.\nNegative: blur", "veo")
    assert any("negativePrompt" in x for x in w)
    # Sora has no separate field, so the same text is not flagged there.
    assert validate_prompt_text("A beach.\nNegative: blur", "sora") == []


def test_veo_and_sora_aspect_validation():
    assert validate_prompt_text("x", "veo", aspect="9:16") == []
    assert validate_prompt_text("x", "veo", aspect="1:1") != []
    assert validate_prompt_text("x", "sora", aspect="21:9") != []


def test_targets_include_v2_models():
    assert TARGETS == ["none", "kling", "muse", "seedance", "sora", "veo"]


def test_cli_cinematic_veo_target_warns(capsys):
    rc = main(["cinematic", "a lighthouse at dusk", "--duration", "25",
               "--model-target", "veo"])
    assert rc == 0
    err = capsys.readouterr().err
    assert "model-target warning" in err and "Veo" in err


def test_cli_storyboard_sora_target_clean_stdout(capsys):
    rc = main(["storyboard", "a cat chef", "--seconds", "10",
               "--model-target", "sora", "--format", "json"])
    assert rc == 0
    captured = capsys.readouterr()
    assert "not a documented generation length" in captured.err
    assert captured.out.strip().startswith("{")
