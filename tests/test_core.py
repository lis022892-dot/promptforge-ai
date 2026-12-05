import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.core import detect_genre, make_storyboard, to_markdown


def test_healing_genre_cn():
    name, _ = detect_genre("一只小羊的治愈日常")
    assert name == "healing"


def test_storyboard_shape():
    b = make_storyboard("a funny cat chef", total_seconds=25, shots=5)
    assert b["genre"] == "comedy"
    assert len(b["shots"]) == 5
    assert sum(s["seconds"] for s in b["shots"]) == 25.0
    assert all(s["negative_prompt"] for s in b["shots"])
    assert "Shot 1" in to_markdown(b)


def test_invalid_duration():
    try:
        make_storyboard("x", total_seconds=2)
    except ValueError:
        return
    raise AssertionError("expected ValueError")
