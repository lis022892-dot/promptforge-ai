"""v1.3.1: eval cases ship inside the package.

Regression guard for the clean-install smoke finding: after
``pip install promptforge-video``, ``promptforge eval`` used to fail
outside a repo checkout because the default cases path was
repo-relative. The cases now ship as package data, the resolver
prefers an explicit ``--file``, then a checkout's
``evals/cases.json``, then the packaged copy — and a sync test keeps
the two copies byte-identical so they can never drift.
"""
from __future__ import annotations

from pathlib import Path

from promptforge.evals import load_cases, resolve_cases_path, run_suite

REPO_ROOT = Path(__file__).resolve().parent.parent
REPO_CASES = REPO_ROOT / "evals" / "cases.json"
PACKAGED_CASES = (
    REPO_ROOT / "src" / "promptforge" / "data" / "evals" / "cases.json"
)


def test_packaged_cases_exist_and_match_repo_copy():
    assert PACKAGED_CASES.is_file()
    assert PACKAGED_CASES.read_bytes() == REPO_CASES.read_bytes()


def test_packaged_cases_load_and_pass():
    cases = load_cases(PACKAGED_CASES)
    assert len(cases) == 133  # 123 + 10 v2.5 parameter-layer cases
    summary = run_suite(cases)
    assert summary["failed"] == 0, summary


def test_resolver_prefers_explicit_file(tmp_path):
    custom = tmp_path / "mine.json"
    custom.write_text("{}", encoding="utf-8")
    assert resolve_cases_path(custom) == custom
    assert resolve_cases_path(str(custom)) == custom


def test_resolver_falls_back_to_packaged_outside_repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no evals/cases.json here
    resolved = resolve_cases_path()
    assert resolved == PACKAGED_CASES
    assert resolved.is_file()


def test_resolver_prefers_repo_copy_in_checkout(monkeypatch):
    monkeypatch.chdir(REPO_ROOT)
    assert resolve_cases_path() == Path("evals/cases.json")
