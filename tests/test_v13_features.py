"""v1.3.0: snapshot chain, frame QC, WhisperX subtitle contract."""
import json

import pytest

from promptforge.cinematic import build_cinematic_json, build_cinematic_prompt, lint_prompt
from promptforge.core import make_storyboard, to_markdown, validate_snapshot_chain
from promptforge.qc import build_qc_checklist, evaluate_qc, format_qc
from promptforge.transcript import (
    cues_to_dict, cues_to_srt, parse_transcript_json, regroup_cues,
    speaker_change_points,
)

WHISPERX = json.dumps({
    "language": "en",
    "segments": [
        {"text": "Hello world, this is a test.", "start": 0.0, "end": 2.4,
         "speaker": "SPEAKER_00", "avg_logprob": -0.21,
         "words": [
             {"word": "Hello", "start": 0.0, "end": 0.4, "score": 0.95, "speaker": "SPEAKER_00"},
             {"word": "world,", "start": 0.5, "end": 0.9, "score": 0.9, "speaker": "SPEAKER_00"},
             {"word": "this", "start": 1.2, "end": 1.4, "score": 0.88, "speaker": "SPEAKER_00"},
             {"word": "is", "start": 1.5, "end": 1.6, "score": 0.99, "speaker": "SPEAKER_00"},
             {"word": "a", "start": 1.7, "end": 1.8, "score": 0.99, "speaker": "SPEAKER_00"},
             {"word": "test.", "start": 1.9, "end": 2.4, "score": 0.92, "speaker": "SPEAKER_00"},
         ]},
        {"text": "2014. was the year.", "start": 3.5, "end": 5.0,
         "speaker": "SPEAKER_01",
         "words": [
             {"word": "2014.", "speaker": "SPEAKER_01"},
             {"word": "was", "start": 4.1, "end": 4.3, "score": 0.3, "speaker": "SPEAKER_01"},
             {"word": "the", "start": 4.4, "end": 4.5, "score": 0.95, "speaker": "SPEAKER_01"},
             {"word": "year.", "start": 4.6, "end": 5.0, "score": 0.9, "speaker": "SPEAKER_01"},
         ]},
    ],
    "word_segments": [],
})


# ------------------------------------------------------------- snapshots

def test_snapshot_chain_holds_by_construction():
    board = make_storyboard("a swordsman in the rain", 25, 5, "short")
    assert validate_snapshot_chain(board) == []
    ids = [(s["start_snapshot_id"], s["end_snapshot_id"]) for s in board["shots"]]
    assert ids[0] == ("SNAP-00", "SNAP-01")
    assert ids[-1] == ("SNAP-04", "SNAP-05")
    for (_, prev_end), (start, _) in zip(ids, ids[1:]):
        assert start == prev_end
    assert board["tail_frame"]["snapshot_id"] == "SNAP-05"


def test_snapshot_chain_detects_breaks():
    board = make_storyboard("a cat chef", 20, 4, "short")
    board["shots"][2]["start_snapshot_id"] = "SNAP-99"
    problems = validate_snapshot_chain(board)
    assert any("snapshot chain is broken" in p for p in problems)

    board = make_storyboard("a cat chef", 20, 4, "short")
    board["tail_frame"]["snapshot_id"] = "SNAP-00"
    assert any("tail frame" in p for p in validate_snapshot_chain(board))

    board = make_storyboard("a cat chef", 20, 4, "short")
    board["shots"][0]["asset_refs"] = ["C99"]
    assert any("C99" in p for p in validate_snapshot_chain(board))


def test_snapshot_ids_render_in_markdown():
    md = to_markdown(make_storyboard("a lighthouse at dusk", 15, 3, "youtube"))
    assert "Snapshots: SNAP-00 -> SNAP-01" in md
    assert "- Snapshot: SNAP-03" in md


def test_cinematic_beats_carry_snapshots_and_still_lint_full():
    prompt = build_cinematic_prompt("a swordsman in the rain")
    for snap in ("SNAP-00", "SNAP-01", "SNAP-02", "SNAP-03"):
        assert snap in prompt
    r = lint_prompt(prompt)
    assert r["score"] == r["max"] == 18


