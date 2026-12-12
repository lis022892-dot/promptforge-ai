"""v2.5 parameter layer: parametric camera, frame timeline,
motion vocabulary (duration+bounce springs, GSAP alignment,
stagger, dual clocks, intensity), physics vocabulary and prop
body types, technique cards, QC upgrades, Lottie export, and
the CLI/MCP wiring. Parameter models after three.js / Motion /
hairline / anatomy / anatomy-reveal (MIT); rapier / GSAP /
Remotion vocabulary only."""
import json

import pytest

from promptforge import __version__
from promptforge.cameramoves import (
    FOCAL_BANDS, build_camera_spec, camera_spec_text,
    camera_table_text, focal_band, focal_to_hfov, focal_to_vfov,
    lint_camera, vfov_to_focal,
)
from promptforge.core import make_storyboard
from promptforge.lottie import (
    build_lottie, demo_lottie, validate_lottie,
)
from promptforge.motion import (
    EASINGS, PERSONALITIES, bounce_to_zeta, classify_motion_clock,
    duration_spring, easing_value, inertia_spec, intensity_value,
    lint_motion, resolve_easing, shot_motion_spec, spring_params,
    spring_response, spring_settle_frames, stagger_spec,
)
from promptforge.qc import (
    build_qc_checklist, lint_readings, lint_spec_completeness,
    review_sampling_plan, spec_completeness,
)
from promptforge.realism import (
    annotate_prop_bodies, body_type_for_state, lint_prop_physics,
    physics_prompt_text, physics_spec, realism_block,
)
from promptforge.techniques import (
    exploded_spec, get_technique, lint_exploded, lint_product_reveal,
    lint_technique, list_techniques, product_reveal_plan,
)
from promptforge.timeline import (
    channel_value_at, evaluate_interpolate, frame_window,
    interpolate_spec, rescale_channel_keys, shot_windows,
    validate_beat_windows, validate_channel_keys,
    validate_interpolate,
)


# ---------------------------------------------------------------- camera

def test_version_is_250():
    assert __version__ == "2.6.1"  # v2.6 shot-spec release


def test_focal_bands_match_threejs_model():
    assert [b["focal_mm"] for b in FOCAL_BANDS] == [24, 35, 50, 85]
    expected = {24: 53.1, 35: 37.8, 50: 27.0, 85: 16.1}
    for band in FOCAL_BANDS:
        assert band["fov_deg"] == expected[band["focal_mm"]]
        assert band["fov_deg"] == pytest.approx(
            focal_to_vfov(band["focal_mm"]), abs=0.05)
    assert focal_to_hfov(35) == pytest.approx(54.4, abs=0.05)
    assert vfov_to_focal(37.8) == pytest.approx(35, abs=0.2)
    assert focal_band(40)["focal_mm"] == 35
    assert focal_band(70)["focal_mm"] == 85


def test_camera_spec_build_and_text():
    spec = build_camera_spec(50, orbit_deg=30, tilt_deg=-5,
                             dolly={"from_m": 3, "to_m": 1.5},
                             damping=True)
    assert spec["fov_deg"] == 27.0
    assert spec["damping"] == 0.05
    text = camera_spec_text(spec)
    assert "50mm lens" in text
    assert "dollies in" in text and "not a zoom" in text
    zoom = build_camera_spec(35, zoom={"from_x": 1, "to_x": 2.5})
    assert "zooms in" in camera_spec_text(zoom)
    assert "perspective stay put" in camera_spec_text(zoom)
    with pytest.raises(ValueError):
        build_camera_spec(35, dolly={"from_m": 3, "to_m": 2},
                          zoom={"from_x": 1, "to_x": 2})
    with pytest.raises(ValueError):
        build_camera_spec(35, dolly={"from_m": 2, "to_m": 2})
    assert "24mm" in camera_table_text()


