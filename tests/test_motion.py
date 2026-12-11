"""Motion catalog layer (v2.0): catalog shape, matching, look
consistency, fallback flagging, validation blocking, dry-run
integration and CLI wiring."""
import copy
import json

import pytest

from promptforge.core import make_storyboard
from promptforge.dryrun import dry_run
from promptforge.motion import (CATEGORIES, FALLBACKS, LOOKS,
                                MATCH_FLOOR, TEMPLATES, choose_look,
                                list_looks, list_templates,
                                match_motion, validate_motion_match)


def _tech_board():
    return make_storyboard(
        "a free local tool turns one line into a storyboard "
        "in seconds", total_seconds=30, shots=5, genre="tech")


# --- catalog shape -------------------------------------------------

def test_catalog_covers_six_categories_with_fallbacks():
    cats = {t["category"] for t in TEMPLATES.values()}
    assert cats == set(CATEGORIES)
    for cat in CATEGORIES:
        assert FALLBACKS[cat] in TEMPLATES
        assert TEMPLATES[FALLBACKS[cat]]["fallback"] is True
    assert len(TEMPLATES) >= 18


def test_looks_at_least_six_with_palettes():
    assert len(LOOKS) >= 6
    assert "ember-dark" in LOOKS
    for look in LOOKS.values():
        for key in ("bg", "fg", "accent"):
            assert look["palette"][key]
        assert look["typography"]["voice"]
        assert look["motion_feel"]["easing"]


def test_every_template_declares_production_contract():
    for t in TEMPLATES.values():
        assert t["required_fields"], t["id"]
        assert t["beats"], t["id"]
        assert t["keywords"], t["id"]
        low, high = t["duration_range"]
        assert 0 < low <= high
        assert t["motion"]["entrance"] and t["motion"]["exit"]


def test_list_helpers_filter_and_sort():
    assert [t["id"] for t in list_templates("hook-title")] == \
        sorted(t["id"] for t in list_templates("hook-title"))
    assert all(t["category"] == "data-chart"
               for t in list_templates("data-chart"))
    assert [lk["id"] for lk in list_looks()] == sorted(LOOKS)


# --- matching ------------------------------------------------------

def test_match_covers_every_shot_with_one_look():
    board = _tech_board()
    table = match_motion(board)
    assert table["summary"]["shots"] == len(board["shots"])
    assert {m["shot"] for m in table["matches"]} == \
        {s["index"] for s in board["shots"]}
    assert {m["look"] for m in table["matches"]} == {table["look"]}
    for m in table["matches"]:
        assert m["template_id"] in TEMPLATES
        assert m["reason"]
        assert m["required_fields"] == \
            TEMPLATES[m["template_id"]]["required_fields"]


def test_first_shot_lands_hook_last_shot_lands_cta():
    table = match_motion(_tech_board())
    assert table["matches"][0]["category"] == "hook-title"
    assert table["matches"][-1]["category"] == "end-cta"


def test_genre_affinity_picks_look_and_pin_overrides():
    look, reason = choose_look({"genre": "history"})
    assert look == "paper-ink"
    assert "history" in reason
    pinned, _ = choose_look({"genre": "history"}, "neon-grid")
    assert pinned == "neon-grid"
    table = match_motion(_tech_board(), look="clean-light")
    assert {m["look"] for m in table["matches"]} == {"clean-light"}


def test_no_genre_affinity_keeps_house_default_look():
    look, reason = choose_look({"genre": "asmr"})
    # asmr has an affinity (sunset-pop); a genre no look claims
    # must land on ember-dark, not the alphabetically first look.
    assert look == "sunset-pop"
    look, reason = choose_look({})
    assert look == "ember-dark"
    assert "house default" in reason
    look, _ = choose_look({"genre": "not-a-genre"})
    assert look == "ember-dark"


def test_unknown_look_and_empty_board_raise():
    with pytest.raises(ValueError):
        match_motion(_tech_board(), look="no-such-look")
    with pytest.raises(ValueError):
        match_motion({"shots": []})
    with pytest.raises(ValueError):
        match_motion("not a board")


def test_match_is_deterministic_and_does_not_mutate_board():
    board = _tech_board()
    before = copy.deepcopy(board)
    first = match_motion(board)
    second = match_motion(board)
    assert first == second
    assert board == before


