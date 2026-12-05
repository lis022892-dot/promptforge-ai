import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.character import character_to_markdown, make_character_sheet


def test_sheet_shape():
    s = make_character_sheet("Mooncurl", "cream-yellow lamb, moon curls on head", "mint moon pajamas and orange scarf")
    assert s["name"] == "Mooncurl"
    assert len(s["turnaround_prompts"]) == 6
    assert len(s["expression_prompts"]) == 6
    assert "never redesign" in s["consistency_lock_prompt"]
    md = character_to_markdown(s)
    assert "# Character Sheet: Mooncurl" in md
    assert "## Do" in md and "## Don't" in md
