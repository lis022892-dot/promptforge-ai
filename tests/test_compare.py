"""compare: local storyboard vs cinematic prompt, one table, offline."""
from promptforge.cli import main
from promptforge.compare import compare_idea, format_compare


def test_compare_structure():
    r = compare_idea("a lone swordsman in the rain at night")
    labels = [row[0] for row in r["rows"]]
    assert "Cinematic lint" in labels
    assert r["cine_lint"]["score"] == 15
    assert r["board_lint"]["score"] < r["cine_lint"]["score"]


def test_compare_format_is_readable_table():
    out = format_compare(compare_idea("a funny cat chef"))
    assert out.startswith("# Compare: a funny cat chef")
    assert "storyboard:" in out and "cinematic:" in out
    assert "Rule of thumb" in out


def test_compare_cli(capsys):
    assert main(["compare", "a funny cat chef"]) == 0
    out = capsys.readouterr().out
    assert "# Compare: a funny cat chef" in out
    assert "--- storyboard ---" not in out  # table only by default


def test_compare_cli_full(capsys):
    assert main(["compare", "a funny cat chef", "--full"]) == 0
    out = capsys.readouterr().out
    assert "--- storyboard ---" in out and "--- cinematic ---" in out