def test_unmatchable_shot_gets_flagged_fallback():
    board = {
        "genre": "horror",
        "shots": [
            {"index": 1, "beat": "Reaction", "seconds": 42,
             "visual_prompt": "mist over a still lake at dawn",
             "voiceover_en": "", "note": ""},
            {"index": 2, "beat": "Reaction", "seconds": 42,
             "visual_prompt": "a corridor of closed doors",
             "voiceover_en": "", "note": ""},
            {"index": 3, "beat": "Reaction", "seconds": 42,
             "visual_prompt": "footprints ending mid-room",
             "voiceover_en": "", "note": ""},
        ],
    }
    table = match_motion(board)
    mid = table["matches"][1]
    assert mid["fallback"] is True
    assert mid["score"] < MATCH_FLOOR
    assert "fallback" in mid["reason"]
    assert mid["template_id"] == FALLBACKS[mid["category"]]
    assert table["summary"]["fallbacks"] >= 1
    # Fallback matches still validate clean.
    assert validate_motion_match(table, board) == []


def test_chinese_keywords_match():
    board = {
        "genre": "tech",
        "shots": [
            {"index": 1, "beat": "Hook", "seconds": 3,
             "visual_prompt": "免费工具一句话出分镜",
             "voiceover_en": "", "note": ""},
            {"index": 2, "beat": "Button", "seconds": 3,
             "visual_prompt": "点关注收藏链接",
             "voiceover_en": "", "note": ""},
        ],
    }
    table = match_motion(board)
    assert table["matches"][0]["template_id"] == "hook-promise-line"
    assert table["matches"][0]["fallback"] is False
    assert table["matches"][-1]["category"] == "end-cta"


def test_look_incompatible_template_is_penalized():
    # hook-big-number does not support paper-ink; with paper-ink
    # pinned, the hook slot must not silently take it.
    table = match_motion(_tech_board(), look="paper-ink")
    for m in table["matches"]:
        template = TEMPLATES[m["template_id"]]
        assert template["looks"] == "all" or \
            "paper-ink" in template["looks"] or m["fallback"]
    assert validate_motion_match(table, _tech_board()) == []


# --- validation ----------------------------------------------------

def test_validate_clean_table_passes():
    board = _tech_board()
    assert validate_motion_match(match_motion(board), board) == []


def test_validate_unknown_template_blocks():
    board = _tech_board()
    table = match_motion(board)
    table["matches"][0]["template_id"] = "no-such-template"
    findings = validate_motion_match(table, board)
    assert any(f["rule"] == "motion.template"
               and f["level"] == "error" for f in findings)


def test_validate_look_drift_blocks():
    board = _tech_board()
    table = match_motion(board)
    other = next(k for k in LOOKS if k != table["look"])
    table["matches"][1]["look"] = other
    findings = validate_motion_match(table, board)
    assert any(f["rule"] == "motion.look"
               and "drift" in f["msg"] for f in findings)


def test_validate_missing_required_fields_blocks():
    board = _tech_board()
    table = match_motion(board)
    table["matches"][0]["required_fields"] = []
    findings = validate_motion_match(table, board)
    assert any(f["rule"] == "motion.required" for f in findings)
    table = match_motion(board)
    table["matches"][0]["reason"] = ""
    findings = validate_motion_match(table, board)
    assert any(f["rule"] == "motion.required" for f in findings)


def test_validate_coverage_gaps_block():
    board = _tech_board()
    table = match_motion(board)
    table["matches"] = table["matches"][:-1]
    findings = validate_motion_match(table, board)
    assert any(f["rule"] == "motion.coverage" for f in findings)
    table = match_motion(board)
    table["matches"].append(dict(table["matches"][0]))
    findings = validate_motion_match(table, board)
    assert any(f["rule"] == "motion.coverage" for f in findings)


def test_validate_bad_shape_blocks():
    assert validate_motion_match("nope")[0]["rule"] == "motion.shape"
    assert validate_motion_match({"matches": []})[0]["rule"] == \
        "motion.shape"


# --- dry-run integration -------------------------------------------

def test_dry_run_motion_group_blocks_on_error():
    board = _tech_board()
    table = match_motion(board)
    table["matches"][0]["template_id"] = "ghost-template"
    report = dry_run(board=board, motion=table)
    assert report["ok"] is False
    assert any(f["rule"] == "motion.template"
               for f in report["findings"])


