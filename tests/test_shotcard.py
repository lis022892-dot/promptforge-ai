import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.character import make_character_sheet
from promptforge.cli import main as cli_main
from promptforge.cinematic import GENRE_PACKS, lint_prompt
from promptforge.shotcard import (
    DEFECT_CATEGORIES,
    build_shot_card,
    defect_quickref,
    shot_card_to_json,
    shot_card_to_text,
)

SECTIONS = ["[Character lock]", "[Light list]", "[Imperfection list]",
            "[Blocking & performance]", "[Style reference]"]


def test_structure_and_section_order():
    card = build_shot_card("a swordsman in the rain", genre="noir")
    text = shot_card_to_text(card)
    positions = [text.index(s) for s in SECTIONS]
    assert positions == sorted(positions), "lights must come before defects"
    # light list names a key, point sources and the no-fill rule
    assert "Key light:" in text and "Point sources:" in text
    assert "no other fill light" in text


def test_defect_picks_are_two_to_three_families():
    for genre in GENRE_PACKS:
        card = build_shot_card("an original scene", genre=genre)
        families = [d["family"] for d in card["defects"]]
        assert 2 <= len(families) <= 3, genre
        assert all(f in DEFECT_CATEGORIES for f in families), genre
        for d in card["defects"]:
            assert d["sentences"], genre


def test_defect_override_validation():
    card = build_shot_card("a chase", genre="epic", defects=["air", "focus"])
    assert [d["family"] for d in card["defects"]] == ["air", "focus"]
    for bad in (["air"], ["air", "focus", "lens", "light"], ["nope", "alsono"]):
        try:
            build_shot_card("a chase", defects=bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"defects={bad} should raise")


def test_no_filler_words_in_output():
    for genre in GENRE_PACKS:
        card = build_shot_card("an original scene", genre=genre)
        text = shot_card_to_text(card)
        r = lint_prompt(text)
        assert "no empty aesthetic filler words" in r["passed"], (genre, text)
        rj = lint_prompt(shot_card_to_json(card))
        assert "no empty aesthetic filler words" in rj["passed"], genre


def test_json_roundtrip_and_determinism():
    card = build_shot_card("a duel at dawn", genre="epic", dialogue="\"Draw.\"")
    obj = json.loads(shot_card_to_json(card))
    assert obj["format"] == "promptforge.shotcard/1"
    assert obj["blocking"]["dialogue"] == "\"Draw.\""
    assert build_shot_card("a duel at dawn", genre="epic", dialogue="\"Draw.\"") == card


def test_character_lock_reuses_c01_sheet():
    sheet = make_character_sheet("Lily", "long black ponytail", "cream cardigan")
    card = build_shot_card("a campus greeting", genre="romance", character=sheet)
    assert "@C01" in card["character_lock"]
    assert "long black ponytail" in card["character_lock"]
    # beauty genre guardrails ride along
    assert "no acne" in card["guardrails"]


def test_cli_shotcard_text_and_json(capsys):
    assert cli_main(["shotcard", "a swordsman in the rain", "--genre", "noir"]) == 0
    out = capsys.readouterr().out
    assert out.index("[Light list]") < out.index("[Imperfection list]")
    assert cli_main(["shotcard", "a duel at dawn", "--format", "json",
                     "--defects", "air,focus"]) == 0
    obj = json.loads(capsys.readouterr().out)
    assert obj["format"] == "promptforge.shotcard/1"
    assert [d["family"] for d in obj["defects"]] == ["air", "focus"]


def test_cli_shotcard_bad_defects_exit_2(capsys):
    assert cli_main(["shotcard", "a chase", "--defects", "air"]) == 2
    assert "defect families" in capsys.readouterr().err


def test_cli_shotcard_quickref(capsys):
    assert cli_main(["shotcard", "--quickref"]) == 0
    out = capsys.readouterr().out
    assert "film halation" in out and "place" in out


def test_mcp_shot_card_and_share_card_tools():
    from promptforge.mcp_server import handle

    tools = handle({"method": "tools/list", "id": 1})["result"]["tools"]
    names = [t["name"] for t in tools]
    assert "make_shot_card" in names and "share_card" in names

    resp = handle({"method": "tools/call", "id": 2, "params": {
        "name": "make_shot_card",
        "arguments": {"idea": "a swordsman in the rain", "genre": "noir"}}})
    text = resp["result"]["content"][0]["text"]
    assert text.index("[Light list]") < text.index("[Imperfection list]")

    resp = handle({"method": "tools/call", "id": 3, "params": {
        "name": "share_card", "arguments": {"idea": "a funny cat chef"}}})
    text = resp["result"]["content"][0]["text"]
    assert "width:1200px" in text and "1200 × 630" in text


def test_lights_override_and_quickref():
    card = build_shot_card("a lab at night", genre="tech",
                           lights={"key": "one monitor's cold glow from below",
                                   "points": ["the monitor", "two status LEDs"]})
    assert card["lights"]["key"].startswith("one monitor")
    assert card["lights"]["points"] == ["the monitor", "two status LEDs"]
    rows = defect_quickref()
    assert len(rows) >= 5
    for row in rows:
        assert row["effect"] and row["place_light"] and row["write"]