def test_cinematic_json_timeline_has_snapshot_ids():
    obj = build_cinematic_json("a swordsman in the rain")
    timeline = obj["timeline"]
    assert [t["start_snapshot_id"] for t in timeline] == ["SNAP-00", "SNAP-01", "SNAP-02"]
    assert [t["end_snapshot_id"] for t in timeline] == ["SNAP-01", "SNAP-02", "SNAP-03"]
    single = build_cinematic_json("a swordsman in the rain", shot=2)
    assert single["timeline"][0]["start_snapshot_id"] == "SNAP-01"


def test_batch_chains_snapshots_across_segments(tmp_path):
    from promptforge.batch import run_batch

    summary = run_batch({"title": "t", "items": [
        {"idea": "a detective in the rain", "shots": 3},
        {"idea": "the detective opens the door", "shots": 2},
    ]}, tmp_path)
    assert summary["failed"] == 0
    second = summary["items"][1]
    assert second["continued_from_snapshot"].endswith("/SNAP-03")
    board2 = json.loads((tmp_path / second["files"]["storyboard_json"]).read_text())
    assert board2["shots"][0]["start_snapshot_id"] == second["continued_from_snapshot"]
    assert validate_snapshot_chain(board2) == []


# ------------------------------------------------------------------- QC

def test_qc_checklist_covers_every_contract_clause():
    board = make_storyboard("a swordsman in the rain", 25, 5, "short")
    report = build_qc_checklist(board)
    assert report["structural_problems"] == []
    kinds = {(c["shot"], c["check"]) for c in report["checks"]}
    for n in range(1, 6):
        for kind in ("first_frame", "last_frame", "identity", "guardrails", "voiceover"):
            assert (n, kind) in kinds
    assert (1, "continuity") not in kinds  # first shot has no predecessor
    assert (2, "continuity") in kinds
    first = next(c for c in report["checks"] if c["shot"] == 1 and c["check"] == "first_frame")
    assert first["snapshot_id"] == "SNAP-00"
    assert "mid-action" in first["instruction"]


def test_qc_evaluate_scores_and_lists_reshoots():
    board = make_storyboard("a cat chef", 20, 2, "short")
    all_pass = {"shots": {str(n): {"first_frame": "pass", "last_frame": "pass",
                                   "identity": "pass", "guardrails": "pass",
                                   "voiceover": "pass", "continuity": "pass",
                                   "process_contact": "pass", "fake_tells": "pass"}
                          for n in (1, 2)}}
    report = evaluate_qc(board, all_pass)
    assert report["summary"]["verdict"] == "ready"
    assert report["summary"]["pass_rate"] == 1.0

    one_fail = {"shots": {"2": {"last_frame": "fail"}}}
    report = evaluate_qc(board, one_fail)
    assert report["summary"]["verdict"] == "regenerate_segment"
    assert report["summary"]["reshoot_shots"] == [2]
    assert report["summary"]["unchecked"] > 0  # unfilled never silently passes


def test_qc_four_level_verdicts_and_notes():
    board = make_storyboard("a cat chef", 20, 2, "short")
    full = {"shots": {str(n): {"first_frame": "pass", "last_frame": "pass",
                               "identity": "pass", "guardrails": "pass",
                               "voiceover": "pass", "continuity": "pass",
                                   "process_contact": "pass", "fake_tells": "pass"}
                      for n in (1, 2)}}
    # A guardrails-only failure is fixable in post, not a reshoot.
    full["shots"]["1"]["guardrails"] = {"verdict": "fail",
                                        "note": "readable shop sign behind the counter"}
    report = evaluate_qc(board, full)
    assert report["summary"]["verdict"] == "post_fix"
    assert report["summary"]["post_fix_shots"] == [1]
    assert report["summary"]["regenerate_shots"] == []
    guard = next(c for c in report["checks"] if c["shot"] == 1 and c["check"] == "guardrails")
    assert guard["note"] == "readable shop sign behind the counter"
    text = format_qc(report)
    assert "observed: readable shop sign" in text
    assert "Not verified by frame QC" in text  # unverifiable items always listed

    # A structurally broken plan is rejected before frame judging.
    broken = make_storyboard("a cat chef", 20, 2, "short")
    broken["shots"][1]["start_snapshot_id"] = "SNAP-42"
    assert evaluate_qc(broken, full)["summary"]["verdict"] == "reject"


