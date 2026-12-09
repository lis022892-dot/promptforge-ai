"""Asset registry + reference chain (v1.9).

Pins the registry contracts: typed ids (C/S/P/PRD/KF/REF), register /
resolve / unregister with duplicate protection, the generic @ID
mention rule with the legacy C01/S01/P01 heuristics as fallback,
validate_refs' three problem classes (unregistered reference =
error, registered-but-unreferenced = warning, keyframe SNAP
mismatch = error), the ledger scaffold's registry back-links, and
make_storyboard's pre-registered ``assets`` parameter.
"""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.assets import (ASSET_TYPES, ID_PREFIX, make_asset_id,
                                register_asset, resolve_asset,
                                scaffold_from_board, unregister_asset,
                                validate_assets, validate_refs)
from promptforge.core import (make_continuation, make_storyboard,
                              named_asset_ids, validate_asset_refs)


def _board(**kw):
    return make_storyboard("a funny cat chef", 25, 5, "short", **kw)


# --- registry CRUD -----------------------------------------------------------

def test_make_asset_id_prefixes():
    assert ASSET_TYPES == ("character", "scene", "prop", "product",
                           "keyframe", "reference")
    assert make_asset_id("character", 1) == "C01"
    assert make_asset_id("scene", 2) == "S02"
    assert make_asset_id("prop", 3) == "P03"
    assert make_asset_id("product", 1) == "PRD01"
    assert make_asset_id("keyframe", 12) == "KF12"
    assert make_asset_id("reference", 1) == "REF01"
    assert ID_PREFIX["product"] == "PRD"
    with pytest.raises(ValueError):
        make_asset_id("audio", 1)
    with pytest.raises(ValueError):
        make_asset_id("prop", 0)
    with pytest.raises(ValueError):
        make_asset_id("prop", 100)


def test_register_resolve_unregister():
    registry = []
    c01 = register_asset(registry, "character", "the cat chef")
    assert c01["id"] == "C01"
    assert c01["reference"] == {"path": "", "scope": ""}
    assert c01["shots"] == [] and c01["first_shot"] is None
    assert c01["canonical"] is False
    prd1 = register_asset(registry, "product", "the watch",
                          lock_text="brushed steel watch")
    prd2 = register_asset(registry, "product", "the strap")
    assert (prd1["id"], prd2["id"]) == ("PRD01", "PRD02")
    ref = register_asset(registry, "reference", "user photo",
                         reference="photos/cat.jpg")
    assert ref["id"] == "REF01"
    assert ref["reference"] == {"path": "photos/cat.jpg", "scope": ""}
    # a user-supplied reference image is canonical by default
    assert ref["canonical"] is True
    assert resolve_asset(registry, "PRD02") is prd2
    assert resolve_asset(registry, "KF01") is None
    removed = unregister_asset(registry, "PRD01")
    assert removed is prd1
    assert resolve_asset(registry, "PRD01") is None
    assert unregister_asset(registry, "PRD01") is None
    # numbering continues past the gap instead of reusing an id
    assert register_asset(registry, "product", "the box")["id"] == "PRD03"


def test_register_rejects_duplicates_and_bad_types():
    registry = []
    register_asset(registry, "prop", "the mug", id="P01")
    with pytest.raises(ValueError):
        register_asset(registry, "prop", "the other mug", id="P01")
    with pytest.raises(ValueError):
        register_asset(registry, "audio", "the sting")
    with pytest.raises(ValueError):
        register_asset(registry, "prop", "the mug", bogus_field=1)


def test_register_keyframe_carries_snapshot():
    registry = []
    kf = register_asset(registry, "keyframe", "hook frame",
                        snapshot_id="SNAP-01", shots=[1], first_shot=1)
    assert kf["id"] == "KF01"
    assert kf["snapshot_id"] == "SNAP-01"
    assert kf["shots"] == [1] and kf["first_shot"] == 1


# --- mention parsing ---------------------------------------------------------

def _shot(prompt="", **kw):
    shot = {"visual_prompt": prompt, "start_state": {}, "end_state": {},
            "cut_point": {}, "verb_task": "",
            "start_prop_state": None, "end_prop_state": None}
    shot.update(kw)
    return shot


def test_named_asset_ids_generic_mentions():
    shot = _shot("@C01 holds @PRD01 beside @KF02 and @REF01")
    declared = ["C01", "S01", "P01", "PRD01", "KF02", "REF01"]
    assert named_asset_ids(shot, declared) == \
        ["C01", "PRD01", "KF02", "REF01"]
    # undeclared mentions do not resolve
    assert named_asset_ids(shot, ["C01"]) == ["C01"]