def test_lint_camera_rules():
    push = lint_camera({"move": "slow_push", "focal_mm": 35})
    assert [f["rule"] for f in push] == ["camera.push-undeclared"]
    push_text = lint_camera({"text": "slow push-in on her face"})
    assert "camera.push-undeclared" in [f["rule"] for f in push_text]
    vertigo = lint_camera({"move": "dolly_zoom",
                           "dolly": {"from_m": 4, "to_m": 2},
                           "zoom": {"from_x": 1, "to_x": 2}})
    assert vertigo == []
    pole = lint_camera({"focal_mm": 35, "tilt_deg": 88})
    assert "camera.tilt-pole" in [f["rule"] for f in pole]
    mismatch = lint_camera({"focal_mm": 35, "fov_deg": 50})
    assert "camera.focal-fov-mismatch" in [f["rule"] for f in mismatch]
    clean = build_camera_spec(50, dolly={"from_m": 3, "to_m": 1.5},
                              damping=True)
    assert lint_camera(clean) == []


def test_cinematic_camera_line_parameterized():
    from promptforge.cinematic import build_cinematic_prompt, lint_prompt
    out = build_cinematic_prompt("a lighthouse keeper watches a storm",
                                 genre="epic", duration=10)
    assert "Camera rules:" in out
    assert "Lens spec: 35mm lens (37.8° vertical field of view)" in out
    assert lint_prompt(out)["score"] == 18


# ---------------------------------------------------------------- motion

def test_new_easings_and_gsap_alignment():
    for name in ("ease-in", "ease-out", "ease-in-out", "back-out",
                 "anticipate", "lift", "whip"):
        assert name in EASINGS
    assert EASINGS["back-out"]["bezier"] == (0.33, 1.53, 0.69, 0.99)
    assert EASINGS["lift"]["bezier"] == (0.32, 0.72, 0, 1)
    for name in list(EASINGS) + ["power2.out", "power4.inOut",
                                 "back.out(1.7)", "elastic.out(1,0.5)",
                                 "cubic.in", "sine.out"]:
        assert easing_value(name, 0) == pytest.approx(0, abs=1e-6)
        assert easing_value(name, 1) == pytest.approx(1, abs=1e-6)
    assert easing_value("anticipate", 0.25) < 0  # winds back first
    assert easing_value("back-out", 0.7) > 1     # overshoots
    assert easing_value("power2.out", 0.5) == pytest.approx(0.875)
    with pytest.raises(ValueError):
        resolve_easing("wobble-9000")


def test_bounce_mapping_and_settle():
    assert bounce_to_zeta(0) == 1.0
    assert bounce_to_zeta(0.5) == pytest.approx(0.5)
    assert bounce_to_zeta(-0.5) == pytest.approx(1.5)
    assert bounce_to_zeta(0.99) >= 0.05
    for bounce in (-0.8, -0.3, 0, 0.3, 0.7):
        frames = spring_settle_frames(
            {"duration_ms": 600, "bounce": bounce}, 24)
        assert frames == pytest.approx(0.6 * 24, abs=1)
    # negative bounce never overshoots
    spec = {"duration_ms": 600, "bounce": -0.5}
    assert max(spring_response(spec, t / 100) for t in range(101)) <= 1.001
    assert spring_response(spec, 0) == 0
    assert spring_response(spec, 2) == pytest.approx(1, abs=0.01)
    stiff = duration_spring(0.6, 0.3)
    assert stiff["stiffness"] > 0 and stiff["mass"] == 1
    zeta, omega0, rest = spring_params({"stiffness": 100, "damping": 10})
    assert zeta == pytest.approx(0.5) and omega0 == pytest.approx(10)
    assert spring_settle_frames("standard") > 0
    with pytest.raises(ValueError):
        spring_params({"stiffness": -5, "damping": 10})


def test_inertia_stagger_clock_intensity():
    card = inertia_spec(120, min_value=0, max_value=500)
    assert card["power"] == 0.8 and card["time_constant_ms"] == 325
    assert card["amplitude"] == pytest.approx(96)
    start = stagger_spec(60, 4)
    assert start["delays_ms"] == [0, 60, 120, 180]
    center = stagger_spec(60, 3, from_="center")
    assert center["delays_ms"] == [60, 0, 120]
    end = stagger_spec(60, 3, from_="end")
    assert end["delays_ms"] == [120, 60, 0]
    grid = stagger_spec(60, 4, from_="grid",
                        distances=[10, 40, 20, 90])
    assert grid["delays_ms"] == [0, 120, 60, 180]
    delayed = stagger_spec(60, 2, delay_children_ms=100)
    assert delayed["delays_ms"] == [100, 160]
    assert classify_motion_clock({"spring": {"stiffness": 100,
                                             "damping": 10}}) == "continuous"
    assert classify_motion_clock({"duration_ms": 300}) == "discrete"
    assert intensity_value("exploded-gap", 0) == 12
    assert intensity_value("exploded-gap", 0.5) == 28
    assert intensity_value("exploded-gap", 1) == 40
    assert intensity_value("exploded-gap", 0.25) == 20
    assert intensity_value("afterglow-ms", 0.5) == 520