def test_dry_run_motion_group_clean_table_adds_no_errors():
    board = _tech_board()
    report = dry_run(board=board, motion=match_motion(board))
    assert not [f for f in report["findings"]
                if f["rule"].startswith("motion.")]


# --- CLI -----------------------------------------------------------

def test_cli_motion_match_list_looks(tmp_path, capsys):
    from promptforge.cli import main

    board_path = tmp_path / "board.json"
    board_path.write_text(
        json.dumps(_tech_board(), ensure_ascii=False),
        encoding="utf-8")
    out_path = tmp_path / "motion.json"
    assert main(["motion", "match", str(board_path),
                 "--out", str(out_path)]) == 0
    printed = capsys.readouterr().out
    assert "motion match: look=" in printed
    table = json.loads(out_path.read_text(encoding="utf-8"))
    assert table["summary"]["shots"] == 5

    assert main(["motion", "list", "--category", "data-chart"]) == 0
    assert "chart-bar-race" in capsys.readouterr().out
    assert main(["motion", "looks"]) == 0
    assert "ember-dark" in capsys.readouterr().out


def test_cli_motion_match_unknown_look_exits_2(tmp_path):
    from promptforge.cli import main

    board_path = tmp_path / "board.json"
    board_path.write_text(
        json.dumps(_tech_board(), ensure_ascii=False),
        encoding="utf-8")
    assert main(["motion", "match", str(board_path),
                 "--look", "nope"]) == 2


def test_cli_dry_run_motion_flag(tmp_path, capsys):
    from promptforge.cli import main

    board = _tech_board()
    board_path = tmp_path / "board.json"
    board_path.write_text(json.dumps(board, ensure_ascii=False),
                          encoding="utf-8")
    table = match_motion(board)
    table["matches"][0]["template_id"] = "ghost-template"
    motion_path = tmp_path / "motion.json"
    motion_path.write_text(json.dumps(table, ensure_ascii=False),
                           encoding="utf-8")
    code = main(["dry-run", str(board_path), "--motion",
                 str(motion_path), "--format", "json"])
    assert code == 1
    report = json.loads(capsys.readouterr().out)
    assert any(f["rule"] == "motion.template"
               for f in report["findings"])


# ------------------------------------------------------------------
# Motion design layer (v2.1): quantified timing tables, Disney
# lint, personality application, prompt/lint/vividness wiring.
# ------------------------------------------------------------------

from promptforge.motion import (  # noqa: E402
    DIRECTION_RULES, EASINGS, EMOTIONS, GENRE_PERSONALITY,
    OVERSHOOT_BUDGETS_PCT, PERSONALITIES, SPRINGS, STAGGER_TOTAL_MAX_MS,
    apply_personality, easing, emotion_motion, lint_motion,
    motion_prompt_text, motion_text_warnings, personality,
    personality_for_genre, shot_motion_spec, spring)


def test_personality_table_exact_values():
    assert PERSONALITIES["playful"]["duration_ms"] == (150, 300)
    assert PERSONALITIES["playful"]["easing"] == "ease-out-back"
    assert PERSONALITIES["playful"]["overshoot_pct"] == (10, 20)
    assert PERSONALITIES["premium"]["duration_ms"] == (350, 600)
    assert PERSONALITIES["premium"]["overshoot_pct"] == (0, 0)
    assert PERSONALITIES["corporate"]["duration_ms"] == (200, 400)
    assert PERSONALITIES["corporate"]["easing"] == "md3-standard"
    assert PERSONALITIES["energetic"]["duration_ms"] == (100, 250)
    assert PERSONALITIES["energetic"]["overshoot_pct"] == (15, 30)


def test_easing_and_spring_tables_exact_values():
    assert easing("md3-standard")["bezier"] == (0.2, 0, 0, 1)
    assert easing("md3-emphasized")["bezier"] == (0.05, 0.7, 0.1, 1)
    assert easing("bounce-settle")["bezier"] == (0.175, 0.885, 0.32, 1.275)
    assert easing("elastic-snap")["bezier"] == (0.68, -0.55, 0.265, 1.55)
    assert easing("remotion-standard")["bezier"] == (0.16, 1, 0.3, 1)
    assert spring("apple")["stiffness"] == (300, 300)
    assert spring("apple")["damping"] == (20, 20)
    assert spring("remotion-no-bounce")["damping"] == (200, 200)
    assert DIRECTION_RULES["enter"] == "ease-out"
    assert DIRECTION_RULES["exit"] == "ease-in"
    assert DIRECTION_RULES["linear_allowed"] == (
        "rotation", "progress", "timer")


