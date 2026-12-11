"""v1.9 casebook: structured case techniques + four injection points.

Cases ship as package data (data/cases/*.json, strict-loaded like
the genre packs); builders accept ``reference`` (case id, free text
like 「参考牛奶浪」, or a resolved dict) and fill their technique
slots. Priority contract: explicit parameters (character / prop /
dialogue / signature / camera anchor / variant / lights override /
continuation locks) win over technique; technique wins over the
genre-pack defaults.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from promptforge.casebook import (CASES, list_cases, load_case,
                                  resolve_reference, technique_lines,
                                  validate_casebook)
from promptforge.core import GENRES

REPO_ROOT = Path(__file__).resolve().parent.parent
CASES_DIR = REPO_ROOT / "src" / "promptforge" / "data" / "cases"

EXPECTED_IDS = {
    "milk-wave-slow-motion", "chinese-dance-watersleeve",
    "tibetan-girl-documentary", "tibetan-pov-golden-mountain",
    "cafe-morning-dialogue", "mug-table-continuity",
    # v2.5 technique cases
    "product-reveal-beats", "exploded-view-teardown",
    "isometric-section-diagram", "concept-mapping-machine",
    "shared-element-match-morph",
}


# --- loading / validation -------------------------------------------

def test_casebook_validates_clean():
    result = validate_casebook()
    assert result == {"ok": True, "issues": []}


def test_six_cases_ship_with_real_genre_keys():
    assert set(CASES) == EXPECTED_IDS
    for case in CASES.values():
        # original six are user-owned; v2.5 technique cases
        # carry an honest MIT-adapted-method license note
        assert case["license"] == "user-owned" or \
            case["license"].startswith("MIT-adapted method"), case["id"]
        assert case["genres"], case["id"]
        for genre in case["genres"]:
            assert genre in GENRES, (case["id"], genre)
        technique = case["technique"]
        for field in ("camera", "lighting", "composition", "motion"):
            assert isinstance(technique[field], str)
        for field in ("guardrails", "negative", "post"):
            assert isinstance(technique[field], list)
        assert case["evidence"]["verdict"]
        assert isinstance(case["evidence"]["metrics"], dict)


def test_list_cases_filters_by_genre():
    assert {c["id"] for c in list_cases()} == EXPECTED_IDS
    dance = list_cases(genre="dance")
    assert [c["id"] for c in dance] == ["chinese-dance-watersleeve"]
    assert list_cases(genre="horror") == []


def test_load_case_returns_a_copy():
    case = load_case("milk-wave-slow-motion")
    case["technique"]["camera"] = "mutated"
    assert load_case("milk-wave-slow-motion")["technique"]["camera"] \
        != "mutated"
    with pytest.raises(KeyError):
        load_case("no-such-case")


def test_packaged_case_files_exist_and_pyproject_declares_them():
    index = json.loads((CASES_DIR / "index.json").read_text("utf-8"))
    assert {e["id"] for e in index["cases"]} == EXPECTED_IDS
    for entry in index["cases"]:
        assert (CASES_DIR / entry["file"]).is_file(), entry
    pyproject = (REPO_ROOT / "pyproject.toml").read_text("utf-8")
    assert '"data/cases/*.json"' in pyproject


# --- resolve ---------------------------------------------------------

def test_resolve_by_id_title_and_alias():
    assert resolve_reference("milk-wave-slow-motion")["id"] \
        == "milk-wave-slow-motion"
    assert resolve_reference("牛奶浪慢动作广告镜头")["id"] \
        == "milk-wave-slow-motion"
    assert resolve_reference("水袖")["id"] == "chinese-dance-watersleeve"
    assert resolve_reference("MILK WAVE")["id"] == "milk-wave-slow-motion"


def test_resolve_free_text_containment():
    assert resolve_reference("参考牛奶浪那条的做法")["id"] \
        == "milk-wave-slow-motion"
    assert resolve_reference("like the cafe morning one")["id"] \
        == "cafe-morning-dialogue"
    assert resolve_reference("参考日照金山")["id"] \
        == "tibetan-pov-golden-mountain"


def test_resolve_miss_and_dict_passthrough():
    assert resolve_reference("参考某个不存在的案例") is None
    assert resolve_reference("") is None
    assert resolve_reference(None) is None
    case = load_case("mug-table-continuity")
    assert resolve_reference(case) is case


def test_technique_lines_shape():
    lines = technique_lines(load_case("milk-wave-slow-motion"))
    assert set(lines) == {"camera", "lighting", "composition",
                          "motion", "guardrails", "negative", "post"}
    assert "45-degree" in lines["lighting"]
    assert "white-on-white" in lines["negative"]


# --- cinematic injection ---------------------------------------------

def test_cinematic_injection_carries_technique_and_keeps_lint():
    from promptforge.cinematic import build_cinematic_prompt, lint_prompt
    base = build_cinematic_prompt("a milk wave product film",
                                  genre="product")
    ref = build_cinematic_prompt("a milk wave product film",
                                 genre="product",
                                 reference="milk-wave-slow-motion")
    assert "45-degree side light" in ref          # lighting slot
    assert "typography safe-area" in ref          # composition anchor
    assert "locked-off macro frame" in ref        # camera_motion slot
    assert "crest curl" in ref                    # motion into beats
    assert "dry ASMR foley only" in ref           # guardrails
    assert "white-on-white" in ref                # exclusions
    assert lint_prompt(ref)["score"] >= lint_prompt(base)["score"]


def test_cinematic_json_injection():
    from promptforge.cinematic import build_cinematic_json
    doc = build_cinematic_json("a milk wave product film",
                               genre="product", reference="参考牛奶浪")
    assert doc["reference_case"] == {
        "id": "milk-wave-slow-motion", "title": "牛奶浪慢动作广告镜头"}
    assert "45-degree" in doc["cinematography"]["lighting"]
    assert "typography safe-area" in doc["shot"]["composition"]
    plain = build_cinematic_json("a milk wave product film",
                                 genre="product")
    assert "reference_case" not in plain
    assert "lighting" not in plain["cinematography"]


def test_cinematic_explicit_parameters_win_over_technique():
    from promptforge.cinematic import build_cinematic_prompt
    text = build_cinematic_prompt(
        "a dancer performs", genre="dance", camera="imax",
        character="a woman in a celadon water-sleeve costume",
        prop="a guqin", dialogue=["Watch the sleeve."],
        signature_override={"force_sequence": "CUSTOM FORCE LINE"},
        reference="chinese-dance-watersleeve")
    # explicit locks survive verbatim
    assert "@C01 identity lock — a woman in a celadon" in text
    assert "CUSTOM FORCE LINE" in text
    assert '"Watch the sleeve."' in text
    # technique still fills its own slots
    assert "warm practical light" in text
    assert "waist to torso to shoulder to sleeve" in text


def test_cinematic_variant_camera_contract_wins_over_technique():
    from promptforge.cinematic import build_cinematic_prompt
    text = build_cinematic_prompt(
        "sunrise over a peak", genre="travel", variant="pov",
        reference="tibetan-pov-golden-mountain")
    # the explicit POV contract stays primary; technique appends
    assert "camera is the protagonist's eyes" in text
    assert "reference technique (tibetan-pov-golden-mountain)" in text


def test_unknown_reference_raises():
    from promptforge.cinematic import build_cinematic_prompt
    with pytest.raises(ValueError):
        build_cinematic_prompt("anything", reference="no-such-case")


# --- storyboard injection ---------------------------------------------

def test_storyboard_carries_reference_case_and_technique():
    from promptforge.core import make_storyboard
    board = make_storyboard("a milk wave product film", genre="product",
                            reference="milk-wave-slow-motion")
    assert board["reference_case"] == {
        "id": "milk-wave-slow-motion", "title": "牛奶浪慢动作广告镜头"}
    assert "45-degree" in board["lights"]["key"]
    shot = board["shots"][0]
    assert "typography safe-area" in shot["visual_prompt"]
    assert "crest curl" in shot["visual_prompt"]
    assert "white-on-white" in shot["negative_prompt"]
    assert "locked-off macro" in shot["move_spec"]["reference_technique"]


def test_storyboard_specific_camera_values_win_over_technique():
    from promptforge.core import make_storyboard
    board = make_storyboard("a dancer performs", genre="dance",
                            reference="chinese-dance-watersleeve")
    for shot in board["shots"]:
        # dance moves are per-shot contracts: the camera string keeps
        # them, the technique is recorded in move_spec instead
        assert "reference technique:" not in shot["camera"]
        assert "same viewpoint and scale" in \
            shot["move_spec"]["reference_technique"]
    plain = make_storyboard("a dancer performs", genre="dance")
    assert "reference_case" not in plain
    assert "reference_technique" not in plain["shots"][0]["move_spec"]


def test_storyboard_continuation_inherits_reference_case():
    from promptforge.core import make_continuation, make_storyboard
    board = make_storyboard("a milk wave product film", genre="product",
                            reference="milk-wave-slow-motion")
    seg2 = make_continuation(board, "the wave settles")
    assert seg2["reference_case"]["id"] == "milk-wave-slow-motion"
    # continuation lights are verbatim: technique does not re-key them
    assert seg2["lights"]["key"] == board["lights"]["key"]


# --- shotcard + auto injection ----------------------------------------

def test_shotcard_lighting_channel_priority():
    from promptforge.shotcard import build_shot_card
    card = build_shot_card("a cafe chat", genre="healing",
                           reference="cafe-morning-dialogue")
    assert "overcast window key" in card["lights"]["key"]
    assert card["reference_case"]["id"] == "cafe-morning-dialogue"
    explicit = build_shot_card(
        "a cafe chat", genre="healing", reference="cafe-morning-dialogue",
        lights={"key": "EXPLICIT KEY LIGHT"})
    assert explicit["lights"]["key"] == "EXPLICIT KEY LIGHT"


def test_auto_package_propagates_reference():
    from promptforge.auto import build_auto_package
    result = build_auto_package("a milk wave product film",
                                genre="product", seconds=20,
                                write=False,
                                reference="milk-wave-slow-motion")
    assert result["manifest"]["reference_case"] == "milk-wave-slow-motion"
    board = json.loads(result["files"]["storyboard.json"])
    assert board["reference_case"]["id"] == "milk-wave-slow-motion"
    assert "45-degree" in result["files"]["shots/shot-01.txt"]
    assert "45-degree" in result["files"]["shotcards.md"]
    plain = build_auto_package("a milk wave product film",
                               genre="product", seconds=20, write=False)
    assert plain["manifest"]["reference_case"] is None