def test_lint_motion_v25_rules():
    overrun = lint_motion({"spring": {"stiffness": 100, "damping": 5},
                           "shot_seconds": 0.5})
    assert "motion.spring-overrun" in [f["rule"] for f in overrun]
    rest = lint_motion({"rest": {"rest_delta": 0, "rest_speed": 0.01}})
    assert "motion.rest-params" in [f["rule"] for f in rest]
    bad_stagger = stagger_spec(60, 3, from_="grid",
                               distances=[10, 50, 30])
    bad_stagger["delays_ms"] = [120, 0, 60]
    findings = lint_motion({"stagger": bad_stagger})
    assert "motion.stagger-distance" in [f["rule"] for f in findings]
    mismatch = lint_motion({"clock": "continuous", "duration_ms": 300})
    assert "motion.clock-mismatch" in [f["rule"] for f in mismatch]
    gsap = lint_motion({"easing": "power3.out"})
    assert gsap == []


def test_generated_motion_specs_stay_lint_clean():
    for personality in PERSONALITIES:
        for beat in ("Hook", "Button", "Proof", ""):
            spec = shot_motion_spec(personality, beat)
            assert lint_motion(spec) == [], (personality, beat)
            assert spec["clock"] == "discrete"
            assert "spring" in spec and "rest" in spec


# ---------------------------------------------------------------- timeline

def test_frame_windows():
    win = frame_window(2.5, 24)
    assert win == {"fps": 24, "from_frame": 0, "duration_frames": 60,
                   "seconds": 2.5}
    board = make_storyboard("a girl applies blush", 15, 3, "short")
    windows = shot_windows(board, 24)
    assert len(windows) == 3
    cursor = 0
    for w in windows:
        assert w["from_frame"] == cursor
        cursor += w["duration_frames"]
    # chained windows tile exactly; the total may drift at most
    # one frame per shot from round(total_seconds * fps)
    assert abs(cursor - frame_window(15, 24)["duration_frames"]) <= 3


def test_beat_windows():
    ok = validate_beat_windows(
        [{"from_frame": 0, "duration_frames": 24},
         {"from_frame": 24, "duration_frames": 24}], 48)
    assert ok == []
    gap = validate_beat_windows(
        [{"from_frame": 0, "duration_frames": 10},
         {"from_frame": 20, "duration_frames": 10}], 48)
    assert [f["rule"] for f in gap] == ["timeline.beat-gap"]
    assert gap[0]["level"] == "info"
    bad = validate_beat_windows(
        [{"from_frame": 0, "duration_frames": 30},
         {"from_frame": 20, "duration_frames": 30}], 48)
    rules = [f["rule"] for f in bad]
    assert "timeline.beat-overlap" in rules
    assert "timeline.beat-overflow" in rules


def test_interpolate_modes():
    base = interpolate_spec("opacity", [0, 10], [0, 100], "linear")
    assert evaluate_interpolate(base, 5) == pytest.approx(50)
    assert evaluate_interpolate(base, -5) == 0          # clamp
    assert evaluate_interpolate(base, 15) == 100
    extend = interpolate_spec("opacity", [0, 10], [0, 100], "linear",
                              "extend")
    assert evaluate_interpolate(extend, 15) == pytest.approx(150)
    wrap = interpolate_spec("opacity", [0, 10], [0, 100], "linear",
                            "wrap")
    assert evaluate_interpolate(wrap, 12) == pytest.approx(20)
    identity = interpolate_spec("opacity", [0, 10], [0, 100], "linear",
                                "identity")
    assert evaluate_interpolate(identity, 15) == 15
    eased = interpolate_spec("opacity", [0, 10], [0, 100], "ease-out")
    assert evaluate_interpolate(eased, 5) > 50
    multi = interpolate_spec("x", [0, 10, 20], [0, 100, 50], "linear")
    assert evaluate_interpolate(multi, 15) == pytest.approx(75)
    broken = {"property": "x", "input": [10, 0], "output": [0, 1],
              "easing": "nope", "extrapolate": "sideways"}
    rules = [f["rule"] for f in validate_interpolate(broken)]
    assert rules.count("timeline.interpolate") >= 3
    with pytest.raises(ValueError):
        interpolate_spec("x", [10, 0], [0, 1])


