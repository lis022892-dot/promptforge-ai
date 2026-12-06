"""v1.1: the character lock is a three-part identity lock — token,
enumerated inherit list, do-not-inherit list, cross-shot clause
(the structure from the round-2 study of the big prompt collections)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.character import character_to_markdown, make_character_sheet
from promptforge.cinematic import build_cinematic_prompt


def _sheet():
    return make_character_sheet(
        "Mira", "long black hair, round face, green eyes",
        "red coat and black boots", palette="warm reds", personality="quiet and brave")


def test_token_and_asset_id_align_with_storyboard_numbering():
    s = _sheet()
    assert s["asset_id"] == "C01" and s["token"] == "@C01"
    assert s["identity_lock"]["token"] == "@C01"


def test_inherit_list_is_enumerated_item_by_item():
    inherit = _sheet()["identity_lock"]["inherit"]
    # identity + one entry per appearance fragment + outfit + palette + personality
    assert inherit[0].startswith("identity")
    assert "appearance: long black hair" in inherit
    assert "appearance: round face" in inherit
    assert "appearance: green eyes" in inherit
    assert any(i.startswith("outfit") and "red coat" in i for i in inherit)
    assert any("warm reds" in i for i in inherit)
    assert any("quiet and brave" in i for i in inherit)


def test_do_not_inherit_list_covers_reference_donations():
    dni = " ".join(_sheet()["identity_lock"]["do_not_inherit"]).lower()
    for donor in ("background", "pose", "composition", "lighting", "text", "cloning"):
        assert donor in dni


def test_cross_shot_clause_names_the_breaking_moments():
    clause = _sheet()["identity_lock"]["cross_shot"].lower()
    for moment in ("head turns", "looking down", "speaking", "hand passing near the face"):
        assert moment in clause
    assert "not inherited" in clause


def test_lock_prompt_renders_all_three_parts():
    lock = _sheet()["consistency_lock_prompt"]
    assert lock.startswith("@C01")
    assert "Inherit (copy exactly, every shot):" in lock
    assert "Do not inherit:" in lock
    assert "Cross-shot clause:" in lock
    assert "never redesign" in lock


def test_markdown_has_identity_lock_sections():
    md = character_to_markdown(_sheet())
    assert "## Identity lock (three-part)" in md
    assert "### Inherit" in md and "### Do not inherit" in md
    assert "Asset: C01 (token @C01)" in md


def test_cinematic_character_uses_the_token_lock():
    out = build_cinematic_prompt("a duel at dawn", character="Mira, long black hair")
    assert "@C01 identity lock" in out
    assert "head turns" in out and "restate @C01 in every beat" in out