def test_qc_case_card_records_deviations_and_lessons_slot():
    from promptforge.qc import case_card

    board = make_storyboard("a cat chef", 20, 2, "short")
    report = evaluate_qc(board, {"shots": {"2": {"identity": {
        "verdict": "fail", "note": "apron changed colour at the seam"}}}})
    card = case_card(board, report, "2026-12-06")
    assert "2026-12-06" in card
    assert "apron changed colour at the seam" in card
    assert "## Lessons" in card
    assert "Not verified" in card


def test_shot_restrictions_are_structured_and_feed_qc():
    board = make_storyboard("a cat chef", 20, 3, "short")
    for shot in board["shots"]:
        assert shot["restrictions"]
        assert any("interpenetration" in r for r in shot["restrictions"])
    report = build_qc_checklist(board)
    guard = next(c for c in report["checks"] if c["check"] == "guardrails")
    assert "interpenetration" in guard["expect"]
    extraction = report["frame_extraction"][0]
    assert "mid_frames" in extraction and "fps=" in extraction["mid_frames"]


def test_character_ref_scope_and_capability_cards():
    from promptforge.character import make_character_sheet
    from promptforge.dialects import capability_card, validate_prompt_text

    sheet = make_character_sheet("Momo", "cream fur", "mint pyjamas")
    scope = sheet["identity_lock"]["ref_scope"]
    assert "identity and face" in scope["inherit_from_reference"]
    assert "background and location" in scope["exclude_from_reference"]
    assert "ASCII" in scope["filename_rule"]

    card = capability_card("veo")
    assert card["measured"]
    assert card["hard_limits"]["allowed_durations"] == [4, 6, 8]
    assert card["failure_modes"] and card["upgrade_to"]
    warnings = validate_prompt_text("the same face in every shot, never redesign the face", "veo")
    assert any("face-lock" in w and "Seedance" in w for w in warnings)


def test_qc_rejects_unknown_shots_checks_and_verdicts():
    board = make_storyboard("a cat chef", 20, 2, "short")
    with pytest.raises(ValueError, match="unknown shot"):
        evaluate_qc(board, {"shots": {"9": {"first_frame": "pass"}}})
    with pytest.raises(ValueError, match="unknown check"):
        evaluate_qc(board, {"shots": {"1": {"vibes": "pass"}}})
    with pytest.raises(ValueError, match="pass/fail/na"):
        evaluate_qc(board, {"shots": {"1": {"first_frame": "maybe"}}})


def test_qc_reports_structural_problems_first():
    board = make_storyboard("a cat chef", 20, 3, "short")
    board["shots"][1]["start_snapshot_id"] = "SNAP-42"
    report = build_qc_checklist(board)
    assert report["structural_problems"]
    assert "Structural problems" in format_qc(report)


# -------------------------------------------------------------- subtitles

def test_whisperx_parse_sniffs_source_and_interpolates():
    t = parse_transcript_json(WHISPERX)
    assert t.source == "whisperx" and t.language == "en"
    assert len(t.words) == 10
    year = next(w for w in t.words if w.text == "2014.")
    assert year.timing_source == "interpolated"
    assert 3.5 <= year.start < year.end <= 4.1
    assert not year.reliable
    low = next(w for w in t.words if w.text == "was")
    assert low.score == 0.3 and not low.reliable  # below 0.4: text-only
    assert t.words[0].reliable


