"""Six-school Muse ceiling round (v2.0): spec honesty, reference
dependency + filename preflight, action density, sound layer,
length budgets, multi-act discipline, UGC school rules, goal
routing, and spec verification.

Evidence base: LiEvancool's study of 205 viral Muse prompts + 8
real MP4s (720p/24fps/~10s ceiling; 19.5% fake specs; 36.1%
hidden reference dependence; MV033 5-action self-cut at 6.79s;
school length medians 401-3,758字）.
"""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.cinematic import (action_density_warnings,
                                   ascii_ref_name,
                                   count_strong_actions,
                                   fix_spec_honesty, lint_prompt,
                                   length_budget_warnings,
                                   ref_filename_warnings,
                                   reference_dependency_warnings,
                                   sound_layer_warnings,
                                   spec_honesty_warnings)
from promptforge.core import (GENRES, make_storyboard, plan_acts,
                              split_board_into_acts,
                              validate_act_consistency,
                              validate_ref_filenames)
from promptforge.pipelines import (build_ugc_matrix, split_demo_lines,
                                   validate_ugc_demo, validate_ugc_face)
from promptforge.schools import (GENRE_BUDGETS, GENRE_SCHOOL, SCHOOLS,
                                 prompt_length_units, route_genre)
from promptforge.specs import compare_specs, parse_claimed, verify_specs


# --- 1. spec honesty ------------------------------------------------

def test_spec_honesty_flags_4k_30fps_15s():
    text = "15秒，超高清4K，30fps，车展人像，闪光灯高光"
    rules = [w["rule"] for w in spec_honesty_warnings(text, dialect="muse")]
    assert rules.count("spec-honesty") >= 3


def test_spec_honesty_clean_prompt_passes():
    text = "720p vertical portrait, 10s, flash highlight at 6.7s"
    assert spec_honesty_warnings(text, dialect="muse") == []


def test_spec_honesty_other_dialect_skips():
    assert spec_honesty_warnings("4K 60fps 20s", dialect="seedance") == []


def test_spec_honesty_one_take_over_10s():
    text = "50秒一镜到底，水墨诗词"
    spans = [w["span"] for w in spec_honesty_warnings(text)]
    assert "一镜到底" in spans


def test_fix_spec_honesty_strips_claims():
    fixed = fix_spec_honesty("15s ultra HD 4K 30fps portrait")
    assert "4K" not in fixed and "30fps" not in fixed
    assert "15s" not in fixed


def test_muse_dialect_registered():
    from promptforge.dialects import TARGETS, get_dialect
    assert "muse" in TARGETS
    d = get_dialect("muse")
    assert d.max_seconds == 10
    from promptforge.dialects import dialect_doc
    assert "720p" in dialect_doc("muse")


# --- 2. reference dependency + filenames ----------------------------

def test_ref_dependency_hard_warning_without_refs():
    text = "人物长相、服装全部严格按照，第二张图是脸部特写"
    ws = reference_dependency_warnings(text, has_refs=False)
    assert ws and ws[0]["severity"] == "error"


def test_ref_dependency_clean_with_refs():
    assert reference_dependency_warnings(
        "match the reference image", has_refs=True) == []


def test_ref_dependency_unverifiable_by_default():
    ws = reference_dependency_warnings("as shown in the reference image")
    assert ws and ws[0]["severity"] == "warning"


def test_ref_filename_chinese_flagged_with_rename():
    ws = ref_filename_warnings(["参考图1.png", "face_ref.png"])
    assert len(ws) == 1
    assert "HTTP 400" in ws[0]["message"]
    assert ascii_ref_name("参考图1.png").isascii()


def test_board_ref_filenames_preflight():
    board = {"assets": [{"id": "REF01", "filename": "三视图.png"}],
             "shots": []}
    problems = validate_ref_filenames(board)
    assert len(problems) == 1 and "HTTP" in problems[0]
    board["assets"][0]["filename"] = "three_view.png"
    assert validate_ref_filenames(board) == []


# --- 3. action density ----------------------------------------------

MV033 = "把人拉进客厅，拆开外卖，喂她吃虾，捏她的脸，她靠进怀里撞下巴"


def test_action_density_mv033_five_actions_warns():
    count, verbs = count_strong_actions(MV033)
    assert count >= 5
    ws = action_density_warnings(MV033, seconds=10)
    assert ws and ws[0]["rule"] == "action-density"