def test_channel_keys():
    keys = [{"t": 0, "yaw": 0, "zoom": 1, "apart": 0},
            {"t": 2, "yaw": 90, "zoom": 5, "ease": "ease-in-out"},
            {"t": 2.24, "yaw": 100, "zoom": 6, "whip": True,
             "ease": "whip"},
            {"t": 4, "yaw": 180, "zoom": 1, "apart": 1}]
    assert validate_channel_keys(keys, 4.0) == []
    # zoom interpolates in log space: midpoint is geometric mean
    assert channel_value_at(keys, "zoom", 1.0) == pytest.approx(5 ** 0.5, rel=0.05)
    rescaled = rescale_channel_keys(keys, 6.0)
    whip = [k for k in rescaled if k.get("whip")][0]
    prev = rescaled[rescaled.index(whip) - 1]
    assert whip["t"] - prev["t"] == pytest.approx(0.24, abs=1e-6)
    assert rescaled[-1]["t"] == pytest.approx(6.0)
    no_t0 = validate_channel_keys([{"t": 1, "yaw": 0}], 4.0)
    assert "timeline.channel-keys" in [f["rule"] for f in no_t0]
    incomplete = validate_channel_keys(
        [{"t": 0, "yaw": 0}, {"t": 2, "zoom": 3}], 4.0)
    assert "timeline.channel-t0" in [f["rule"] for f in incomplete]
    bad_apart = validate_channel_keys(
        [{"t": 0, "apart": 1.5}], 4.0)
    assert "timeline.channel-keys" in [f["rule"] for f in bad_apart]


# ---------------------------------------------------------------- physics

def test_physics_spec_bands():
    spec = physics_spec("moon", 0.7, 0.1, 0.1)
    assert spec["gravity_scale"] == 0.16
    assert spec["restitution_band"] == "basketball"
    assert spec["friction_band"] == "ice"
    assert physics_spec(1, 0.2, 0.5)["restitution_band"] == "wood / flesh"
    assert physics_spec("space", 0.05, 1.5)["friction_band"] == "rubber lock"
    text = physics_prompt_text(spec)
    assert "gravity x0.16 (moon)" in text
    assert "settles through its contacts" in text
    with pytest.raises(ValueError):
        physics_spec("pluto", 0.2, 0.5)
    with pytest.raises(ValueError):
        physics_spec("earth", 1.5, 0.5)
    block = realism_block("a ball bounces down stairs", "live",
                          physics=spec)
    assert "Physics: gravity x0.16" in block
    plain = realism_block("a ball bounces down stairs", "live")
    assert "Physics:" not in plain


def test_prop_body_types():
    assert body_type_for_state({"holder": "girl"}) == "kinematic"
    assert body_type_for_state({"holder": None}) == "dynamic"
    assert body_type_for_state({"holder": "girl"}, fixed=True) == "fixed"
    board = {"shots": [
        {"shot": 1,
         "start_prop_state": {"prop": "vase", "position": "table",
                              "holder": None, "body_type": "fixed"},
         "end_prop_state": {"prop": "vase", "position": "floor",
                            "holder": None, "body_type": "fixed"}},
        {"shot": 2,
         "start_prop_state": {"prop": "cup", "position": "hand",
                              "holder": "girl", "body_type": "kinematic"},
         "end_prop_state": {"prop": "cup", "position": "air",
                            "holder": None, "body_type": "kinematic"}}]}
    findings = lint_prop_physics(board)
    rules = {(f["rule"], f["level"]) for f in findings}
    assert ("physics.fixed-moved", "error") in rules
    assert ("physics.kinematic-hover", "warning") in rules
    annotated = annotate_prop_bodies(
        {"shots": [{"start_prop_state": {"holder": "girl"},
                    "end_prop_state": {"holder": None}}]})
    shot = annotated["shots"][0]
    assert shot["start_prop_state"]["body_type"] == "kinematic"
    assert shot["end_prop_state"]["body_type"] == "dynamic"
    assert lint_prop_physics(annotated) == []
    generated = make_storyboard("a girl applies blush at a vanity",
                                15, 3, "short")
    assert lint_prop_physics(generated) == []


