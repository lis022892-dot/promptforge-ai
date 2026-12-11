"""v1.4 auto package: one line in, a complete production package out."""
import json

import pytest

from promptforge.auto import (EXPRESSION_LINE, aesthetic_score,
                              build_auto_package, generation_seconds,
                              grade_plan, resolve_genre, temporalize,
                              vividness_score)
from promptforge.cinematic import lint_prompt

SEASIDE = "a boy rides a bicycle carrying a girl along the sea in Japan"

EXPECTED_FILES = {
    "storyboard.json", "storyboard.md", "shotcards.md",
    "edit-decisions.json", "audio-plan.md", "qc-checklist.md",
    "preview.html", "share-card.html", "MANIFEST.md",
    "shots/shot-01.txt", "shots/shot-02.txt", "shots/shot-03.txt",
}


def test_package_files_complete():
    result = build_auto_package(SEASIDE, write=False)
    assert EXPECTED_FILES <= set(result["files"])
    manifest = result["manifest"]
    assert manifest["genre"] == "travel"
    assert manifest["shots"] == 3
    assert set(manifest["files"]) == set(result["files"])


def test_every_shot_lints_18_of_18():
    result = build_auto_package(SEASIDE, write=False)
    for rel, content in result["files"].items():
        if rel.startswith("shots/") and rel.endswith(".txt"):
            report = lint_prompt(content)
            assert report["score"] == report["max"] == 18, (rel, report["missing"])


def test_manifest_scores_match_reality():
    result = build_auto_package(SEASIDE, write=False)
    for entry in result["manifest"]["shot_reports"]:
        text = result["files"][f"shots/shot-{entry['shot']:02d}.txt"]
        assert lint_prompt(text)["score"] == entry["lint_score"]
        assert aesthetic_score(text)["score"] == entry["aesthetic_score"]
        assert f"| {entry['shot']}" in result["files"]["MANIFEST.md"]


def test_expression_and_skin_discipline_present():
    result = build_auto_package(SEASIDE, write=False)
    for rel, content in result["files"].items():
        if rel.startswith("shots/") and rel.endswith(".txt"):
            assert "no laughing, no grinning, no looking at camera" in content
            assert "no acne" in content  # beauty-genre skin guardrails
    assert EXPRESSION_LINE.split(";")[0] in result["files"]["shots/shot-01.txt"]


def test_no_filler_words_anywhere():
    result = build_auto_package("an epic cinematic masterpiece of a duel",
                                write=False)
    for rel, content in result["files"].items():
        if rel.startswith("shots/"):
            assert "no empty aesthetic filler words" in lint_prompt(content)["passed"]


def test_fresh_genre_grade_is_neutral_6500k():
    assert grade_plan("travel")["white_balance_kelvin"] == 6500
    assert grade_plan("healing")["mood"] == "fresh"
    assert grade_plan("documentary")["mood"] == "nostalgic"
    assert grade_plan("noir")["mood"] == "gritty"
    result = build_auto_package(SEASIDE, write=False)
    decisions = json.loads(result["files"]["edit-decisions.json"])
    assert decisions["grade"]["white_balance_kelvin"] == 6500
    assert "no warm yellow cast" in decisions["grade"]["instruction"]


def test_edit_decisions_fields_complete():
    result = build_auto_package(SEASIDE, write=False)
    d = json.loads(result["files"]["edit-decisions.json"])
    assert d["loudness"]["target_lufs"] == -14
    assert d["loudness"]["true_peak_dbtp"] == -1.5
    assert "two-pass" in d["loudness"]["method"]
    assert len(d["seams"]) == 2
    seam = d["seams"][0]
    assert "0.3-0.5s after the action climax" in seam["cut_rule"]
    # grammar v2: the seam carries the board's typed transition plan
    assert seam["seam"]["planned"]["type"] in ("j_cut", "l_cut", "match_cut", "dissolve", "hard_cut")
    assert seam["seam"]["cut_reason"]
    assert "j_cut_seconds" in seam["sound_bridge"]
    assert 33 <= seam["action_cut_point"]["progress_pct"] <= 50
    assert d["retakes"]["max_retries_per_segment"] == 3
    assert len(d["verification"]) >= 5


