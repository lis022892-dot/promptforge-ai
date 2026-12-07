import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.cli import main
from promptforge.core import make_storyboard
from promptforge.preview import board_to_html, load_board_json


def _board():
    return make_storyboard("a funny cat chef", 25, 5, "short")


def test_html_structure_and_fields():
    page = board_to_html(_board())
    assert page.startswith("<!DOCTYPE html>")
    assert "<title>Storyboard: a funny cat chef</title>" in page
    # every shot card carries its beat, timestamps, camera, prompt and voiceover
    for shot in _board()["shots"]:
        assert f"<h2>Shot {shot['index']}</h2>" in page
        assert shot["beat"] in page
        assert html.escape(shot["visual_prompt"]) in page
        assert shot["voiceover_en"] in page
        assert shot["camera"] in page
    shots = _board()["shots"]
    assert f"{shots[0]['start']:g}–{shots[0]['end']:g}s" in page
    assert f"{shots[-1]['start']:g}–{shots[-1]['end']:g}s" in page
    assert "Platform note" in page and "Consistency lock" in page
    # v1.2 design system: timeline, semantic tags, no emoji in the title
    assert 'class="tl-track"' in page
    assert 'class="tag"' in page
    assert "🎬" not in page


def test_css_token_discipline():
    page = board_to_html(_board())
    css = page.split("<style>")[1].split("</style>")[0]
    root, rest = css.split("}", 1)
    # literal colors live in :root only (print overrides redeclare tokens)
    for token in ("#0f1115", "#171b26", "#8ea0ff", "font-family:-apple-system"):
        assert token not in rest
    assert "var(--paper)" in rest and "var(--ink)" in rest
    # inline styles carry data-driven values only
    import re
    for style in re.findall(r'style="([^"]*)"', page):
        assert style.startswith("--seg:") or "flex:" in style


def test_html_is_fully_self_contained():
    page = board_to_html(_board())
    assert "http://" not in page and "https://" not in page
    assert "<link" not in page and "<script" not in page and "src=" not in page
    assert "<style>" in page  # inline CSS only


def test_html_escapes_user_text():
    board = make_storyboard('<script>alert(1)</script> & "quotes"', 25, 3, "short")
    page = board_to_html(board)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page and "&amp;" in page


def test_load_board_json_roundtrip(tmp_path):
    f = tmp_path / "board.json"
    f.write_text(json.dumps(_board(), ensure_ascii=False), encoding="utf-8")
    loaded = load_board_json(f)
    assert loaded["title"] == "a funny cat chef"
    assert board_to_html(loaded).startswith("<!DOCTYPE html>")


def test_load_board_json_rejects_garbage(tmp_path):
    f = tmp_path / "bad.json"
    f.write_text('{"nope": true}', encoding="utf-8")
    try:
        load_board_json(f)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for non-storyboard JSON")


def test_cli_preview_from_idea_and_json(tmp_path, capsys):
    out = tmp_path / "page.html"
    assert main(["preview", "a funny cat chef", "-o", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
    capsys.readouterr()

    board_json = tmp_path / "board.json"
    assert main(["storyboard", "a funny cat chef", "--format", "json"]) == 0
    board_json.write_text(capsys.readouterr().out, encoding="utf-8")
    out2 = tmp_path / "page2.html"
    assert main(["preview", "--from-json", str(board_json), "-o", str(out2)]) == 0
    assert "Shot 5" in out2.read_text(encoding="utf-8")


def test_cli_preview_stdout(capsys):
    assert main(["preview", "a funny cat chef", "--shots", "2"]) == 0
    page = capsys.readouterr().out
    assert page.startswith("<!DOCTYPE html>") and "Shot 2" in page
