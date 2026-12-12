"""Evals regression suite: the shipped cases must all pass, and the
runner must actually catch failures (a suite that cannot fail is not a
suite)."""
import json
from pathlib import Path

import pytest

from promptforge.cli import main
from promptforge.evals import format_report, load_cases, run_suite

REPO_ROOT = Path(__file__).resolve().parent.parent
CASES_FILE = REPO_ROOT / "evals" / "cases.json"


def test_shipped_suite_is_large_enough_and_all_pass():
    cases = load_cases(CASES_FILE)
    assert len(cases) >= 15
    summary = run_suite(cases)
    failures = {r["id"]: r["failures"] for r in summary["results"] if not r["ok"]}
    assert summary["failed"] == 0, failures
    assert summary["passed"] == summary["total"] == len(cases)


def test_shipped_suite_covers_every_kind():
    kinds = {c["kind"] for c in load_cases(CASES_FILE)}
    assert kinds == {"lint", "cinematic", "storyboard", "fix", "dialect", "batch",
                     "qc", "subtitles", "shotcard", "auto", "narrative",
                     "dryrun", "case_ref", "motion", "motion_design",
                     "realism", "v25", "shotspec"}


def test_runner_catches_a_wrong_assertion():
    cases = [{"id": "deliberately-wrong", "kind": "lint",
              "prompt": "epic cinematic 4K video of a swordsman",
              "expect": {"score_min": 10}}]
    summary = run_suite(cases)
    assert summary["failed"] == 1
    assert "lint score" in summary["results"][0]["failures"][0]


def test_runner_catches_a_crashing_case():
    cases = [{"id": "bad-board", "kind": "storyboard", "idea": "x",
              "seconds": 9999, "expect": {}}]
    summary = run_suite(cases)
    assert summary["failed"] == 1
    assert summary["results"][0]["failures"][0].startswith("error:")


def test_runner_rejects_unknown_kind():
    summary = run_suite([{"id": "mystery", "kind": "nope", "expect": {}}])
    assert summary["failed"] == 1
    assert "unknown case kind" in summary["results"][0]["failures"][0]


def test_load_cases_rejects_empty_file(tmp_path):
    f = tmp_path / "empty.json"
    f.write_text('{"cases": []}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_cases(f)


def test_format_report_shape():
    summary = run_suite([{"id": "ok-case", "kind": "lint", "prompt": "x",
                          "expect": {"score_max": 10}}])
    report = format_report(summary)
    assert report.startswith("eval: 1/1 cases passed")
    assert "[PASS] ok-case (lint)" in report


def test_cli_eval_runs_shipped_suite(capsys):
    rc = main(["eval", "--file", str(CASES_FILE)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "cases passed" in out and "[FAIL]" not in out


def test_cli_eval_json_format(capsys):
    rc = main(["eval", "--file", str(CASES_FILE), "--format", "json"])
    assert rc == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["failed"] == 0 and summary["total"] >= 15


def test_cli_eval_missing_file_is_a_clean_error(capsys):
    rc = main(["eval", "--file", "does-not-exist.json"])
    assert rc == 2
    assert "cannot load eval cases" in capsys.readouterr().err
