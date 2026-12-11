"""v1.9 integration: CLI/MCP wiring for the casebook, dry run,
asset registry, panel grid and _meta traceability.

The sibling modules (meta/dryrun/casebook/assets/preview) carry
their own unit tests; this file pins the seams: every new CLI flag
and MCP argument actually reaches its module, exit codes mean what
the help says, and _meta lands on boards, manifests and ledgers.
"""
import json

import pytest

from promptforge import __version__
from promptforge.assets import scaffold_from_board
from promptforge.auto import build_auto_package
from promptforge.cli import main
from promptforge.core import make_storyboard
from promptforge.dryrun import dry_run
from promptforge.meta import bump_review, read_meta

IDEA = "a lighthouse keeper watches a storm roll in"
MILK = "a slow-motion milk wave product shot"


def _board_file(tmp_path, **kw):
    board = make_storyboard(IDEA, 15, 3, **kw)
    path = tmp_path / "board.json"
    path.write_text(json.dumps(board), encoding="utf-8")
    return path, board


# ---------------------------------------------------------------- _meta

def test_meta_stamped_on_board_manifest_and_ledger():
    board = make_storyboard(IDEA, 15, 3)
    meta = read_meta(board)
    assert meta["stage"] == "storyboard"
    assert meta["source"] == "make_storyboard"
    assert meta["review_round"] == 0
    assert meta["director_approved"] is False
    assert meta["promptforge_version"] == __version__

    result = build_auto_package(IDEA, seconds=20, write=False)
    mmeta = read_meta(result["manifest"])
    assert mmeta["stage"] == "manifest"
    assert mmeta["source"] == "build_auto_package"
    shipped = json.loads(result["files"]["manifest.json"])
    assert shipped["_meta"]["stage"] == "manifest"
    assert json.loads(result["files"]["storyboard.json"])["_meta"][
        "stage"] == "storyboard"

    ledger = scaffold_from_board(board)
    assert read_meta(ledger)["stage"] == "asset_ledger"

    bumped = bump_review(board, "approve")
    assert bumped["director_approved"] is True


# ------------------------------------------------------------------ CLI

def test_cli_cases_list_and_show(capsys):
    assert main(["cases", "list"]) == 0
    out = capsys.readouterr().out
    assert "milk-wave-slow-motion" in out
    assert main(["cases", "list", "--genre", "product",
                 "--format", "json"]) == 0
    cases = json.loads(capsys.readouterr().out)
    assert [c["id"] for c in cases] == [
        "milk-wave-slow-motion", "product-reveal-beats",
        "exploded-view-teardown", "shared-element-match-morph"]
    assert main(["cases", "show", "milk-wave-slow-motion"]) == 0
    out = capsys.readouterr().out
    assert "typography safe-area" in out
    assert main(["cases", "show", "no-such-case"]) == 2


def test_cli_storyboard_reference_and_assets(tmp_path, capsys):
    registry = tmp_path / "registry.json"
    assert main(["assets", "register", "--registry", str(registry),
                 "--type", "product", "--label", "ivory milk wave hero",
                 "--reference-path", "refs/milk.png",
                 "--lock-text", "ivory milk wave"]) == 0
    entry = json.loads(capsys.readouterr().out)
    assert entry["id"] == "PRD01"

    assert main(["storyboard", MILK, "--format", "json",
                 "--reference", "milk-wave-slow-motion",
                 "--assets", str(registry)]) == 0
    board = json.loads(capsys.readouterr().out)
    assert board["reference_case"]["id"] == "milk-wave-slow-motion"
    assert "PRD01" in [a["id"] for a in board["assets"]]
    assert "typography safe-area" in json.dumps(board)
    assert board["_meta"]["stage"] == "storyboard"

    assert main(["storyboard", MILK, "--reference", "no-such-case"]) == 2


def test_cli_cinematic_and_shotcard_reference(capsys):
    assert main(["cinematic", MILK, "--genre", "product",
                 "--reference", "milk-wave-slow-motion"]) == 0
    assert "45-degree side light" in capsys.readouterr().out
    assert main(["shotcard", MILK, "--genre", "product",
                 "--reference", "参考牛奶浪", "--format", "json"]) == 0
    card = json.loads(capsys.readouterr().out)
    assert card["reference_case"]["id"] == "milk-wave-slow-motion"
    assert "45-degree side light" in card["lights"]["key"]