# ---------------------------------------------------------------- techniques

def test_technique_cards_registered():
    cards = list_techniques()
    ids = {c["id"] for c in cards}
    assert ids == {"product-reveal", "exploded-view",
                   "isometric-section", "concept-mapping",
                   "shared-element-match"}
    reveal = get_technique("product-reveal")
    assert reveal["rhythm_lint"]["whip_s"] == [0.15, 0.35]
    assert len(reveal["beats"]) == 10
    iso = get_technique("isometric-section")
    assert iso["camera"]["azimuth_deg"] == 45
    assert iso["camera"]["k"] == 0.5
    assert iso["shading"]["shades"] == 4


def test_product_reveal_plan():
    plan = product_reveal_plan(10)
    assert plan["findings"] == []
    names = [b["name"] for b in plan["beats"]]
    assert names[0] == "tumble-in" and names[-1] == "reassemble-hero"
    whip = next(b for b in plan["beats"] if b["name"] == "whip-to-macro")
    assert whip["seconds"] == 0.24
    total = sum(w["duration_frames"] for w in plan["beat_windows"])
    assert total == frame_window(10, 24)["duration_frames"]
    short = product_reveal_plan(6)
    assert next(b for b in short["beats"]
                if b["name"] == "whip-to-macro")["seconds"] == 0.24
    rhythm = lint_product_reveal({"whip_s": 0.6, "hold_s": 0.8})
    assert [f["rule"] for f in rhythm] == ["technique.reveal-rhythm"]
    order = lint_product_reveal(
        {"beats": ["reassemble-hero", "tumble-in", "whip-to-macro"]})
    assert "technique.reveal-order" in [f["rule"] for f in order]
    assert lint_technique({"technique": "product-reveal",
                           "whip_s": 0.24, "hold_s": 0.8,
                           "explode_s": 0.4}) == []


def test_exploded_spec():
    spec = exploded_spec([{"name": "core", "depth": 0},
                          {"name": "shell", "depth": 2},
                          {"name": "screw", "depth": 3}], 0.6)
    assert spec["order"] == ["screw", "shell", "core"]
    travels = [p["travel"] for p in spec["parts"]]
    assert travels == sorted(travels, reverse=True)
    assert lint_exploded(spec) == []
    with pytest.raises(ValueError):
        exploded_spec([{"name": "a", "depth": 0}], 1.5)
    bad = {"apart": 1.5, "parts": [{"name": "a", "depth": 0,
                                    "travel": 1.5}]}
    assert "technique.exploded-apart" in [f["rule"]
                                          for f in lint_exploded(bad)]


# ---------------------------------------------------------------- qc

def test_spec_completeness_and_readings():
    board = make_storyboard("a girl applies blush at a vanity",
                            15, 3, "short")
    report = spec_completeness(board)
    assert report["coverage"] == 1.0
    assert lint_spec_completeness(board) == []
    thin = {"shots": [{"shot": 1, "visual_prompt": "TBD placeholder"}]}
    findings = lint_spec_completeness(thin)
    assert findings and findings[0]["rule"] == "qc.spec-coverage"
    mismatch = {"shots": [{
        "shot": 1, "visual_prompt": "the counter reads 42 on screen",
        "readings": {"counter": 24}}]}
    assert [f["rule"] for f in lint_readings(mismatch)] == [
        "qc.reading-mismatch"]
    cut = {"shots": [{
        "shot": 1, "visual_prompt": "cut at 60% on the hand lift",
        "cut_point": {"progress_pct": 50}}]}
    assert [f["rule"] for f in lint_readings(cut)] == [
        "qc.reading-mismatch"]
    checklist = build_qc_checklist(board)
    assert checklist["spec_warnings"] == []
    assert checklist["structural_problems"] == []