def test_named_asset_ids_scans_state_chain_text():
    shot = _shot("a quiet room",
                 cut_point={"action": "@REF01 sways in the doorway"},
                 end_state={"posture": "@PRD01 still in hand"})
    assert named_asset_ids(shot, ["PRD01", "REF01"]) == ["PRD01", "REF01"]


def test_named_asset_ids_legacy_fallback():
    # pre-v1.9 callers pass no declared set: the trio heuristics hold
    shot = _shot("consistent character design. Light list: Setting: dusk",
                 start_prop_state={"position": "anchor"})
    assert named_asset_ids(shot) == ["C01", "S01", "P01"]
    # bare legacy ids in the cut contract still count (the mug bug)
    shot = _shot("two people talk",
                 cut_point={"action": "P01 slides across the table"})
    assert named_asset_ids(shot) == ["P01"]
    # heuristics only fire for declared ids
    shot = _shot("consistent character design")
    assert named_asset_ids(shot, ["PRD01"]) == []


# --- validate_refs -----------------------------------------------------------

def test_validate_refs_clean_board():
    report = validate_refs(_board())
    assert report["ok"] and report["issues"] == []
    assert report["referenced"] == ["C01", "S01", "P01"]
    assert report["unreferenced"] == []


def test_validate_refs_unregistered_reference_is_error():
    board = _board()
    board["shots"][0]["asset_refs"] = ["C01", "S01", "P01", "X99"]
    report = validate_refs(board)
    assert not report["ok"]
    assert any(i["kind"] == "unknown_ref" and "X99" in i["msg"]
               for i in report["issues"])


def test_validate_refs_unregistered_mention_is_error():
    board = _board()
    board["shots"][1]["visual_prompt"] += " @PRD07 gleams on the counter."
    report = validate_refs(board)
    assert not report["ok"]
    assert any("mentions @PRD07" in i["msg"] for i in report["issues"])


def test_validate_refs_unreferenced_is_warning():
    board = _board(assets=[{"type": "product", "label": "the watch"}])
    report = validate_refs(board)
    assert report["ok"]  # warnings do not block
    assert report["warnings"] == 1
    assert report["unreferenced"] == ["PRD01"]
    assert any(i["kind"] == "unreferenced" and i["level"] == "warning"
               for i in report["issues"])


def test_validate_refs_missing_reference_is_error():
    board = _board()
    board["shots"][2]["asset_refs"] = ["C01", "S01"]
    report = validate_refs(board)
    assert not report["ok"]
    assert any(i["kind"] == "missing_ref" and "misses P01" in i["msg"]
               for i in report["issues"])


def test_validate_refs_keyframe_snapshot_consistency():
    board = _board()
    board["assets"].append({
        "id": "KF01", "type": "keyframe", "label": "hook frame",
        "reference": {"path": "frames/kf1.jpg", "scope": "frame"},
        "lock_text": "", "first_shot": 1, "shots": [1],
        "canonical": False, "snapshot_id": "SNAP-01"})
    board["shots"][0]["asset_refs"].append("KF01")
    assert validate_refs(board)["ok"]
    # a keyframe freezing a snapshot no shot boundary has
    broken = copy.deepcopy(board)
    broken["assets"][-1]["snapshot_id"] = "SNAP-09"
    report = validate_refs(broken)
    assert not report["ok"]
    assert any(i["kind"] == "keyframe_snapshot" and "SNAP-09" in i["msg"]
               for i in report["issues"])
    # a keyframe referenced by a shot that does not span its snapshot
    broken = copy.deepcopy(board)
    broken["assets"][-1]["snapshot_id"] = "SNAP-03"
    report = validate_refs(broken)
    assert not report["ok"]
    assert any(i["kind"] == "keyframe_snapshot" and "shot 1" in i["msg"]
               for i in report["issues"])


def test_validate_refs_explicit_registry_argument():
    board = _board()
    registry = [{"id": "C01", "type": "character", "label": "cat"}]
    report = validate_refs(board, registry)
    assert not report["ok"]  # S01/P01 references are unregistered here
    assert report["assets"] == 1


def test_core_validate_asset_refs_keeps_legacy_format():
    board = _board(assets=[{"type": "product", "label": "the watch"}])
    problems = validate_asset_refs(board)
    assert any(p.startswith("warning:") and "PRD01" in p for p in problems)
    broken = _board()
    broken["shots"][0]["asset_refs"] = ["C01", "S01", "P01", "X99"]
    assert any("unknown asset X99" in p
               for p in validate_asset_refs(broken))
    broken = _board()
    broken["shots"][1]["asset_refs"] = ["C01", "S01"]
    assert any("asset_refs misses P01" in p
               for p in validate_asset_refs(broken))
    assert validate_asset_refs(_board()) == []


# --- make_storyboard assets parameter ----------------------------------------

