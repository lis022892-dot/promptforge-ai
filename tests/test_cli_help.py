"""CLI help formatting: every subcommand's help text must render.

argparse interpolates help strings with %-formatting, so a bare
percent sign in help text (e.g. "40-75% with") crashes --help with
ValueError. This shipped in the v1.7.0 narrative-check help and was
caught pre-release on 2026-12-08; the test keeps it from returning.
"""
import pytest

from promptforge.cli import main


def test_top_level_help_renders(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "narrative-check" in out
    assert "40-75%" in out


def test_every_subcommand_help_renders(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    out = capsys.readouterr().out
    # subcommand names appear in the choices line of the usage block
    names = out.split("{", 1)[1].split("}", 1)[0].split(",")
    assert len(names) > 10
    for name in names:
        with pytest.raises(SystemExit) as exc:
            main([name.strip(), "--help"])
        assert exc.value.code == 0, name
        capsys.readouterr()