def test_design_api_rejects_unknown_names():
    for fn, bad in ((personality, "wild"), (easing, "wobbly"),
                    (spring, "loose"), (emotion_motion, "meh")):
        try:
            fn(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"{fn.__name__}({bad!r}) did not raise")


def test_emotion_motion_map():
    joy = emotion_motion("joy")
    assert joy["easing"] == "ease-out-back"
    assert joy["duration_ms"] == (200, 400)
    assert emotion_motion("calm")["easing"] == "sine"
    assert emotion_motion("urgency")["duration_ms"] == (100, 200)
    assert set(EMOTIONS) == {"joy", "calm", "urgency", "sadness",
                             "surprise", "elegance", "playfulness"}


def test_genre_personality_covers_every_genre():
    from promptforge.core import GENRES

    assert set(GENRE_PERSONALITY) == set(GENRES)
    assert personality_for_genre("comedy") == "playful"
    assert personality_for_genre("product") == "premium"
    assert personality_for_genre("history") == "corporate"
    assert personality_for_genre("gaming") == "energetic"
    assert personality_for_genre("unknown") == "corporate"


def test_generated_specs_lint_clean_for_all_personalities():
    for name in PERSONALITIES:
        for beat in ("Hook", "Setup", "Payoff", "Button", ""):
            spec = shot_motion_spec(name, beat)
            assert lint_motion(spec) == [], (name, beat, lint_motion(spec))


def test_lint_motion_rules_fire():
    rules = [f["rule"] for f in lint_motion(
        {"easing": "linear", "spatial": True})]
    assert rules == ["motion.linear-spatial"]
    # linear stays legal for rotation/progress/timers
    assert lint_motion({"easing": "linear", "spatial": False}) == []
    rules = [f["rule"] for f in lint_motion(
        {"easing": "md3-standard", "stagger_ms": [200, 200, 200]})]
    assert rules == ["motion.stagger-budget"]
    assert STAGGER_TOTAL_MAX_MS == 500
    rules = [f["rule"] for f in lint_motion(
        {"overshoot_pct": 40, "overshoot_context": "error"})]
    assert rules == ["motion.overshoot-budget"]
    assert OVERSHOOT_BUDGETS_PCT["error"] == (0, 0)
    rules = [f["rule"] for f in lint_motion(
        {"secondary_motion": {"ratio_pct": 80, "delay_ms": 300}})]
    assert rules == ["motion.secondary", "motion.secondary"]
    rules = [f["rule"] for f in lint_motion(
        {"anticipation": {"ms": 500, "ratio_pct": 60}})]
    assert rules == ["motion.anticipation", "motion.anticipation"]
    rules = [f["rule"] for f in lint_motion(
        {"follow_through_delay_ms": 400})]
    assert rules == ["motion.follow-through"]
    rules = [f["rule"] for f in lint_motion(
        {"travel_fraction": 0.6})]
    assert rules == ["motion.third-rule"]
    assert lint_motion({"travel_fraction": 0.6,
                        "keyframes": True}) == []
    rules = [f["rule"] for f in lint_motion(
        {"enter_ms": 200, "exit_ms": 300})]
    assert rules == ["motion.exit-ratio"]
    assert lint_motion({"enter_ms": 200, "exit_ms": 140}) == []


def test_apply_personality_stamps_specs_and_prompt():
    board = make_storyboard("a cat learns to skateboard",
                            total_seconds=20, shots=3, genre="comedy")
    updated = apply_personality(board, "energetic")
    assert updated["motion_personality"]["name"] == "energetic"
    for shot in updated["shots"]:
        spec = shot["motion_design"]
        assert spec["personality"] == "energetic"
        assert spec["easing"] == "ease-out-expo"
        assert "Motion design: energetic personality" in \
            shot["visual_prompt"]
        assert "ease-out-expo" in shot["visual_prompt"]
    # idempotent: applying again does not double the sentence
    again = apply_personality(updated, "energetic")
    for shot in again["shots"]:
        assert shot["visual_prompt"].count("Motion design:") == 1
    # input board not mutated into the new personality
    assert board["motion_personality"]["name"] == "playful"


