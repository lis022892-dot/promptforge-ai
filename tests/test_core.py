import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.core import _truncate_words, detect_genre, make_storyboard, to_markdown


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


def test_title_truncation_word_boundary():
    idea = ("a brave little lamb walks across the wide green meadow "
            "toward the distant lighthouse at dawn")
    title = make_storyboard(idea, total_seconds=25, shots=5)["title"]
    assert title.endswith("…")
    core = title[:-1]
    # the cut lands on a word boundary: the title is a whole-word
    # prefix of the idea, never a mid-word tail like "on w"
    assert idea.startswith(core)
    assert idea[len(core)] == " "
    assert len(title) <= 61


def test_title_short_subject_unchanged():
    assert make_storyboard("a funny cat chef", 25, 5)["title"] == "a funny cat chef"
    assert _truncate_words("a funny cat chef", 60) == "a funny cat chef"


def test_title_truncation_cjk_hard_cut():
    idea = "月卷和星樱在海边的草地上追逐蝴蝶" * 5  # no spaces, > 60 chars
    title = make_storyboard(idea, total_seconds=25, shots=5)["title"]
    assert title.endswith("…")
    assert len(title) == 61
    assert idea.startswith(title[:-1])


def test_invalid_duration():
    try:
        make_storyboard("x", total_seconds=2)
    except ValueError:
        return
    raise AssertionError("expected ValueError")