def test_whisperx_regroup_breaks_on_speaker_and_sentence():
    t = parse_transcript_json(WHISPERX)
    cues = regroup_cues(t.words)
    assert [c.text for c in cues] == ["Hello world, this is a test.",
                                      "2014. was the year."]
    assert cues[0].speaker == "SPEAKER_00" and cues[1].speaker == "SPEAKER_01"
    assert cues[1].low_confidence  # interpolated + low-score words inside
    srt = cues_to_srt(cues, speaker_labels=True)
    assert "[SPEAKER_01] 2014. was the year." in srt
    assert "00:00:00,000 --> 00:00:02,400" in srt


def test_regroup_soft_limits_and_cjk_joining():
    t = parse_transcript_json(json.dumps({"language": "zh", "segments": [
        {"text": "你好世界这是一个测试", "start": 0.0, "end": 3.0, "words": [
            {"word": w, "start": i * 0.3, "end": i * 0.3 + 0.3, "score": 0.9}
            for i, w in enumerate("你好世界这是一个测试")]}]}))
    cues = regroup_cues(t.words, max_chars=6, max_cps=100)
    assert all(len(c.text) <= 6 for c in cues)
    assert cues[0].text == "你好世界这是"  # 6 chars, joined without spaces


def test_segment_only_json_still_works():
    t = parse_transcript_json(json.dumps({"segments": [
        {"start": 0.0, "end": 2.0, "text": "just a segment"},
        {"start": 2.5, "end": 4.0, "text": "another one"}]}))
    assert t.source == "segment"
    cues = regroup_cues(t.words)
    assert [c.text for c in cues] == ["just a segment", "another one"]


def test_speaker_change_points_snap_to_word_starts():
    t = parse_transcript_json(WHISPERX)
    points = speaker_change_points(t.words)
    assert len(points) == 1
    assert points[0]["from_speaker"] == "SPEAKER_00"
    assert points[0]["to_speaker"] == "SPEAKER_01"
    assert points[0]["gap"] == pytest.approx(1.1)
    assert points[0]["reliable"] is False  # incoming word was interpolated


def test_subtitle_dict_keeps_word_contract():
    t = parse_transcript_json(WHISPERX)
    obj = cues_to_dict(regroup_cues(t.words), t)
    assert obj["format"] == "promptforge.subtitles/1"
    word = obj["cues"][1]["words"][0]
    assert word["timing_source"] == "interpolated" and word["score"] is None
    # Remotion Caption-shaped millisecond fields for code-video interop
    assert obj["cues"][0]["startMs"] == 0 and obj["cues"][0]["endMs"] == 2400
    assert 0.9 < obj["cues"][0]["confidence"] < 1.0


# -------------------------------------------------------------------- CLI

def test_cli_qc_and_subtitles(tmp_path, capsys):
    from promptforge.cli import main

    board_path = tmp_path / "board.json"
    board_path.write_text(json.dumps(make_storyboard("a cat chef", 20, 2, "short")))
    assert main(["qc", str(board_path)]) == 0
    assert "SNAP-00" in capsys.readouterr().out

    obs = tmp_path / "obs.json"
    obs.write_text(json.dumps({"shots": {"1": {"first_frame": "fail"}}}))
    assert main(["qc", str(board_path), "--observations", str(obs)]) == 1
    assert "regenerate_segment" in capsys.readouterr().out

    card = tmp_path / "case.md"
    assert main(["qc", str(board_path), "--observations", str(obs),
                 "--case-card", str(card)]) == 1
    assert "## Lessons" in card.read_text(encoding="utf-8")

    wx = tmp_path / "wx.json"
    wx.write_text(WHISPERX)
    assert main(["subtitles", str(wx), "--speaker-labels"]) == 0
    out = capsys.readouterr().out
    assert "[SPEAKER_00] Hello world, this is a test." in out

    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    assert main(["subtitles", str(bad)]) == 2