def test_storyboard_contracts_hold():
    result = build_auto_package(SEASIDE, write=False)
    board = json.loads(result["files"]["storyboard.json"])
    assert board["shots"][0]["start_snapshot_id"] == "SNAP-00"
    for prev, nxt in zip(board["shots"], board["shots"][1:]):
        assert prev["end_snapshot_id"] == nxt["start_snapshot_id"]
        assert prev["end_state"] == nxt["start_state"]
        assert 33 <= prev["cut_point"]["progress_pct"] <= 50
    assert "@C01" in result["files"]["shots/shot-01.txt"]


def test_genre_resolution():
    assert resolve_genre(SEASIDE) == "travel"
    assert resolve_genre("a swordsman duels in the rain") == "wuxia"  # v1.8: swordsman duel is wuxia, more specific than epic
    assert resolve_genre("anything", "noir") == "noir"
    assert resolve_genre("a quiet morning") == "healing"
    with pytest.raises(ValueError):
        resolve_genre("x", "not-a-genre")


def test_generation_seconds_snapping():
    assert generation_seconds(10, "generic") == 10
    assert generation_seconds(10, "veo") == 8       # 8s cap
    assert generation_seconds(10, "sora") == 8      # nearest allowed (4/8/12...)
    assert generation_seconds(11, "sora") == 12
    assert generation_seconds(10, "seedance") == 10


def test_seedance_reference_roles_and_no_warnings():
    result = build_auto_package(SEASIDE, model="seedance", write=False)
    assert "@Image 1 = subject identity" in result["files"]["shots/shot-01.txt"]
    assert result["manifest"]["dialect_warnings"] == []
    assert result["manifest"]["capability_card"]["target"] == "seedance"


def test_kling_compact_and_negative_files():
    result = build_auto_package(SEASIDE, model="kling", write=False)
    for rel, content in result["files"].items():
        if rel.startswith("shots/") and rel.endswith(".txt") \
                and not rel.endswith(".negative.txt"):
            assert len(content) <= 2500, rel
            assert lint_prompt(content)["score"] == 18
    assert "shots/shot-01.negative.txt" in result["files"]
    assert "no acne" in result["files"]["shots/shot-01.negative.txt"]


def test_dialogue_route_native_speech():
    result = build_auto_package(
        "two students greet each other on a campus path and talk",
        seconds=30, write=False)
    assert result["manifest"]["dialogue_shots"]
    assert "native synced speech" in result["files"]["audio-plan.md"]
    shot = result["manifest"]["dialogue_shots"][0]
    text = result["files"][f"shots/shot-{shot:02d}.txt"]
    assert "young voice, early twenties" in text
    assert "stress on" in text
    assert "mouth stays closed" in text


def test_determinism_byte_identical():
    a = build_auto_package(SEASIDE, model="veo", write=False)["files"]
    b = build_auto_package(SEASIDE, model="veo", write=False)["files"]
    # v1.9: _meta.created_at is a wall-clock traceability stamp and
    # legitimately differs between runs; everything else — including
    # the rest of _meta — must stay byte-identical.
    def _normalize(files):
        out = {}
        for rel, content in files.items():
            if rel in ("storyboard.json", "manifest.json"):
                obj = json.loads(content)
                assert obj["_meta"]["stage"] in ("storyboard", "manifest")
                obj["_meta"]["created_at"] = "<stamp>"
                content = json.dumps(obj, ensure_ascii=False, indent=2,
                                     sort_keys=True) + "\n"
            out[rel] = content
        return out
    assert _normalize(a) == _normalize(b)


def test_write_to_disk(tmp_path):
    result = build_auto_package(SEASIDE, out_dir=tmp_path / "pkg")
    assert (tmp_path / "pkg" / "MANIFEST.md").is_file()
    assert (tmp_path / "pkg" / "shots" / "shot-01.txt").is_file()
    assert result["manifest"]["out_dir"] == str(tmp_path / "pkg")