def test_cli_dry_run_board_only_advisory_and_strict(tmp_path, capsys):
    path, _board = _board_file(tmp_path)
    assert main(["dry-run", str(path)]) == 0
    out = capsys.readouterr().out
    assert "board-only dry run" in out
    assert "strict_lint=False" in out
    assert "dry run: PASS" in out
    # Strict lint over draft visual_prompts must block.
    assert main(["dry-run", str(path), "--strict"]) == 1
    assert "dry run: FAIL" in capsys.readouterr().out


def test_cli_dry_run_idea_and_prompts(tmp_path, capsys):
    assert main(["dry-run", "--idea", IDEA, "--seconds", "15",
                 "--shots", "3"]) == 0
    capsys.readouterr()
    pkg = tmp_path / "pkg"
    assert main(["auto", IDEA, "--out", str(pkg)]) == 0
    capsys.readouterr()
    assert main(["dry-run", str(pkg / "storyboard.json"),
                 "--prompts", str(pkg)]) == 0
    out = capsys.readouterr().out
    assert "dry run: PASS" in out
    assert "lint_min=18/18" in out


def test_cli_dry_run_broken_board_exits_1(tmp_path, capsys):
    path, board = _board_file(tmp_path)
    board["shots"][0]["camera"] = ""
    path.write_text(json.dumps(board), encoding="utf-8")
    assert main(["dry-run", str(path), "--no-strict"]) == 1
    assert "required.shot_field" in capsys.readouterr().out