def test_storyboard_carries_motion_design_by_genre():
    board = make_storyboard("a perfume bottle turns on marble",
                            total_seconds=15, shots=3, genre="product")
    assert board["motion_personality"]["name"] == "premium"
    assert board["motion_personality"]["overshoot_pct"] == [0, 0]
    for shot in board["shots"]:
        assert shot["motion_design"]["easing"] == "gentle-float"
        assert "0% overshoot" in shot["visual_prompt"]
        assert lint_motion(shot["motion_design"]) == []


def test_continuation_inherits_motion_personality():
    from promptforge.core import make_continuation

    board = make_storyboard("a cat learns to skateboard",
                            total_seconds=20, shots=3, genre="comedy")
    cont = make_continuation(board, "the cat enters a race",
                             total_seconds=15, shots=3)
    assert cont["motion_personality"]["name"] == "playful"
    assert all(s["motion_design"]["personality"] == "playful"
               for s in cont["shots"])


def test_motion_prompt_text_is_quantified():
    text = motion_prompt_text(shot_motion_spec("playful", "Hook"))
    assert "playful personality" in text
    assert "ease-out-back" in text
    assert "ms" in text and "overshoot" in text
    assert "no linear spatial movement" in text


def test_motion_text_warnings():
    rules = [w["rule"] for w in motion_text_warnings(
        "the camera tracks in a linear motion across the room")]
    assert rules == ["motion.linear-spatial"]
    rules = [w["rule"] for w in motion_text_warnings(
        "a cat runs across the field, camera tracking shot")]
    assert rules == ["motion.timing-missing"]
    assert motion_text_warnings(
        "a cat runs with ease-out entrances and secondary motion "
        "trailing 50–100 ms") == []


def test_lint_prompt_motion_warnings_are_score_neutral():
    from promptforge.cinematic import lint_prompt

    plain = lint_prompt("a cat runs across the field")
    rules = [w["rule"] for w in plain["warnings"]]
    assert "motion.timing-missing" in rules
    timed = lint_prompt(
        "a cat runs across the field, ease-out entrances, "
        "secondary motion trailing 50–100 ms")
    assert "motion.timing-missing" not in [
        w["rule"] for w in timed["warnings"]]
    assert plain["max"] == timed["max"] == 18


def test_vividness_motion_bonus_and_penalty():
    from promptforge.auto import vividness_score

    base_text = ("a woman by the sea at dusk, breathing softly, "
                 "blinking with bright catchlights, hair in "
                 "flowing locks, skin light flush")
    plain = vividness_score(base_text)
    assert plain["score"] > 10
    timed = vividness_score(
        base_text + ", ease-out entrances, anticipation before "
        "each move, follow-through trailing")
    assert timed["motion_bonus"] == 10
    assert timed["score"] > plain["score"]
    linear = vividness_score(
        base_text + ", linear motion at constant speed")
    assert linear["motion_penalty"] == 10
    assert linear["score"] < plain["score"]


def test_cli_motion_design_apply_lint(tmp_path, capsys):
    from promptforge.cli import main

    assert main(["motion", "design"]) == 0
    out = capsys.readouterr().out
    assert "playful" in out and "md3-standard" in out
    assert main(["motion", "design", "--personality", "premium",
                 "--format", "json"]) == 0
    entry = json.loads(capsys.readouterr().out)
    assert entry["overshoot_pct"] == [0, 0]
    assert main(["motion", "design", "--easing", "nope"]) == 2
    capsys.readouterr()

    board = make_storyboard("a cat learns to skateboard",
                            total_seconds=20, shots=3, genre="comedy")
    board_path = tmp_path / "board.json"
    board_path.write_text(json.dumps(board, ensure_ascii=False),
                          encoding="utf-8")
    out_path = tmp_path / "board-motion.json"
    assert main(["motion", "apply", str(board_path),
                 "--personality", "energetic",
                 "--out", str(out_path)]) == 0
    capsys.readouterr()
    updated = json.loads(out_path.read_text(encoding="utf-8"))
    assert updated["motion_personality"]["name"] == "energetic"
    assert main(["motion", "lint", str(out_path)]) == 0
    assert "clean" in capsys.readouterr().out

    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(
        {"easing": "linear", "stagger_ms": 900}), encoding="utf-8")
    assert main(["motion", "lint", str(spec_path)]) == 1
    out = capsys.readouterr().out
    assert "motion.linear-spatial" in out
    assert "motion.stagger-budget" in out