def test_invalid_inputs():
    with pytest.raises(ValueError):
        build_auto_package("", write=False)
    with pytest.raises(ValueError):
        build_auto_package("x", model="runway", write=False)
    with pytest.raises(ValueError):
        build_auto_package("x", seconds=3, write=False)
    with pytest.raises(ValueError):
        build_auto_package("x", aspect="4:3", write=False)


def test_vividness_layer_injected_and_scored():
    result = build_auto_package(SEASIDE, write=False)
    for entry in result["manifest"]["shot_reports"]:
        assert entry["vividness_score"] >= 80
        text = result["files"][f"shots/shot-{entry['shot']:02d}.txt"]
        assert "catchlight" in text
        assert "Action signature" in text
        assert "secondary motion" in text
        assert vividness_score(text)["score"] == entry["vividness_score"]


def test_static_wording_temporalized():
    assert "standing still" not in temporalize("a man standing still")
    result = build_auto_package("a statue-like man standing still by the sea",
                                write=False)
    joined = "\n".join(result["files"].values())
    assert "standing still" not in result["files"]["shots/shot-01.txt"]


def test_beauty_closeup_on_middle_shot():
    result = build_auto_package(SEASIDE, write=False)
    assert result["manifest"]["closeup_shot"] == 2
    assert "Beauty close-up" in result["files"]["shots/shot-02.txt"]
    assert "85mm at f/1.4" in result["files"]["shots/shot-02.txt"]
    assert "Beauty close-up" not in result["files"]["shots/shot-01.txt"]
    decisions = json.loads(result["files"]["edit-decisions.json"])
    assert decisions["closeup_shot"] == 2
    assert decisions["smoothness"]["motion_angle_max_degrees"] == 30
    assert decisions["smoothness"]["speed_change_cap_pct"] == 10
    assert "## Smoothness contract" in result["files"]["MANIFEST.md"]


def test_anime_style_switches_everything():
    result = build_auto_package(SEASIDE, style="anime", write=False)
    text = result["files"]["shots/shot-01.txt"]
    assert "cel shading" in text
    assert "anime eye highlights" in text
    assert "no photorealistic skin" in text
    assert "not anime," not in text
    assert "clean smooth clear skin" not in text
    assert lint_prompt(text)["score"] == 18
    assert result["manifest"]["style"] == "anime"
    closeup = result["files"]["shots/shot-02.txt"]
    assert "large bright anime eye highlights" in closeup


def test_learn_files_and_command(tmp_path):
    from promptforge.learn import format_learn, learn_report

    build_auto_package(SEASIDE, out_dir=tmp_path / "live")
    build_auto_package(SEASIDE, style="anime", model="veo",
                       out_dir=tmp_path / "anime")
    assert (tmp_path / "live" / "LEARN.md").is_file()
    assert (tmp_path / "live" / "manifest.json").is_file()
    report = learn_report([tmp_path])
    assert report["packages"] == 2
    assert report["shots"] == 6
    assert report["dialect_warnings_by_model"].get("veo", 0) > 0
    text = format_learn(report)
    assert "learn: 2 package(s)" in text
    assert "Suggestions:" in text


def test_learn_empty_is_honest(tmp_path):
    from promptforge.learn import learn_report

    report = learn_report([tmp_path])
    assert report["packages"] == 0
    assert report["suggestions"]


def test_mcp_auto_package_tool():
    from promptforge.mcp_server import handle

    listed = handle({"method": "tools/list", "id": 1})
    names = [t["name"] for t in listed["result"]["tools"]]
    assert "auto_package" in names
    assert "narrative_check" in names
    assert len(names) == 32  # + v2.5 camera_spec, lottie_export
    assert {"list_cases", "get_case", "dry_run_check"} <= set(names)
    assert "direct_voice" in names
    assert "continue_storyboard" in names
    resp = handle({"method": "tools/call", "id": 2, "params": {
        "name": "auto_package",
        "arguments": {"idea": SEASIDE, "seconds": 20}}})
    text = resp["result"]["content"][0]["text"]
    assert "Production package manifest" in text
    assert "shots/shot-01.txt" in text
    assert "18/18" in text
