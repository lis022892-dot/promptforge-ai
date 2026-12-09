"""Omni quoted-text lint: quoted words inside action descriptions
can render as literal on-screen text. Warning-level sub-check under
the no-readable-text guardrail — the checklist stays at 18."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.cinematic import (build_cinematic_prompt,
                                   fix_quoted_action_text, lint_prompt,
                                   quoted_action_text_warnings)

RISKY = "She points at the camera when she says 'right now'."


def test_risky_quote_in_action_sentence_warns():
    warnings = quoted_action_text_warnings(RISKY)
    assert len(warnings) == 1, warnings
    w = warnings[0]
    assert w["rule"] == "quoted-action-text"
    assert w["span"] == "right now"
    assert "right now" in w["context"]
    assert "on-screen text" in w["message"]
    assert "'right now'" not in w["fix"]
    assert "right now" in w["fix"]
    assert "no text on screen" in w["fix"]


def test_dialogue_declaration_does_not_warn():
    assert quoted_action_text_warnings(
        'dialogue: "I know it sounds crazy."') == []
    assert quoted_action_text_warnings(
        'Dialogue (lip-sync, natural delivery): '
        '"I know it sounds crazy."') == []
    assert quoted_action_text_warnings('She says: "right now"') == []


def test_no_quotes_no_warnings():
    assert quoted_action_text_warnings(
        "She points at the camera and smiles.") == []


def test_contraction_apostrophe_is_not_a_quoted_span():
    assert quoted_action_text_warnings(
        "She doesn't point at anything today.") == []


def test_long_quote_without_action_cues_does_not_warn():
    text = ('A brass plaque reads "welcome to the annual harvest '
            'festival everyone" above the door.')
    assert quoted_action_text_warnings(text) == []


def test_guillemet_quote_in_action_warns():
    warnings = quoted_action_text_warnings(
        "She turns and mouths «right now» at the lens.")
    assert len(warnings) == 1
    assert warnings[0]["span"] == "right now"


def test_existing_no_text_clause_fix_omits_appending():
    text = RISKY + " No text on screen anywhere."
    warnings = quoted_action_text_warnings(text)
    assert len(warnings) == 1
    assert "'right now'" not in warnings[0]["fix"]
    assert "no text on screen" not in warnings[0]["fix"].lower()


def test_fix_quoted_action_text_leaves_no_risky_quotes():
    fixed = fix_quoted_action_text(RISKY)
    assert "'right now'" not in fixed
    assert "right now" in fixed
    assert fixed.count("no text on screen") == 1
    assert quoted_action_text_warnings(fixed) == []


def test_fix_appends_clause_once_for_multiple_spans():
    text = ("She points at the camera when she says 'right now'. "
            "He turns when she whispers 'over here'.")
    fixed = fix_quoted_action_text(text)
    assert fixed.count("no text on screen") == 1
    assert quoted_action_text_warnings(fixed) == []


def test_fix_without_risky_quotes_returns_text_unchanged():
    text = "She points at the camera and smiles."
    assert fix_quoted_action_text(text) == text


def test_warnings_capped_at_ten():
    text = " ".join(f"She points at marker 'w{i}'." for i in range(12))
    assert len(quoted_action_text_warnings(text)) == 10


def test_lint_prompt_keeps_max_18_and_adds_warnings():
    r = lint_prompt(RISKY)
    assert r["max"] == 18
    assert "warnings" in r
    assert len(r["warnings"]) == 1


def test_full_score_prompt_with_risky_quote_still_scores_18():
    prompt = build_cinematic_prompt("a chef plates a dish",
                                    genre="product", duration=15)
    assert lint_prompt(prompt)["score"] == 18
    r = lint_prompt(prompt + "\n" + RISKY)
    assert r["score"] == 18, r["missing"]
    assert r["max"] == 18
    # v2.0: the Muse-ceiling warning family rides along too
    # (spec honesty / length budget on this long product prompt);
    # the quoted-action-text warning itself must stay exactly one.
    quoted = [w for w in r["warnings"]
              if w["rule"] == "quoted-action-text"]
    assert len(quoted) == 1
    assert quoted[0]["span"] == "right now"
