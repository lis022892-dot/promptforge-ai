import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.cinematic import lint_prompt
from promptforge.cli import main
from promptforge.fixprompt import fix_prompt, format_fix_report

NAIVE = "epic cinematic 4K video of a swordsman, stunning, amazing quality"


def test_fix_prompt_lifts_score_significantly():
    r = fix_prompt(NAIVE)
    assert r["before"]["score"] <= 3, r["before"]
    assert r["after"]["score"] >= 9, r["after"]["missing"]
    assert r["after"]["score"] - r["before"]["score"] >= 6


def test_fix_prompt_output_is_the_cinematic_structure():
    r = fix_prompt(NAIVE)
    for marker in ["Core theme:", "Character & scene:", "Atmosphere & quality:",
                   "Camera rules:", "Storyboard:", "production audio only",
                   "no readable text"]:
        assert marker in r["fixed"]
    # and the fixed text really is what lint scored
    assert lint_prompt(r["fixed"])["score"] == r["after"]["score"]


def test_fix_prompt_genre_autodetect_and_override():
    r = fix_prompt("a funny cat chef in a tiny kitchen, comedy gold")
    assert r["genre"] == "comedy"
    r2 = fix_prompt("a funny cat chef in a tiny kitchen, comedy gold", genre="horror")
    assert r2["genre"] == "horror"
    assert "found-footage dread" in r2["fixed"]


def test_fix_prompt_aspect_detection():
    assert fix_prompt("a vertical phone video of a dancer")["aspect"] == "9:16"
    assert fix_prompt("a wide cinematic shot of a valley")["aspect"] == "16:9"
    assert fix_prompt("anything", aspect="9:16")["aspect"] == "9:16"
    assert "Vertical 9:16" in fix_prompt("anything", aspect="9:16")["fixed"]


def test_fix_prompt_rejects_empty():
    try:
        fix_prompt("   ")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for empty prompt")


def test_cli_fix_prompt_text_and_file(tmp_path, capsys):
    assert main(["fix-prompt", NAIVE]) == 0
    out = capsys.readouterr().out
    assert "fix-prompt:" in out and "-> " in out and "--- fixed prompt ---" in out
    assert format_fix_report(fix_prompt(NAIVE)).splitlines()[0] in out

    f = tmp_path / "naive.txt"
    f.write_text(NAIVE, encoding="utf-8")
    assert main(["fix-prompt", "--file", str(f)]) == 0
    assert "--- fixed prompt ---" in capsys.readouterr().out


def test_mcp_new_tools_and_old_tools_intact():
    from promptforge.mcp_server import handle

    listing = handle({"method": "tools/list", "id": 1})["result"]["tools"]
    names = [t["name"] for t in listing]
    for old in ["make_storyboard", "storyboard_srt", "make_character_sheet", "check_skill"]:
        assert old in names
    assert "preview_storyboard" in names and "fix_prompt" in names

    resp = handle({"method": "tools/call", "id": 2,
                   "params": {"name": "fix_prompt", "arguments": {"prompt": NAIVE}}})
    text = resp["result"]["content"][0]["text"]
    assert "fix-prompt:" in text and "Core theme:" in text

    resp = handle({"method": "tools/call", "id": 3,
                   "params": {"name": "preview_storyboard", "arguments": {"idea": "a funny cat chef", "shots": 2}}})
    text = resp["result"]["content"][0]["text"]
    assert text.startswith("<!DOCTYPE html>") and "Shot 2" in text
