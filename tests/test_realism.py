"""Realism layer tests (v2.4): process packs, score, repairs, Auto wiring."""
import json

from promptforge.realism import (PROCESS_PACKS, REALISM_THRESHOLD,
                                 detect_process, process_chain,
                                 realism_block, realism_repairs,
                                 realism_score)


def test_makeup_detected_en_and_zh():
    assert detect_process("a makeup transformation with a powder puff") == "makeup"
    assert detect_process("女生在梳妆台前打腮红") == "makeup"
    assert detect_process("stir-fry cooking in a home kitchen") == "cooking"
    assert detect_process("a quiet walk by the sea") is None


def test_makeup_pack_carries_real_mechanics():
    chain = process_chain("makeup blush with a powder puff")
    assert chain["pack"] == "makeup"
    joined = " ".join(chain.values())
    # The mechanics a makeup-literate viewer checks for.
    assert "mirror" in joined
    assert "knock off the excess" in joined
    assert "quick light pats" in joined
    assert "barely visible" in joined
    assert "both sides" in joined
    assert "under the skin" in joined
    assert "compression dimple" in joined
    # Pressed powder is matte: a puff press releases no dust cloud.
    assert "no powder cloud" in joined
    assert "wisp" not in joined


def test_powder_cloud_wording_penalised():
    text = ("She presses the puff to her cheek and a small cloud of "
            "powder rises from the contact point.")
    r = realism_score(text, "makeup")
    assert "powder cloud from a matte puff" in r["misses"]


def test_generic_fallback_chain():
    chain = process_chain("a robot opens a door")
    assert chain["pack"] == "generic"
    for part in ("prep", "load", "contact", "build", "check", "material"):
        assert chain[part]


def test_all_packs_complete():
    for key, pack in PROCESS_PACKS.items():
        for part in ("prep", "load", "contact", "build", "check", "material"):
            assert pack[part], (key, part)
        assert pack["cues"] and pack["label_en"] and pack["label_zh"]


def test_block_contains_anti_fake_clauses():
    block = realism_block("makeup transformation")
    assert "no split screen" in block
    assert "light list is exhaustive" in block
    assert "catalogue-perfect" in block
    compact = realism_block("makeup transformation", compact=True)
    assert len(compact) < len(block)
    assert "no split" in compact


def test_anime_block_keeps_process_logic_only():
    block = realism_block("makeup transformation", style="anime")
    assert "anime grammar" in block
    assert "no split screen" in block


FAKE_PROMPT = (
    "A beautiful woman sits at a perfectly arranged vanity display. "
    "She presses a powder puff to her cheek and instantly becomes "
    "fully made up, a saturated pink patch on each cheek. Split "
    "screen panels show her face from three angles.")

REAL_PROMPT = (
    "She tucks her hair behind her ear and holds a small round "
    "mirror up. The puff is tapped twice into the compact, excess "
    "knocked off on the edge. Quick light pats along the cheekbone: "
    "the first pass is barely visible, colour builds gradually and "
    "feathers out with no visible edge, sheen continues across the "
    "blush like blood colour under the skin. She checks the mirror, "
    "compares both sides and matches the other cheek. The vanity is "
    "slightly untidy, a scuffed compact case in frame. Light list "
    "is exhaustive: one soft key only. Contact briefly compresses "
    "the cheek; she settles with an exhale.")


def test_fake_prompt_scores_low_with_penalties():
    r = realism_score(FAKE_PROMPT, "makeup transformation")
    assert r["score"] < REALISM_THRESHOLD
    assert r["penalty"] > 0
    assert "split-screen wording" in r["misses"]
    assert "catalogue-perfect set" in r["misses"]
    assert "instant transformation" in r["misses"]


def test_real_prompt_scores_high():
    r = realism_score(REAL_PROMPT, "makeup transformation")
    assert r["score"] >= REALISM_THRESHOLD
    assert r["pack"] == "makeup"


def test_negated_guardrails_not_penalised():
    text = ("One single continuous frame, no split screen, no "
            "panels. The puff taps the cheek, colour builds "
            "gradually, she checks the mirror.")
    r = realism_score(text, "makeup")
    assert "split-screen wording" not in r["misses"]


def test_inapplicable_signals_excluded():
    r = realism_score("A lighthouse beam sweeps the harbour at dusk.",
                      "a lighthouse at dusk")
    assert "prop contact stated" in r["inapplicable"]


def test_repairs_cover_misses():
    r = realism_score("She holds a brush near her face.", "makeup")
    repairs = realism_repairs(r["misses"])
    assert repairs
    assert all(isinstance(s, str) and s for s in repairs)


def test_auto_package_carries_realism():
    from promptforge.auto import build_auto_package
    pkg = build_auto_package("a makeup transformation at a vanity, "
                             "powder puff and blush", model="generic",
                             seconds=10, write=False)
    manifest = pkg["manifest"]
    for report in manifest["shot_reports"]:
        assert report["realism_score"] >= REALISM_THRESHOLD
        assert report["realism_pack"] == "makeup"
    shot_text = pkg["files"]["shots/shot-01.txt"]
    assert "Real process staging" in shot_text
    assert "mirror" in shot_text
    assert "Gate R" in pkg["files"]["qc-checklist.md"]
    json.dumps(manifest)  # manifest stays serialisable


def test_auto_package_kling_compact_realism_fits():
    from promptforge.auto import build_auto_package
    pkg = build_auto_package("a makeup transformation at a vanity",
                             model="kling", seconds=10, write=False)
    shot_text = pkg["files"]["shots/shot-01.txt"]
    assert len(shot_text) <= 2500
    report = pkg["manifest"]["shot_reports"][0]
    assert report["realism_score"] >= REALISM_THRESHOLD
    assert "Check:" in shot_text or "Realism:" in shot_text


def test_qc_checklist_has_realism_checks():
    from promptforge.core import make_storyboard
    from promptforge.qc import (CHECK_KINDS, REGENERATE_CHECKS,
                                build_qc_checklist, evaluate_qc)
    assert "process_contact" in CHECK_KINDS
    assert "fake_tells" in REGENERATE_CHECKS
    board = make_storyboard("a makeup transformation", total_seconds=10,
                            shots=1, genre="beauty")
    checklist = build_qc_checklist(board)
    kinds = {c["check"] for c in checklist["checks"]}
    assert {"process_contact", "fake_tells"} <= kinds
    obs = [{"shot": 1, "checks": {"process_contact": "fail"}}]
    report = evaluate_qc(board, obs)
    assert 1 in report["summary"]["regenerate_shots"]


def test_cli_realism(tmp_path, capsys):
    from promptforge.cli import main
    assert main(["realism", "makeup blush powder puff"]) == 0
    out = capsys.readouterr().out
    assert "process pack: makeup" in out
    prompt_file = tmp_path / "p.txt"
    prompt_file.write_text(FAKE_PROMPT, encoding="utf-8")
    assert main(["realism", "makeup", "--prompt", str(prompt_file)]) == 1


def test_mcp_realism_tool():
    from promptforge.mcp_server import handle
    resp = handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                   "params": {"name": "realism_check",
                              "arguments": {"idea": "makeup blush",
                                            "prompt": FAKE_PROMPT}}})
    text = resp["result"]["content"][0]["text"]
    data = json.loads(text)
    assert data["pack"] == "makeup"
    assert data["score"]["score"] < REALISM_THRESHOLD
    assert data["score"]["repairs"]
