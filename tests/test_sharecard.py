import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.cli import main as cli_main
from promptforge.core import make_storyboard
from promptforge.sharecard import share_card_html


def _board():
    return make_storyboard("a funny cat chef", 25, 5, "short")


def test_share_card_size_and_structure():
    page = share_card_html(_board())
    assert page.startswith("<!DOCTYPE html>")
    assert "width:1200px" in page and "height:630px" in page
    assert "1200 × 630" in page
    assert 'class="tl-track"' in page
    assert "PromptForge AI" in page


def test_share_card_is_self_contained():
    page = share_card_html(_board())
    assert "http://" not in page and "https://" not in page
    assert "<link" not in page and "<script" not in page and "src=" not in page
    assert "<style>" in page


def test_share_card_data_matches_board():
    board = _board()
    page = share_card_html(board)
    assert board["title"] in page
    assert f"<b>{board['total_seconds']}s</b>" in page or f"{board['total_seconds']}s" in page
    assert f"<b>{len(board['shots'])}</b>" in page
    # one timeline segment per shot, exactly one hero (the longest)
    assert page.count('class="tl-seg') == len(board["shots"])
    assert page.count("tl-seg hero") == 1
    hero = max(board["shots"], key=lambda s: s["seconds"])
    assert f"Shot {hero['index']}" in page


def test_share_card_escapes_user_text():
    board = make_storyboard('<script>alert(1)</script> & "quotes"', 25, 3, "short")
    page = share_card_html(board)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page and "&amp;" in page


def test_cli_preview_share_card(tmp_path, capsys):
    out_file = tmp_path / "card.html"
    assert cli_main(["preview", "a funny cat chef", "--share-card",
                     "-o", str(out_file)]) == 0
    page = out_file.read_text(encoding="utf-8")
    assert "width:1200px" in page and "height:630px" in page
    assert "1200 × 630" in page
    # the full preview page stays the default without the flag
    assert cli_main(["preview", "a funny cat chef"]) == 0
    assert "Storyboard:" in capsys.readouterr().out


def test_share_card_empty_board_does_not_crash():
    page = share_card_html({"title": "empty", "shots": []})
    assert page.startswith("<!DOCTYPE html>") and "empty" in page
