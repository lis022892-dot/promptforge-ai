"""Camera-move library, seam continuity, model routing, gates (v2.0)."""
import json

import pytest

from promptforge.backends import TASK_TIERS, get_backend, route_model
from promptforge.cameramoves import (CATEGORIES, COMPOSITIONS, EMOTIONS,
                                     LIGHTING, MOVES, get_composition,
                                     get_emotion, get_lighting,
                                     heading_delta, list_moves, move_phrase,
                                     resolve_move, seam_warnings,
                                     suggest_moves)
from promptforge.pipelines import load_pipeline, validate_pipeline
from promptforge.qc import review_sampling_plan
from promptforge.shotcard import build_shot_card, shot_card_to_text


# --- taxonomy integrity -------------------------------------------------

def test_move_library_shape():
    assert len(MOVES) >= 28
    assert len(LIGHTING) == 12
    assert len(EMOTIONS) == 12
    assert len(COMPOSITIONS) == 10
    for move in MOVES.values():
        assert move["category"] in CATEGORIES
        assert move["prompt_en"] and move["prompt_zh"]
        assert move["avoid"] and move["genres"] and move["shot_sizes"]
        assert move["heading_deg"] is None or 0 <= move["heading_deg"] <= 180
        assert move["speed"] in ("still", "slow", "medium", "fast", "ramp")


def test_every_genre_has_moves():
    from promptforge.cinematic import GENRE_PACKS
    for genre in GENRE_PACKS:
        assert list_moves(genre=genre), genre


def test_aliases_resolve_core_beat_names():
    assert resolve_move("dolly-in")["name"] == "slow_push"
    assert resolve_move("dolly-out")["name"] == "slow_pull"
    assert resolve_move("推")["name"] == "slow_push"
    with pytest.raises(ValueError):
        resolve_move("teleport")


def test_emotion_and_taxonomy_accessors():
    assert get_emotion("loneliness")["move_guidance"]
    assert "slow_pull" in get_emotion("loneliness")["move_guidance"]
    assert get_lighting("sweep_light")["suits"]
    assert get_composition("delayed_reveal")["rule"]
    with pytest.raises(ValueError):
        get_emotion("meh")


def test_suggest_moves_emotion_first():
    picks = suggest_moves("romance", "longing", limit=3)
    names = [p["name"] for p in picks]
    assert "half_orbit" in names or "slow_push" in names


# --- seam continuity ----------------------------------------------------

def test_heading_delta():
    assert heading_delta("slow_push", "follow_back") == 0
    assert heading_delta("slow_push", "follow_front") == 180
    assert heading_delta("slow_push", "static") is None
    assert heading_delta("tilt_up", "tilt_down") == 60


def test_seam_reversal_warns():
    warnings = seam_warnings(["slow_push", "follow_front"])
    assert len(warnings) == 1
    assert warnings[0]["severity"] == "reversal"
    assert warnings[0]["delta_deg"] == 180
    assert "occlusion" in warnings[0]["advice"]


def test_seam_break_warns_over_30():
    warnings = seam_warnings(["follow_back", "follow_side"])
    assert len(warnings) == 1
    assert warnings[0]["severity"] == "break"
    assert warnings[0]["delta_deg"] == 90


def test_seam_clean_sequences_pass():
    assert seam_warnings(["slow_push", "follow_back", "slow_push"]) == []
    # static resets inertia
    assert seam_warnings(["slow_push", "static", "slow_pull"]) == []
    # transition devices exempt
    assert seam_warnings(["follow_back", "whip_pan", "follow_front"]) == []
    assert seam_warnings(["slow_push", "occlusion_truck", "slow_pull"]) == []


def test_seam_on_board_dicts():
    board = {"shots": [
        {"index": 1, "camera_move": "dolly-in"},
        {"index": 2, "camera_move": "dolly-out",
         "move_spec": {"move": "dolly-out", "speed": "slow"}},
    ]}
    warnings = seam_warnings(board)
    assert len(warnings) == 1 and warnings[0]["seam"] == "1->2"
    # a dissolve (time passage) resets inertia
    board["shots"][1]["transition_in"] = {"type": "dissolve"}
    assert seam_warnings(board) == []


def test_generated_board_has_no_seam_reversals():
    from promptforge.core import make_storyboard
    board = make_storyboard("a swordsman returns to the old temple at dusk",
                            genre="wuxia")
    warnings = seam_warnings(board)
    assert [w for w in warnings if w["severity"] == "reversal"] == []


# --- shotcard integration ------------------------------------------------