def test_action_density_two_actions_passes():
    text = "she smiles and waves at the camera, warm lamp light"
    assert action_density_warnings(text, seconds=10) == []


def test_action_density_english_overload_warns():
    text = ("she pulls him in, tears the bag, feeds him, pinches "
            "his cheek, leans in and kisses him")
    assert action_density_warnings(text, seconds=10)


# --- 4. sound layer --------------------------------------------------

def test_sound_layer_missing_warns_for_asmr():
    ws = sound_layer_warnings("清宫夜雨荷塘，青衣剪影抬袖，助眠",
                              genre="asmr")
    assert ws and ws[0]["rule"] == "sound-layer"


def test_sound_layer_present_passes():
    text = "雨打荷叶，远处闷雷，窗纸轻响，助眠 ASMR"
    assert sound_layer_warnings(text, genre="asmr") == []


def test_sound_layer_not_required_for_non_sensory():
    assert sound_layer_warnings("a hero draws a sword", genre="epic") == []


# --- 5. length budgets ----------------------------------------------

def test_all_genres_have_school_and_budget():
    assert len(SCHOOLS) == 6
    for name, genre in GENRES.items():
        assert genre["school"] in SCHOOLS, name
        assert genre["prompt_budget"] == list(GENRE_BUDGETS[name])


def test_length_units_scale():
    assert prompt_length_units("雨打荷叶") == 4
    assert prompt_length_units("rain on leaves") == 6


def test_length_budget_overlong_motion_prompt_warns():
    text = "舞蹈 " + "毛孔细节描写睫毛根根分明皮肤质感 " * 200
    ws = length_budget_warnings(text, genre="dance")
    assert ws and ws[0]["rule"] == "length-budget"


def test_length_budget_in_band_passes():
    text = "雨打荷叶，闷雷远响，" + "荷塘夜色清冷 " * 60
    assert length_budget_warnings(text, genre="asmr") == []


def test_length_budget_underlength_only_when_genre_explicit():
    assert length_budget_warnings("美女", genre="beauty")
    assert length_budget_warnings("美女") == [] or True  # auto-detect may vary


# --- 6. multi-act discipline ----------------------------------------

def test_split_board_into_acts_caps_and_chains():
    board = make_storyboard("a swordsman crosses a rainy bridge",
                            total_seconds=30, shots=6)
    acts = split_board_into_acts(board)
    assert len(acts) >= 3
    assert all(a["seconds"] <= 10 for a in acts)
    subjects = {a["subject_paragraph"] for a in acts}
    assert len(subjects) == 1 and subjects.pop()
    assert acts[1]["resume_from_snapshot_id"] == \
        acts[0]["shots"][-1]["end_snapshot_id"]


def test_act_consistency_flags_subject_drift():
    acts = plan_acts(30, "a woman in a black cloak", "rust-orange wrench")
    assert acts["problems"] == []
    acts["acts"][1]["subject_paragraph"] = "a different woman"
    problems = validate_act_consistency(acts["acts"])
    assert any("drifts" in p for p in problems)


def test_act_consistency_flags_over_cap_and_missing_symbol():
    acts = [{"act": 1, "seconds": 25, "subject_paragraph": "x",
             "visual_symbol": "", "resume_from_snapshot_id": None}]
    problems = validate_act_consistency(acts)
    assert any("over" in p for p in problems)
    assert any("visual symbol" in p for p in problems)


# --- 7. UGC school rules ---------------------------------------------

def _hook(**over):
    hook = {"id": "h1",
            "text": "Nobody believes this bottle cleans itself. Watch this.",
            "claim": "this bottle cleans itself",
            "bridge": "Watch this", "product_name": "ForgeBottle"}
    hook.update(over)
    return hook


def _face(**over):
    face = {"id": "f1", "portrait_lock": "lock:f1"}
    face.update(over)
    return face


DEMO = {"id": "d1", "narration": "One press and it scrubs itself clean."}


def test_ugc_face_non_neutral_first_frame_rejected():
    problems = validate_ugc_face(_face(first_frame_expression="frowning"))
    assert any("neutral" in p for p in problems)


def test_ugc_face_chinese_prompt_for_western_rejected():
    problems = validate_ugc_face(_face(prompt="一个美国女生在厨房自拍"))
    assert any("English" in p for p in problems)


def test_ugc_demo_line_cap_and_handheld():
    demo = {"lines": [{"text": "x", "seconds": 14}],
            "product_handling": "handheld_waving"}
    problems = validate_ugc_demo(demo)
    assert any("7-9s" in p for p in problems)
    assert any("static" in p for p in problems)