def test_mcp_has_qc_and_subtitle_tools():
    from promptforge.mcp_server import handle

    tools = handle({"method": "tools/list", "id": 1})["result"]["tools"]
    names = [t["name"] for t in tools]
    assert "qc_storyboard" in names and "make_subtitles" in names

    board = json.dumps(make_storyboard("a cat chef", 20, 2, "short"))
    resp = handle({"method": "tools/call", "id": 2, "params": {
        "name": "qc_storyboard", "arguments": {"board_json": board}}})
    assert "Frame QC" in resp["result"]["content"][0]["text"]

    resp = handle({"method": "tools/call", "id": 3, "params": {
        "name": "make_subtitles", "arguments": {"transcript_json": WHISPERX}}})
    assert "Hello world, this is a test." in resp["result"]["content"][0]["text"]


def test_cinematic_variants_and_dialogue():
    pov = build_cinematic_prompt("walking through a night market", variant="pov")
    assert "first-person POV" in pov and "never appear" in pov
    assert lint_prompt(pov)["score"] == 18

    th = build_cinematic_prompt("a creator explains a tool", variant="talking-head",
                                dialogue=["This tool changed my workflow."])
    assert "facing the camera" in th and "lip-sync" in th
    assert '"This tool changed my workflow."' in th
    assert lint_prompt(th)["score"] == 18

    obj = build_cinematic_json("a creator explains a tool", variant="talking-head",
                               dialogue=["Hello."])
    assert obj["variant"] == "talking-head"
    assert obj["dialogue"] == {"lines": ["Hello."], "subtitles": False, "lip_sync": True}

    with pytest.raises(ValueError, match="variant"):
        build_cinematic_prompt("x", variant="drone")


def test_reference_scope_declared_with_character():
    prompt = build_cinematic_prompt("a swordsman in the rain",
                                    character="tall swordsman, black coat")
    assert "Reference scope: identity, outfit and hairstyle only" in prompt
    assert "ASCII only" in prompt
    assert lint_prompt(prompt)["score"] == 18
    obj = build_cinematic_json("a swordsman in the rain",
                               character="tall swordsman, black coat")
    assert obj["reference_scope"].startswith("Reference scope:")
    assert build_cinematic_json("a swordsman in the rain")["reference_scope"] is None


def test_qc_includes_frame_extraction_commands():
    board = make_storyboard("a cat chef", 20, 2, "short")
    report = build_qc_checklist(board)
    ex = report["frame_extraction"]
    assert len(ex) == 2
    assert ex[0]["first_frame"].startswith("ffmpeg -y -i shot1.mp4")
    assert f"-ss {board['shots'][0]['seconds'] - 0.05:.2f}" in ex[0]["last_frame"]
    assert "Extract the frames first" in format_qc(report)


# ----------------------------------------------------------- skill packaging

def test_skill_links_resolve_and_versions_stay_in_lockstep():
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    skill_dir = root / "skills" / "promptforge"
    for md in [skill_dir / "SKILL.md", *sorted((skill_dir / "references").rglob("*.md"))]:
        for target in re.findall(r"\]\(([^)]+)\)", md.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "#")):
                continue
            assert (md.parent / target).exists(), f"{md.name}: broken link {target}"

    from promptforge import __version__

    surfaces = {
        "pyproject.toml": r'version = "([^"]+)"',
        "server.json": r'"version":\s*"([^"]+)"',
        ".claude-plugin/plugin.json": r'"version":\s*"([^"]+)"',
        ".claude-plugin/marketplace.json": r'"version":\s*"([^"]+)"',
        "skills/promptforge/SKILL.md": r"version: ([0-9.]+)",
    }
    for rel, pattern in surfaces.items():
        found = re.search(pattern, (root / rel).read_text(encoding="utf-8"))
        assert found and found.group(1) == __version__, f"{rel} version drifted"


def test_examples_index_points_at_real_files():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    index = json.loads((root / "examples" / "index.json").read_text(encoding="utf-8"))
    entries = index["examples"] if isinstance(index, dict) else index
    for entry in entries:
        name = entry["file"] if isinstance(entry, dict) else entry
        assert (root / "examples" / name).exists(), f"examples/index.json: missing {name}"