def test_shotcard_with_move_and_composition():
    card = build_shot_card("a dancer lifts her veil and smiles",
                           genre="dance", move="half_orbit",
                           composition="delayed_reveal",
                           lighting_setup="rim_backlight")
    blocking = card["blocking"]
    assert blocking["camera_move"] == "half_orbit"
    assert "arcs 180 degrees" in blocking["move_sentence"]
    assert blocking["composition"] == "delayed_reveal"
    assert "backlight" in card["lights"]["key"]
    text = shot_card_to_text(card)
    assert "Move: half_orbit" in text
    assert "Composition: delayed_reveal" in text


def test_shotcard_emotion_suggests_move():
    card = build_shot_card("a girl waits alone at the station",
                           genre="romance", emotion="loneliness")
    assert card["blocking"]["camera_move"] == "slow_pull"


def test_shotcard_explicit_light_wins_over_setup():
    card = build_shot_card("a watch on a dark table", genre="product",
                           lighting_setup="sweep_light",
                           lights={"key": "my own key"})
    assert card["lights"]["key"] == "my own key"


def test_move_phrase_bilingual():
    assert "pushes in slowly" in move_phrase("slow_push")
    assert "推进" in move_phrase("slow_push", lang="zh")


# --- model routing --------------------------------------------------------

def test_route_model_tiers():
    mech = route_model("mechanical_edit")
    assert mech["backend"] == "llm-fast" and mech["tier"] == "fast"
    write = route_model("writing")
    assert write["backend"] == "llm-strong" and write["tier"] == "strong"
    assert "no token" in mech["cost_basis"] or "token" in mech["cost_basis"]
    with pytest.raises(ValueError):
        route_model("vibes")


def test_llm_backends_registered():
    for name in ("llm-fast", "llm-strong"):
        backend = get_backend(name)
        assert backend.kind == "llm"
        assert backend.capabilities
    assert set(TASK_TIERS.values()) <= {"llm-fast", "llm-strong"}


def test_minimax_h3_backend():
    from promptforge.backends import estimate_cost
    backend = get_backend("minimax-h3")
    assert backend.kind == "video" and backend.cost_unit == "per_second"
    assert "native-audio" in backend.capabilities
    est = estimate_cost("minimax-h3", seconds=10)
    assert est["total_usd"] == 1.3
    assert "rate card" in est["price_basis"]


# --- gates in the pipeline preset -----------------------------------------

def test_ai_short_film_gates():
    pipeline = load_pipeline("ai-short-film")
    assert validate_pipeline(pipeline)["ok"]
    stages = {s["name"]: s for s in pipeline["stages"]}
    assert stages["storyboard"]["gate"].startswith("Gate 0")
    assert stages["publish"]["gate"].startswith("Gate 6")
    all_crit = " ".join(c for s in stages.values()
                        for c in s["success_criteria"])
    assert "must-appear" in all_crit
    assert "full watch with sound" in all_crit
    assert "AI-content declaration" in all_crit
    assert "paid traffic" in all_crit


# --- semantic review sampling ----------------------------------------------

def test_review_sampling_plan():
    board = {"shots": [
        {"index": 1, "start": 0.0, "end": 3.0, "seconds": 3.0,
         "cut_point": {"progress_pct": 40}},
        {"index": 2, "start": 3.0, "end": 8.0, "seconds": 5.0,
         "cut_point": {"progress_pct": 45}, "is_beauty_closeup": True},
    ]}
    plan = review_sampling_plan(board)
    times = [f["time_s"] for f in plan["frames"]]
    assert times == sorted(times)
    assert 1.2 in times  # shot 1 cut point at 40% of 3s
    assert any("beauty" in f["why"] for f in plan["frames"])
    assert plan["questions"] and not plan["capped"]
    capped = review_sampling_plan(board, max_frames=2)
    assert capped["capped"] and len(capped["frames"]) == 2


# --- CLI + MCP surfaces ------------------------------------------------------

def test_cli_moves_seam_exit_codes(capsys):
    from promptforge.cli import main
    assert main(["moves", "seam", "slow_push,follow_front"]) == 1
    out = capsys.readouterr().out
    assert "reversal" in out
    assert main(["moves", "seam", "slow_push,follow_back"]) == 0
    assert main(["moves", "list", "--genre", "wuxia"]) == 0
    assert "half_orbit" in capsys.readouterr().out


def test_mcp_camera_moves():
    from promptforge.mcp_server import handle
    listed = handle({"method": "tools/list", "id": 1})["result"]["tools"]
    assert "camera_moves" in {t["name"] for t in listed}
    resp = handle({"method": "tools/call", "id": 2, "params": {
        "name": "camera_moves",
        "arguments": {"moves": ["slow_push", "follow_front"],
                      "genre": "wuxia", "emotion": "excitement"}}})
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert payload["seam_warnings"][0]["severity"] == "reversal"
    assert payload["suggestions"]
    assert payload["taxonomies"]["emotions"]
