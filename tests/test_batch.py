"""Batch / project-file mode (v0.9): JSON + Markdown manifests, per-item
outputs, index page/summary, bad-file handling, per-item failure policy,
provider and model-target passthrough."""
import json

import pytest

from promptforge.batch import BatchError, load_project, run_batch
from promptforge.cli import main as cli_main

ITEMS = [
    {"idea": "a detective waits under a streetlamp", "genre": "noir"},
    {"idea": "a street food stall at night", "platform": "douyin",
     "seconds": 20, "shots": 4},
]


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_load_json_object_and_bare_list(tmp_path):
    p = _write(tmp_path, "p.json", json.dumps({"title": "T", "items": ITEMS}))
    proj = load_project(p)
    assert proj["title"] == "T" and len(proj["items"]) == 2
    p2 = _write(tmp_path, "p2.json", json.dumps(ITEMS))
    assert len(load_project(p2)["items"]) == 2


def test_load_markdown_list_with_overrides(tmp_path):
    md = ("# Rainy city series\n\n"
          "- a detective waits under a streetlamp | genre=noir\n"
          "1. a street food stall at night | platform=douyin, seconds=20, shots=4\n")
    proj = load_project(_write(tmp_path, "p.md", md))
    assert proj["title"] == "Rainy city series"
    assert proj["items"][0]["genre"] == "noir"
    assert proj["items"][1]["seconds"] == 20 and proj["items"][1]["shots"] == 4


@pytest.mark.parametrize("text", [
    '{"items": [{"idea": }]}',                 # broken JSON
    '{"items": []}',                            # no items
    '{"items": [{"seconds": 20}]}',             # missing idea
    '{"items": [{"idea": "x", "bogus": 1}]}',   # unknown key
    '{"items": [{"idea": "x", "seconds": "abc"}]}',  # bad int
    '{"nope": true}',                           # no items key
])
def test_load_rejects_bad_project_files(tmp_path, text):
    with pytest.raises(BatchError):
        load_project(_write(tmp_path, "bad.json", text))


def test_load_missing_file_is_batch_error(tmp_path):
    with pytest.raises(BatchError):
        load_project(tmp_path / "does-not-exist.json")


def test_run_batch_writes_per_item_files_and_index(tmp_path):
    out = tmp_path / "out"
    summary = run_batch({"title": "T", "items": ITEMS}, out, cinematic=True)
    assert summary["ok"] == 2 and summary["failed"] == 0
    for entry in summary["items"]:
        slug = entry["slug"]
        assert (out / f"{slug}.md").is_file()
        board = json.loads((out / f"{slug}.json").read_text(encoding="utf-8"))
        assert board["title"] and len(board["shots"]) == entry["shots"]
        assert (out / entry["cinematic_file"]).is_file()
        assert entry["cinematic_lint"] == 10
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert index["ok"] == 2
    page = (out / "index.html").read_text(encoding="utf-8")
    assert "a detective waits under a streetlamp" in page and ".cinematic.txt" in page


def test_run_batch_records_bad_item_and_continues(tmp_path):
    items = [{"idea": "a calm tea house morning"},
             {"idea": "an impossible marathon", "seconds": 9999}]
    summary = run_batch({"title": "T", "items": items}, tmp_path / "out")
    assert summary["ok"] == 1 and summary["failed"] == 1
    assert "ValueError" in summary["items"][1]["error"]


def test_run_batch_model_target_warnings_recorded(tmp_path):
    summary = run_batch({"title": "T", "items": [{"idea": "a long journey", "seconds": 60}]},
                        tmp_path / "out", model_target="veo")
    warnings = summary["items"][0]["model_target_warnings"]
    assert warnings and "one generation covers at most 8s" in warnings[0]


def test_run_batch_provider_passthrough_falls_back_without_key(tmp_path):
    summary = run_batch({"title": "T", "items": [{"idea": "a funny cat chef"}]},
                        tmp_path / "out", provider="auto")
    assert summary["ok"] == 1  # no keys anywhere in the test env -> local board


def test_cli_batch_end_to_end(tmp_path, capsys):
    proj = _write(tmp_path, "p.json", json.dumps({"items": ITEMS}))
    out = tmp_path / "out"
    rc = cli_main(["batch", str(proj), "-o", str(out), "--cinematic"])
    assert rc == 0
    printed = capsys.readouterr().out
    assert "2/2 item(s) ok" in printed and "index.html" in printed
    assert (out / "index.json").is_file()


def test_cli_batch_bad_file_exit_2(tmp_path, capsys):
    bad = _write(tmp_path, "bad.json", '{"items": []}')
    rc = cli_main(["batch", str(bad), "-o", str(tmp_path / "out")])
    assert rc == 2
    assert "no items" in capsys.readouterr().err