def test_storyboard_default_registry_fields():
    board = _board()
    for entry in board["assets"]:
        assert set(entry) >= {"id", "type", "label", "reference",
                              "lock_text", "first_shot", "shots",
                              "canonical"}
        assert entry["shots"] == [1, 2, 3, 4, 5]
        assert entry["first_shot"] == 1
    c01 = resolve_asset(board["assets"], "C01")
    assert c01["lock_text"] == board["character_lock"]
    assert board["grammar"]["problems"] == []


def test_storyboard_preregistered_product_with_lock():
    board = _board(assets=[{"type": "product", "label": "the watch",
                            "lock_text": "brushed steel watch, blue dial"}])
    prd = resolve_asset(board["assets"], "PRD01")
    assert prd is not None and prd["shots"] == [1, 2, 3, 4, 5]
    for shot in board["shots"]:
        assert "PRD01" in shot["asset_refs"]
        assert "@PRD01 lock — brushed steel watch, blue dial." \
            in shot["visual_prompt"]
    assert "@PRD01 (product)" in board["consistency_lock"]
    assert board["grammar"]["problems"] == []


def test_storyboard_preregistered_without_lock_warns():
    board = _board(assets=[{"type": "reference", "label": "mood board",
                            "reference": "refs/mood.jpg"}])
    ref = resolve_asset(board["assets"], "REF01")
    assert ref["canonical"] is True
    assert ref["shots"] == [] and ref["first_shot"] is None
    assert any("warning:" in p and "REF01" in p
               for p in board["grammar"]["problems"])


def test_storyboard_enriches_default_asset_by_id():
    board = _board(assets=[{"id": "C01", "type": "character",
                            "label": "the cat chef, scarred ear",
                            "reference": {"path": "refs/cat.jpg",
                                          "scope": "identity"}}])
    assert [a["id"] for a in board["assets"]] == ["C01", "S01", "P01"]
    c01 = resolve_asset(board["assets"], "C01")
    assert c01["label"] == "the cat chef, scarred ear"
    assert c01["reference"]["path"] == "refs/cat.jpg"


def test_continuation_inherits_registry_in_full():
    b1 = _board(assets=[{"type": "product", "label": "the watch",
                         "lock_text": "brushed steel watch"}])
    b2 = make_continuation(b1, "the cat serves the soup", 15, 3)
    assert b2["assets"] == b1["assets"]
    assert any("asset registry inherited in full" in line
               and "PRD01" in line
               for line in b2["continuity"]["inherited"])
    assert b2["grammar"]["continuation_problems"] == []


# --- ledger scaffold back-links ----------------------------------------------

def test_scaffold_registry_first_with_backlinks():
    board = _board(assets=[{"type": "reference", "label": "mood board",
                            "reference": "refs/mood.jpg"}])
    ledger = scaffold_from_board(board, provider="Kuaishou", model="kling")
    ids = [a["id"] for a in ledger["assets"]]
    assert ids[:4] == ["C01", "S01", "P01", "REF01"]
    assert ids[4:] == [f"shot-{i}" for i in range(1, 6)]
    by_id = {a["id"]: a for a in ledger["assets"]}
    assert by_id["C01"]["source"] == "generated"
    assert by_id["C01"]["registry_id"] == "C01"
    assert by_id["C01"]["shots"] == [1, 2, 3, 4, 5]
    assert by_id["REF01"]["source"] == "user"
    assert by_id["REF01"]["license"] == "user-owned"
    assert by_id["REF01"]["path"] == "refs/mood.jpg"
    assert by_id["shot-2"]["registry_id"] == ["C01", "S01", "P01"]
    assert by_id["shot-2"]["shots"] == [2]
    assert validate_assets(ledger)["ok"]


def test_scaffold_without_registry_keeps_old_shape():
    board = {"title": "test film",
             "shots": [{"index": i + 1} for i in range(3)]}
    ledger = scaffold_from_board(board, provider="Kuaishou", model="kling")
    assert [a["id"] for a in ledger["assets"]] == \
        ["shot-1", "shot-2", "shot-3"]
    assert validate_assets(ledger)["ok"]


def test_old_ledger_without_registry_fields_still_valid():
    ledger = {"version": "1.0", "assets": [
        {"id": "shot-1", "type": "video", "source": "generated",
         "provider": "Kuaishou", "model": "kling",
         "license": "model-output: Kuaishou terms",
         "usage": "shot 1", "cost_usd": 0.0}]}
    assert validate_assets(ledger)["ok"]
    bad = copy.deepcopy(ledger)
    bad["assets"][0]["registry_id"] = 42
    assert not validate_assets(bad)["ok"]
    bad = copy.deepcopy(ledger)
    bad["assets"][0]["shots"] = "1"
    assert not validate_assets(bad)["ok"]