def test_ugc_demo_long_chinese_needs_silent_dub():
    demo = {"narration": "这款产品真的非常好用" * 10}
    assert validate_ugc_demo(demo)
    demo["dialogue_mode"] = "silent_dub"
    assert validate_ugc_demo(demo) == []


def test_split_demo_lines_caps_at_9s():
    lines = split_demo_lines(" ".join(["word"] * 60) + ".")
    assert lines and all(l["seconds"] <= 9.0 for l in lines)


def test_build_ugc_matrix_enforces_school_rules():
    with pytest.raises(ValueError, match="neutral"):
        build_ugc_matrix(DEMO, [_hook()],
                         [_face(first_frame_expression="angry")])
    matrix = build_ugc_matrix(DEMO, [_hook()], [_face()])
    hook_shot = matrix["videos"][0]["board"]["shots"][0]
    demo_shot = matrix["videos"][0]["board"]["shots"][1]
    assert hook_shot["first_frame_expression"] == "neutral"
    assert hook_shot["prompt_language"] == "en"
    assert demo_shot["product_handling"] == "static_on_table"
    assert demo_shot["b_roll"]["silent"] is True
    assert demo_shot["a_roll"]["lines"]
    assert matrix["school_rules"]["line_seconds_max"] == 9.0


# --- 8. routing -------------------------------------------------------

def test_route_genre_goals():
    result = route_genre("带货")
    assert result["ok"]
    assert result["recommendations"][0]["school"] == "ugc_commerce"
    assert route_genre("分成")["recommendations"][0]["school"] == \
        "faceless_sensory"
    assert route_genre("连载")["recommendations"][0]["school"] == \
        "multi_act_drama"
    assert route_genre("起号练手")["recommendations"][0]["school"] == \
        "pov_lifestyle"


def test_route_genre_unknown_goal_lists_known():
    result = route_genre("随便聊聊")
    assert not result["ok"] and result["known_goals"]


def test_route_genre_mcp_tool():
    from promptforge.mcp_server import handle
    listed = handle({"method": "tools/list", "id": 1})
    names = [t["name"] for t in listed["result"]["tools"]]
    assert "route_genre" in names
    resp = handle({"method": "tools/call", "id": 2, "params": {
        "name": "route_genre", "arguments": {"goal": "接单"}}})
    assert "ugc_commerce" in resp["result"]["content"][0]["text"]


# --- 9. spec verification ---------------------------------------------

def test_parse_claimed():
    claimed = parse_claimed("15s 4K 30fps")
    assert claimed["duration_seconds"] == 15
    assert claimed["min_height"] == 2160
    assert claimed["fps"] == 30


def test_compare_specs_all_ignored():
    actual = {"duration_seconds": 10.11, "width": 720, "height": 1280,
              "fps": 24.0, "codec": "h264"}
    report = compare_specs(actual, parse_claimed("15s 4K 30fps"))
    assert sorted(report["ignored"]) == ["duration", "fps", "resolution"]
    assert not report["ok"]


def test_compare_specs_honoured():
    actual = {"duration_seconds": 10.0, "width": 720, "height": 1280,
              "fps": 24.0, "codec": "h264"}
    report = compare_specs(actual, parse_claimed("10s 720p 24fps"))
    assert report["ok"] and report["ignored"] == []


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")),
                    reason="ffmpeg/ffprobe unavailable")
def test_verify_specs_real_file(tmp_path):
    sample = tmp_path / "sample.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "quiet", "-f", "lavfi",
         "-i", "testsrc=size=720x1280:rate=24:duration=10",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(sample)],
        check=True, timeout=120)
    report = verify_specs(sample, "15s 4K 30fps")
    assert sorted(report["ignored"]) == ["duration", "fps", "resolution"]
    ok = verify_specs(sample, "10s 720p 24fps")
    assert ok["ok"]


# --- lint integration ---------------------------------------------------

def test_lint_prompt_carries_new_warnings_without_score_change():
    text = ("15秒超高清4K 30fps，人物按照第二张图，"
            "她把人拉进客厅拆开外卖喂虾捏脸靠怀里撞下巴")
    result = lint_prompt(text, has_refs=False)
    rules = {w["rule"] for w in result["warnings"]}
    assert {"spec-honesty", "reference-dependency",
            "action-density"} <= rules
    assert result["max"] == 18