def test_mcp_motion_spec_tool():
    from promptforge.mcp_server import handle

    resp = handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    names = [t["name"] for t in resp["result"]["tools"]]
    assert "motion_spec" in names
    resp = handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                   "params": {"name": "motion_spec",
                              "arguments": {"emotion": "joy",
                                            "spec": {"easing": "linear"}}}})
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert payload["emotion_motion"]["easing"] == "ease-out-back"
    assert payload["findings"][0]["rule"] == "motion.linear-spatial"


# --- v2.3 director rules + style cards (okapi 18-repo round) ----

def test_lint_beat_gap_fires_and_clears():
    rules = [f["rule"] for f in lint_motion({"shot_seconds": 5.0})]
    assert rules == ["motion.beat-gap"]
    finding = lint_motion({"shot_seconds": 5.0})[0]
    assert "cinetic" in finding["message"]
    assert "拆镜" in finding["fix"]
    # at or under the 2.2 s beat cadence: clean
    assert lint_motion({"shot_seconds": 2.2}) == []
    # declared beat markers clear it
    assert lint_motion({"shot_seconds": 5.0,
                        "beat_markers": ["turn", "reveal"]}) == []
    # beat language in the shot text clears it too
    assert lint_motion({"shot_seconds": 5.0,
                        "shot_text": "she runs, then leaps"}) == []
    assert lint_motion({"shot_seconds": 5.0,
                        "shot_text": "她奔跑，随后跃起"}) == []


def test_lint_dead_stop_fires_and_clears():
    for spec in ({"static_hold": True},
                 {"freeze": True},
                 {"hold": "freeze on the logo"},
                 {"hold": "完全静止两秒"},
                 {"motion_note": "dead stop, then cut"}):
        rules = [f["rule"] for f in lint_motion(spec)]
        assert rules == ["motion.dead-stop"], spec
    finding = lint_motion({"static_hold": True})[0]
    assert "cinetic" in finding["message"]
    assert "motionmaxxing" in finding["message"]
    # a living hold is fine — plain "hold" wording stays legal
    assert lint_motion({"hold": "hold the payoff word lit"}) == []
    assert lint_motion({"hold": "slow push-in through the hold"}) == []


def test_lint_transition_carry_fires_and_clears():
    rules = [f["rule"] for f in lint_motion(
        {"transition": "crossfade to next scene"})]
    assert rules == ["motion.transition-carry"]
    finding = lint_motion({"transition": "crossfade"})[0]
    assert "cinetic" in finding["message"]
    # carrier named in the transition text clears it
    assert lint_motion(
        {"transition": "the button becomes the progress bar"}) == []
    assert lint_motion(
        {"transition": "镜头钻进瓷砖，内部即下一镜"}) == []
    # explicit carry flag clears it; no transition declared, no rule
    assert lint_motion({"transition": "match cut",
                        "transition_carry": "the red circle"}) == []
    assert lint_motion({}) == []


def test_v23_style_cards_complete():
    expected = {"line-boil", "isometric-2-5d", "hud-cyber",
                "collage", "grid-bauhaus", "variety-caption"}
    assert expected <= set(LOOKS)
    assert len(LOOKS) == 14  # v2.5 adds isometric-section
    card_fields = {"output_spec", "technique", "creative_seed",
                   "signature", "params", "motif_motion",
                   "signature_transition", "weakness"}
    for look_id in expected:
        card = LOOKS[look_id].get("style_card")
        assert isinstance(card, dict), look_id
        assert card_fields <= set(card), look_id
        for field in card_fields - {"params"}:
            assert isinstance(card[field], str) and card[field].strip()
        assert isinstance(card["params"], dict) and card["params"]
    # the pre-v2.3 house picks are unchanged by the expansion
    assert choose_look({"genre": "tech"})[0] == "ember-dark"
    assert choose_look({"genre": "history"})[0] == "paper-ink"
    assert choose_look({"genre": "asmr"})[0] == "sunset-pop"
