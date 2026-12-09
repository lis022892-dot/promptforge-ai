"""Dialect layer: documented per-model limits, validation, CLI wiring."""
import pytest

from promptforge.cli import main
from promptforge.core import make_storyboard
from promptforge.dialects import (
    DIALECTS, dialect_doc, get_dialect, validate_board, validate_prompt_text,
)


def test_registry_has_seedance_and_kling():
    assert set(DIALECTS) == {"seedance", "kling", "veo", "sora", "muse"}
    with pytest.raises(ValueError):
        get_dialect("runway")


def test_seedance_limits_match_documentation():
    d = get_dialect("seedance")
    assert (d.min_seconds, d.max_seconds) == (4, 15)
    assert {"16:9", "9:16", "1:1", "21:9"} <= set(d.aspects)
    assert d.negative_mode == "inline"


def test_kling_limits_match_documentation():
    d = get_dialect("kling")
    assert d.max_seconds == 15
    assert set(d.aspects) == {"16:9", "9:16", "1:1"}
    assert d.max_prompt_chars == 2500
    assert d.negative_mode == "separate_field"


def test_dialect_docs_exist_and_carry_key_facts():
    s = dialect_doc("seedance")
    assert "@Image 1" in s and "15" in s and "9" in s  # ref syntax, output cap, image cap
    k = dialect_doc("kling")
    assert "negative_prompt" in k and "2,500" in k


def test_duration_over_limit_warns():
    w = validate_prompt_text("a prompt", "seedance", duration=25)
    assert any("15s single-generation maximum" in x for x in w)
    assert validate_prompt_text("a prompt", "seedance", duration=10) == []
    assert validate_prompt_text("a prompt", "kling", duration=2) != []  # below 3s min


def test_aspect_validation():
    assert validate_prompt_text("x", "kling", aspect="16:9") == []
    w = validate_prompt_text("x", "kling", aspect="4:3")
    assert any("not supported" in x for x in w)
    assert validate_prompt_text("x", "seedance", aspect="4:3") == []


def test_kling_prompt_char_cap():
    assert validate_prompt_text("x" * 2500, "kling") == []
    w = validate_prompt_text("x" * 2600, "kling")
    assert any("2,500" in x or "2500" in x for x in w)
    assert validate_prompt_text("x" * 5000, "seedance") == []  # no documented cap


def test_kling_inline_negative_section_warns():
    text = "A cat walks.\nNegative: blur, watermark"
    w = validate_prompt_text(text, "kling")
    assert any("negative_prompt field" in x for x in w)
    assert validate_prompt_text(text, "seedance") == []  # inline is Seedance's mode


def test_seedance_reference_role_warning():
    text = "Use the reference image as the mood, a castle at dusk"
    w = validate_prompt_text(text, "seedance")
    assert any("@Image 1" in x for x in w)
    ok = "Use @Image 1 as the first frame, a castle at dusk"
    assert validate_prompt_text(ok, "seedance") == []


def test_board_validation_splits_long_storyboard():
    board = make_storyboard("a cat chef", 25, 5, "short")
    w = validate_board(board, "seedance")
    assert any("shot by shot" in x for x in w)
    short = make_storyboard("a cat chef", 10, 2, "youtube")
    assert validate_board(short, "kling") == []


def test_cli_cinematic_model_target_warns_on_stderr(capsys):
    rc = main(["cinematic", "a swordsman in the rain", "--duration", "25",
               "--model-target", "seedance"])
    assert rc == 0
    err = capsys.readouterr().err
    assert "model-target warning" in err and "15s" in err


def test_cli_cinematic_no_target_no_warnings(capsys):
    rc = main(["cinematic", "a swordsman in the rain", "--duration", "25"])
    assert rc == 0
    assert "model-target warning" not in capsys.readouterr().err


def test_cli_storyboard_model_target(capsys):
    rc = main(["storyboard", "a cat chef", "--seconds", "25",
               "--model-target", "kling", "--format", "json"])
    assert rc == 0
    captured = capsys.readouterr()
    assert "model-target warning" in captured.err
    assert captured.out.strip().startswith("{")  # stdout stays clean JSON
