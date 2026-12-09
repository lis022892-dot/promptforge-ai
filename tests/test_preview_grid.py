"""Grid storyboard export (v1.9): board_to_grid_html.

Pins the print-sheet contract: 3-column pages of 6 (3x2) or 9
(3x3) panels with print page breaks, six sections per panel
(description / camera / lighting / art direction / prompt /
review), the 16:9 keyframe slot (local relative image or SNAP
placeholder, never a remote or data: URL), review badges
(pass/warn/block, 未审核 without review data), and the same
escaping discipline as board_to_html.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.core import GENRES, make_storyboard
from promptforge.preview import board_to_grid_html

SECTIONS = ("Description", "Camera", "Lighting", "Art direction",
            "Prompt", "Review")


def _board(shots=5, **kw):
    return make_storyboard("a funny cat chef", 25, shots, "short", **kw)


def test_grid_structure_and_six_sections():
    page = board_to_grid_html(_board(), 6)
    assert page.startswith("<!DOCTYPE html>")
    assert "<title>Storyboard grid: a funny cat chef</title>" in page
    for heading in SECTIONS:
        assert page.count(f"<h3>{heading}</h3>") == 5
    for shot in _board()["shots"]:
        assert f"<h2>Shot {shot['index']}</h2>" in page
        assert shot["beat"] in page
        assert shot["verb_task"] in page
        assert shot["shot_size"] in page
        assert shot["camera_move"] in page
    # negative prompt folds into <details>, visual prompt is a code block
    assert page.count("<details>") == 5
    assert "Negative prompt" in page
    assert "<code>" in page


def test_grid_pagination_and_sizes():
    page = board_to_grid_html(_board(shots=10), 6)
    assert "Page 1 of 2" in page and "Page 2 of 2" in page
    assert "repeat(3,minmax(0,1fr))" in page
    assert "break-after:page" in page
    page9 = board_to_grid_html(_board(shots=10), 9)
    assert "Page 1 of 2" in page9 and "Page 2 of 2" in page9
    assert "3×3" in page9
    assert "3×2" in page
    with pytest.raises(ValueError):
        board_to_grid_html(_board(), 4)


def test_grid_lighting_and_art_backfill():
    board = _board(genre="epic")
    page = board_to_grid_html(board, 6)
    assert f"Key: {board['lights']['key']}" in page
    assert board["lights"]["points"][0] in page
    assert GENRES["epic"]["style"] in page
    assert "Tags:" in page and "Style exclusions:" in page


def test_grid_lighting_falls_back_to_genre_style():
    board = _board()
    del board["lights"]
    page = board_to_grid_html(board, 6)
    assert "no light list" in page
    assert GENRES[board["genre"]]["style"] in page


def test_grid_snap_placeholder_without_keyframe():
    page = board_to_grid_html(_board(), 6)
    assert "SNAP-00 → SNAP-01" in page
    assert "<img" not in page


def _board_with_keyframe(path):
    board = _board()
    board["assets"].append({
        "id": "KF01", "type": "keyframe", "label": "hook frame",
        "reference": {"path": path, "scope": "frame"},
        "lock_text": "", "first_shot": 1, "shots": [1],
        "canonical": False, "snapshot_id": "SNAP-01"})
    board["shots"][0]["asset_refs"].append("KF01")
    return board


def test_grid_keyframe_local_image():
    page = board_to_grid_html(_board_with_keyframe("frames/kf1.jpg"), 6)
    assert '<img src="frames/kf1.jpg"' in page
    assert 'alt="Shot 1 keyframe KF01"' in page


def test_grid_keyframe_remote_and_data_urls_refused():
    for path in ("https://example.com/kf1.jpg", "//cdn.example.com/k.jpg",
                 "data:image/png;base64,iVBORw0KGgo=", "/abs/kf1.jpg"):
        page = board_to_grid_html(_board_with_keyframe(path), 6)
        assert "<img" not in page, path
        assert "SNAP-00 → SNAP-01" in page


def test_grid_unreviewed_without_review():
    page = board_to_grid_html(_board(), 6)
    assert page.count("未审核") >= 5
    assert 'class="badge badge-unreviewed"' in page
    assert 'class="badge badge-pass"' not in page


def test_grid_review_badges_and_findings():
    review = {
        1: {"score": 18, "max": 18, "findings": [], "beat_role": "hook"},
        2: {"score": 15, "max": 18, "missing": ["named_negatives"]},
        3: {"findings": [{"severity": "error", "rule": "N1",
                          "message": "no turn in this shot"}]},
        4: {"status": "warn"},
        # shot 5 absent -> unreviewed
    }
    page = board_to_grid_html(_board(), 6, review=review)
    assert "badge-pass" in page and "lint 18/18" in page
    assert "beat role: hook" in page
    assert "badge-warn" in page and "missing: named_negatives" in page
    assert "badge-block" in page and "no turn in this shot" in page
    assert "未审核" in page


def test_grid_review_list_form():
    review = [{"score": 9, "max": 18}, None, None, None, None]
    page = board_to_grid_html(_board(), 6, review=review)
    assert "badge-block" in page  # 9/18 < 0.6 blocks


def test_grid_escapes_user_text():
    board = make_storyboard('<script>alert(1)</script> & "quotes"',
                            25, 3, "short")
    page = board_to_grid_html(
        board, 6,
        review={1: {"findings": [{"severity": "warn", "rule": "X",
                                  "message": "<img src=x onerror=1>"}]}})
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page and "&amp;" in page
    assert "<img src=x" not in page
    assert "&lt;img src=x" in page


def test_grid_is_self_contained():
    page = board_to_grid_html(_board(), 9)
    assert "<script" not in page and "<link" not in page
    assert "http://" not in page and "https://" not in page
    assert "<style>" in page
