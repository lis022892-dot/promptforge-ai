import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.cinematic import build_cinematic_prompt, lint_prompt, GENRE_PACKS
from promptforge.cli import main


def test_five_stages_present():
    out = build_cinematic_prompt("a swordsman waits in a rainy alley", genre="epic")
    for marker in ["Core theme:", "Character & scene:", "Atmosphere & quality:",
                   "Camera rules:", "Storyboard:", "production audio only",
                   "no readable text"]:
        assert marker in out


def test_generated_prompt_passes_lint():
    out = build_cinematic_prompt("a chef plates a dish", genre="product", duration=15)
    r = lint_prompt(out)
    assert r["score"] >= 9, r["missing"]


def test_naive_prompt_scores_low():
    r = lint_prompt("Epic cinematic shot, stunning, 4K, photorealistic, movie-quality, dramatic lighting.")
    assert r["score"] <= 3


def test_beats_cover_duration():
    out = build_cinematic_prompt("a child finds a glowing stone", genre="kids", duration=20)
    assert "0-6s" in out and "14-20s" in out


def test_all_genres_have_packs_and_fallback():
    for g in GENRE_PACKS:
        assert "Core theme:" in build_cinematic_prompt("x", genre=g)
    assert "Core theme:" in build_cinematic_prompt("x", genre="nope")


def test_aspect_and_camera_choices():
    out = build_cinematic_prompt("x", aspect="9:16", camera="alexa")
    assert "Vertical 9:16" in out and "Alexa 65" in out


def test_cli_cinematic_and_lint(tmp_path, capsys):
    assert main(["cinematic", "a robot learns to dance", "--genre", "comedy"]) == 0
    out = capsys.readouterr().out
    assert "Storyboard:" in out
    f = tmp_path / "p.txt"
    f.write_text("cinematic epic 4k stunning", encoding="utf-8")
    assert main(["lint-prompt", str(f)]) == 1
    assert "score:" in capsys.readouterr().out
