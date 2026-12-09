"""UGC matrix pipeline (v1.10): hook x demo preset, hook formula
validation, 1-face-1-hook matrix builder with budget-guard costing,
and the markdown review table.

Pins the method rules: the demo is made once and shared, hooks are
batch-varied under the claim -> bridge -> demo-reveal formula with
true/achievable numbers, pairing is strictly 1:1 so weekly data can
attribute face vs hook, the 定妆 -> 试样 -> 铺量 gates block scaling
before a visual check, and publishing goes to the inbox for a human
final check.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.pipelines import (HOOK_FORMULA, build_ugc_matrix,
                                   load_pipeline, ugc_matrix_to_markdown,
                                   validate_hook, validate_pipeline)

PRODUCT = "ForgeBottle"


def _hook(hook_id="h1", **overrides):
    hook = {
        "id": hook_id,
        "text": "Nobody believes this bottle cleans itself. Watch this.",
        "claim": "this bottle cleans itself",
        "bridge": "Watch this",
        "product_name": PRODUCT,
        "numbers": [{"value": 3, "achievable": True}],
    }
    hook.update(overrides)
    return hook


def _face(face_id="f1", **overrides):
    face = {"id": face_id, "portrait_lock": f"lock:{face_id}",
            "voice_ref": f"voice:{face_id}"}
    face.update(overrides)
    return face


DEMO = {"id": "demo-main", "name": "self-clean demo",
        "narration": "One press and the bottle scrubs itself clean "
                     "in under a minute."}


# --- preset ---

def test_ugc_preset_loads_and_validates():
    pipeline = load_pipeline("ugc-matrix")
    assert pipeline["name"] == "ugc-matrix"
    assert pipeline["version"] == "1.0"
    assert pipeline["category"] == "ugc-matrix"
    assert pipeline["budget_default_usd"] == 15.0
    assert pipeline["external_inputs"] == ["product", "demo_recording",
                                           "reference_hooks"]
    report = validate_pipeline(pipeline)
    assert report["ok"], report["problems"]
    assert [s["name"] for s in pipeline["stages"]] == [
        "hook_research", "character_lock", "hook_generation",
        "demo_segment", "assembly", "publish_inbox", "data_review"]
    assert all(s["checkpoint"] is True for s in pipeline["stages"])


def test_ugc_preset_gates():
    pipeline = load_pipeline("ugc-matrix")
    by_name = {s["name"]: s for s in pipeline["stages"]}
    # Human gates: 定妆 faces, 试样 listen test, inbox final check.
    assert by_name["character_lock"]["human_gate"] is True
    assert by_name["character_lock"]["director_gate"] is True
    assert by_name["hook_generation"]["human_gate"] is True
    assert by_name["publish_inbox"]["human_gate"] is True
    # The three scaling gates are named in criteria/review text.
    blob = " ".join(
        text for stage in pipeline["stages"]
        for text in (stage.get("success_criteria") or [])
        + (stage.get("review_focus") or []))
    for gate in ("定妆", "试样", "铺量"):
        assert gate in blob
    assert "1 face = 1 hook" in blob
    assert "achievable" in blob


def test_ugc_preset_artifact_chain():
    pipeline = load_pipeline("ugc-matrix")
    by_name = {s["name"]: s for s in pipeline["stages"]}
    assert by_name["hook_research"]["outputs"] == ["hook_list"]
    assert by_name["character_lock"]["outputs"] == ["character_locks"]
    assert by_name["demo_segment"]["outputs"] == ["demo_clip"]
    assert by_name["assembly"]["inputs"] == ["hook_clips", "demo_clip"]
    assert by_name["data_review"]["outputs"] == ["next_hook_list"]


# --- validate_hook ---

def test_validate_hook_clean():
    assert validate_hook(_hook()) == []


def test_validate_hook_catches_product_name_in_hook():
    hook = _hook(text=f"This {PRODUCT} cleans itself. Watch this.")
    problems = validate_hook(hook)
    assert any("product name" in p and "demo" in p for p in problems)


def test_validate_hook_catches_unachievable_number():
    hook = _hook(numbers=[{"value": 100, "achievable": False}])
    problems = validate_hook(hook)
    assert any("not achievable" in p for p in problems)


def test_validate_hook_catches_missing_bridge_and_claim():
    problems = validate_hook(_hook(bridge=""))
    assert any("bridge" in p for p in problems)
    problems = validate_hook(_hook(claim=None))
    assert any("claim" in p for p in problems)


def test_validate_hook_catches_overlong_hook():
    long_text = " ".join(["word"] * (HOOK_FORMULA["max_words"] + 1))
    problems = validate_hook(_hook(text=long_text))
    assert any("words" in p for p in problems)


def test_hook_formula_shape():
    assert HOOK_FORMULA["max_words"] == 25
    assert "demo" in HOOK_FORMULA["reveal_rule"]
    assert "achievable" in HOOK_FORMULA["numbers_rule"]


# --- build_ugc_matrix ---

def _matrix(n=3, **kwargs):
    hooks = [_hook(f"h{i + 1}") for i in range(n)]
    faces = [_face(f"f{i + 1}") for i in range(n)]
    return build_ugc_matrix(DEMO, hooks, faces, **kwargs)


def test_build_matrix_n_videos_for_n_pairs():
    matrix = _matrix(4)
    assert matrix["format"] == "promptforge.ugc-matrix/1"
    assert len(matrix["videos"]) == 4
    assert matrix["attribution"]["pairs"] == {
        "f1": "h1", "f2": "h2", "f3": "h3", "f4": "h4"}
    assert matrix["publish"] == {"mode": "inbox",
                                 "human_final_check": True,
                                 "ai_label": True}
    assert [g["gate"] for g in matrix["gates"]][:3] == \
        ["定妆", "试样", "铺量"]


def test_build_matrix_enforces_one_to_one():
    with pytest.raises(ValueError, match="1 face = 1 hook"):
        build_ugc_matrix(DEMO, [_hook("h1")], [_face("f1"), _face("f2")])
    with pytest.raises(ValueError, match="duplicate face"):
        build_ugc_matrix(DEMO, [_hook("h1"), _hook("h2")],
                         [_face("f1"), _face("f1")])
    with pytest.raises(ValueError, match="duplicate hook"):
        build_ugc_matrix(DEMO, [_hook("h1"), _hook("h1")],
                         [_face("f1"), _face("f2")])


def test_build_matrix_rejects_bad_hooks():
    bad = _hook("h2", text=f"Try {PRODUCT} now. Watch this.")
    with pytest.raises(ValueError, match="hook validation failed"):
        build_ugc_matrix(DEMO, [_hook("h1"), bad],
                         [_face("f1"), _face("f2")])


def test_build_matrix_boards_share_demo_with_per_face_voice():
    matrix = _matrix(3)
    demo_refs = set()
    voices = []
    for video in matrix["videos"]:
        shots = video["board"]["shots"]
        assert len(shots) == 2
        hook_shot, demo_shot = shots
        assert hook_shot["kind"] == "hook"
        assert hook_shot["face_id"] == video["face_id"]
        assert hook_shot["dialogue"] == video["hook_text"]
        assert hook_shot["seconds"] == 4.0
        assert demo_shot["kind"] == "demo"
        assert demo_shot["shared"] is True
        assert demo_shot["seconds"] == 15.0
        demo_refs.add(demo_shot["demo_ref"])
        voices.append(demo_shot["narration_voice_ref"])
    assert demo_refs == {"demo-main"}  # one shared demo
    assert voices == ["voice:f1", "voice:f2", "voice:f3"]


def test_build_matrix_cost_is_consistent():
    matrix = _matrix(5)
    total = matrix["cost"]["total_usd"]
    assert total > 0
    assert matrix["per_video_usd"] > 0
    assert matrix["per_video_usd"] == pytest.approx(
        round(total / 5, 4), abs=1e-9)
    ops = [line["operation"] for line in matrix["cost"]["line_items"]]
    assert any("shared demo" in op for op in ops)
    assert sum("hook clip" in op for op in ops) == 5
    assert sum("narration variant" in op for op in ops) == 5


def test_build_matrix_demo_amortizes_with_scale():
    small = _matrix(2)
    large = _matrix(10)
    # The one-off portrait/demo share dilutes: per-video cost does
    # not grow with batch size.
    assert large["per_video_usd"] <= small["per_video_usd"]


# --- markdown ---

def test_markdown_contains_rows_formula_and_gates():
    matrix = _matrix(3)
    md = ugc_matrix_to_markdown(matrix)
    for face_id, hook_id in matrix["attribution"]["pairs"].items():
        assert face_id in md
        assert hook_id in md
    assert "cleans itself" in md  # hook text row
    assert "Hook formula" in md
    assert "revealed only in the demo" in md
    for gate in ("定妆", "试样", "铺量"):
        assert gate in md
    assert "inbox" in md
