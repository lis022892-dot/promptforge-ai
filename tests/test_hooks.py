"""Opening-hook library (v1.9): GENRE_HOOKS, hook_suggestions, board wiring."""
from promptforge.core import (
    GENRE_HOOKS, GENRE_SITUATIONS, CONTINUATION_SUGGESTIONS, GENRES,
    hook_suggestions, make_storyboard, to_markdown,
)


def test_history_hooks_cover_nine_mechanisms():
    types = [h["type"] for h in GENRE_HOOKS["history"]]
    assert types == [
        "number_barrage", "fate_verdict", "anomalous_scene",
        "outcome_first", "time_place_action", "received_wisdom_reversal",
        "exclusion_reveal", "mechanism_question", "three_node_arc",
    ]


def test_every_hook_has_formula_and_note():
    for genre, hooks in GENRE_HOOKS.items():
        assert hooks, genre
        for h in hooks:
            assert h["formula"].strip() and h["note"].strip(), (genre, h)


def test_history_board_carries_hook_options():
    board = make_storyboard("三国邓艾偷渡阴平灭蜀汉", genre="history")
    assert board["genre"] == "history"
    assert len(board["hook_options"]) == 9
    assert hook_suggestions(board) == board["hook_options"]


def test_unknown_genre_falls_back_to_general_hooks():
    assert hook_suggestions({"genre": "nope"}) == GENRE_HOOKS["general"]
    assert hook_suggestions({}) == GENRE_HOOKS["general"]


def test_hook_suggestions_returns_copies():
    board = make_storyboard("三国邓艾偷渡阴平灭蜀汉", genre="history")
    got = hook_suggestions(board)
    got[0]["formula"] = "mutated"
    assert GENRE_HOOKS["history"][0]["formula"] != "mutated"


def test_markdown_lists_hooks_for_history():
    board = make_storyboard("三国邓艾偷渡阴平灭蜀汉", genre="history")
    md = to_markdown(board)
    assert "## Opening hooks" in md
    assert "number_barrage" in md
    assert "received_wisdom_reversal" in md


def test_v18_genres_have_situations_and_continuations():
    for name in GENRES:
        assert name in GENRE_SITUATIONS, name
        assert name in CONTINUATION_SUGGESTIONS, name
        assert len(CONTINUATION_SUGGESTIONS[name]) == 3, name