def test_cli_auto_dry_run_gate_passes_and_reports(tmp_path, capsys):
    pkg = tmp_path / "pkg"
    assert main(["auto", MILK, "--out", str(pkg),
                 "--reference", "milk-wave-slow-motion",
                 "--dry-run-gate"]) == 0
    out = capsys.readouterr().out
    assert "Dry-run gate: PASS" in out
    assert (pkg / "shots" / "shot-01.txt").is_file()
    assert "dry run: PASS" in (pkg / "dry-run-report.txt").read_text(
        encoding="utf-8")
    manifest = json.loads((pkg / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["dry_run"]["ok"] is True
    assert manifest["reference_case"] == "milk-wave-slow-motion"


def test_auto_dry_run_gate_blocks_and_withholds_shots(monkeypatch):
    import promptforge.dryrun as dryrun_mod

    def blocked(board=None, prompts=None, target="none", **kw):
        return {"ok": False,
                "findings": [{"level": "error", "rule": "lint.score",
                              "shot": 1, "msg": "forced", "fix": "fix it"}],
                "scores": {"lint_min": 3, "narrative": 100},
                "summary": {"errors": 1, "warnings": 0, "target": target,
                            "strict_lint": True, "shots_checked": 3,
                            "prompts_checked": 3}}

    monkeypatch.setattr(dryrun_mod, "dry_run", blocked)
    result = build_auto_package(IDEA, seconds=20, write=False,
                                dry_run_gate=True)
    assert not any(rel.startswith("shots/") for rel in result["files"])
    assert "dry-run-report.txt" in result["files"]
    assert result["manifest"]["dry_run"]["ok"] is False
    assert "DRY-RUN GATE BLOCKED" in result["summary"]
    # Default (gate off) keeps the historical behaviour.
    monkeypatch.undo()
    plain = build_auto_package(IDEA, seconds=20, write=False)
    assert plain["manifest"]["dry_run"] is None
    assert any(rel.startswith("shots/") for rel in plain["files"])


def test_cli_preview_grid_with_review(tmp_path, capsys):
    path, _board = _board_file(tmp_path)
    review = tmp_path / "review.json"
    review.write_text(json.dumps(
        {"1": {"score": 18, "max": 18, "beat_role": "hook"}}),
        encoding="utf-8")
    out_html = tmp_path / "grid.html"
    assert main(["preview", "--from-json", str(path), "--grid", "9",
                 "--review", str(review), "-o", str(out_html)]) == 0
    page = out_html.read_text(encoding="utf-8")
    for section in ("Description", "Camera", "Lighting",
                    "Art direction", "Prompt", "Review"):
        assert section in page
    assert "badge" in page
    assert "lint 18/18" in page
    assert "未审核" in page  # shots 2-3 carry no review entry


def test_cli_assets_check_refs_exit_codes(tmp_path, capsys):
    path, board = _board_file(tmp_path)
    assert main(["assets", "check-refs", str(path)]) == 0
    assert "asset refs: OK" in capsys.readouterr().out

    board["shots"][0]["visual_prompt"] += " beside @PRD99"
    path.write_text(json.dumps(board), encoding="utf-8")
    assert main(["assets", "check-refs", str(path)]) == 1
    out = capsys.readouterr().out
    assert "BROKEN REFERENCES" in out
    assert "PRD99" in out

    assert main(["assets", "check-refs", str(path),
                 "--format", "json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is False
    assert report["errors"] >= 1


# --------------------------------------------------------------- dry run

def test_dryrun_static_ban_is_negation_aware():
    board = make_storyboard(IDEA, 15, 3)
    from promptforge.cinematic import build_cinematic_prompt
    good = build_cinematic_prompt(IDEA, genre="epic", duration=5)
    negated = good + " There is no still frame and no neutral pose."
    report = dry_run(board=board, prompts=[negated] * 3)
    assert not [f for f in report["findings"]
                if f["rule"] == "static.word"], report["findings"]
    # "no movement" is itself a static instruction and still flags.
    static = good + " The keeper shows no movement at all."
    report = dry_run(board=board, prompts=[static] * 3)
    assert [f for f in report["findings"] if f["rule"] == "static.word"]


# ------------------------------------------------------------------ MCP

def _call(name, args):
    from promptforge.mcp_server import handle
    resp = handle({"method": "tools/call", "id": 1,
                   "params": {"name": name, "arguments": args}})
    assert "result" in resp, resp
    return resp["result"]["content"][0]["text"]


def test_mcp_casebook_and_dry_run_tools():
    cases = json.loads(_call("list_cases", {}))["cases"]
    assert "milk-wave-slow-motion" in [c["id"] for c in cases]
    case = json.loads(_call("get_case", {"case_id": "参考牛奶浪"}))
    assert case["id"] == "milk-wave-slow-motion"
    assert "typography safe-area" in case["technique"]["composition"]

    board = make_storyboard(IDEA, 15, 3)
    report = json.loads(_call("dry_run_check", {"board": board}))
    assert report["ok"] is True
    assert report["summary"]["strict_lint"] is False  # board-only default
    strict = json.loads(_call("dry_run_check",
                              {"board": board, "strict": True}))
    assert strict["ok"] is False

    refs = json.loads(_call("check_assets", {"board": board}))
    assert refs["refs"]["ok"] is True
    assert refs["refs"]["referenced"] == ["C01", "S01", "P01"]


def test_mcp_reference_grid_and_schemas():
    from promptforge.mcp_server import TOOLS
    by_name = {t["name"]: t for t in TOOLS}
    for name in ("make_storyboard", "auto_package", "make_shot_card",
                 "preview_storyboard"):
        props = by_name[name]["inputSchema"]["properties"]
        assert "reference" in props, name
    preview_props = by_name["preview_storyboard"]["inputSchema"]["properties"]
    assert preview_props["grid"]["enum"] == [6, 9]
    assert "review_json" in preview_props
    assert "board_json" in by_name["check_assets"]["inputSchema"]["properties"]

    page = _call("preview_storyboard",
                 {"idea": MILK, "grid": 9,
                  "reference": "milk-wave-slow-motion",
                  "review_json": json.dumps({"1": {"score": 18, "max": 18}})})
    assert "3×3" in page and "Review" in page and "badge" in page

    text = _call("make_storyboard",
                 {"idea": MILK, "reference": "milk-wave-slow-motion"})
    assert "typography safe-area" in text


# ----------------------------------------------------------------- eval

def test_eval_new_kinds_run():
    from promptforge.evals import run_suite
    summary = run_suite([
        {"id": "t-dryrun-ok", "kind": "dryrun", "idea": IDEA,
         "seconds": 15, "shots": 3, "prompts_from": "cinematic",
         "expect": {"ok": True, "lint_min": 18}},
        {"id": "t-case-ref", "kind": "case_ref", "idea": MILK,
         "reference": "milk-wave-slow-motion", "via": "shotcard",
         "genre": "product",
         "expect": {"case_id": "milk-wave-slow-motion",
                    "contains": ["45-degree side light"]}},
    ])
    assert summary["failed"] == 0, summary["results"]