def test_sampling_plan_cut_pairs():
    board = make_storyboard("a girl applies blush at a vanity",
                            15, 3, "short")
    plan = review_sampling_plan(board)
    whys = [f["why"] for f in plan["frames"]]
    assert any("cut-1f" in w for w in whys)
    assert any("cut+1f" in w for w in whys)
    assert any("t=0" in w or "first frame" in w for w in whys)
    assert plan["fps"] == 24
    capped = review_sampling_plan(board, max_frames=6)
    capped_whys = [f["why"] for f in capped["frames"]]
    assert any("cut-1f" in w for w in capped_whys)
    assert any("first frame" in w for w in capped_whys)
    assert len(capped["frames"]) == 6


# ---------------------------------------------------------------- lottie

def test_lottie_export_and_validate():
    doc = demo_lottie("playful")
    assert validate_lottie(doc) == []
    assert doc["fr"] == 30 and doc["op"] == 90
    assert len(doc["layers"]) == 3
    # spec order is back-to-front; Lottie renders top-first
    assert doc["layers"][0]["nm"] == "dot"
    card = next(l for l in doc["layers"] if l["nm"] == "card")
    scale_kfs = card["ks"]["s"]["k"]
    assert len(scale_kfs) >= 3
    assert scale_kfs[0]["s"][0] == 80
    pos_kfs = card["ks"]["p"]["k"]
    assert "o" in pos_kfs[0] and "i" in pos_kfs[1]
    broken = {"v": "5.7.4", "fr": 0, "ip": 0, "op": 0, "w": 10,
              "h": 10, "layers": [{"ty": 9, "ks": {}}]}
    rules = [f["rule"] for f in validate_lottie(broken)]
    assert "lottie.comp" in rules and "lottie.layer" in rules
    spec = {"fps": 24, "width": 800, "height": 800,
            "duration_frames": 48,
            "layers": [{"name": "rig", "type": "null",
                        "keyframes": {"rotation": [[0, 0], [48, 90]]}}]}
    doc2 = build_lottie(spec)
    assert doc2["layers"][0]["ty"] == 3
    assert validate_lottie(doc2) == []
    with pytest.raises(ValueError):
        build_lottie({"layers": [{"name": "x", "type": "text"}]})


# ---------------------------------------------------------------- wiring

def test_cli_camera_and_lottie(capsys, tmp_path):
    from promptforge.cli import main
    assert main(["camera", "table"]) == 0
    assert "85mm" in capsys.readouterr().out
    assert main(["camera", "spec", "--focal", "50",
                 "--dolly", "3,1.5"]) == 0
    out = capsys.readouterr().out
    assert "dollies in" in out
    spec_file = tmp_path / "cam.json"
    spec_file.write_text(json.dumps(
        {"move": "slow_push", "focal_mm": 35}), encoding="utf-8")
    assert main(["camera", "lint", str(spec_file)]) == 1
    assert "push-undeclared" in capsys.readouterr().out
    lottie_file = tmp_path / "demo.json"
    assert main(["lottie", "--out", str(lottie_file)]) == 0
    capsys.readouterr()
    doc = json.loads(lottie_file.read_text(encoding="utf-8"))
    assert validate_lottie(doc) == []
    assert main(["lottie", "--check", str(lottie_file)]) == 0
    assert "OK" in capsys.readouterr().out


def test_mcp_v25_tools():
    from promptforge.mcp_server import TOOLS, handle
    names = [t["name"] for t in TOOLS]
    assert "camera_spec" in names and "lottie_export" in names

    def call(name, args):
        resp = handle({"method": "tools/call", "id": 1,
                       "params": {"name": name, "arguments": args}})
        return resp["result"]["content"][0]["text"]

    cam = json.loads(call("camera_spec",
                          {"focal_mm": 85, "tilt_deg": 85}))
    assert cam["spec"]["fov_deg"] == 16.1
    assert "camera.tilt-pole" in [f["rule"] for f in cam["findings"]]
    lot = json.loads(call("lottie_export", {"personality": "premium"}))
    assert validate_lottie(lot) == []
    check = json.loads(call("lottie_export", {"lottie": {"v": "5"}}))
    assert check["ok"] is False
    spring = json.loads(call("motion_spec",
                             {"spring": {"duration_ms": 600,
                                         "bounce": -0.5}}))
    assert spring["spring"]["settle_frames"] == 15
    realism = json.loads(call("realism_check",
                              {"idea": "a ball bounces",
                               "gravity": "moon"}))
    assert realism["physics"]["gravity_scale"] == 0.16
    assert "Physics: gravity x0.16" in realism["block"]
