"""The failure→fix case library (docs/failure-cases.md, v0.9) must stay
honest: the scores it quotes are recomputed here against the real
lint/fix/dialect tools, so the doc cannot drift from the code."""
from pathlib import Path

from promptforge.cinematic import lint_prompt
from promptforge.dialects import validate_prompt_text
from promptforge.fixprompt import fix_prompt

DOC = (Path(__file__).resolve().parent.parent
       / "docs" / "failure-cases.md").read_text(encoding="utf-8")

NAIVE = "epic cinematic 4K video of a swordsman"
NO_ASPECT = ("Shot on an IMAX film camera with a Panavision lens, 35mm at f/4. "
             "Mud, scratches and a torn hem on worn boots. 0-3s: the gate opens; 3-8s: handheld, "
             "breath-like float, one slow push-in. Ending: no dialogue, just the empty street at dawn. "
             "Audio: production audio only, no score. Guardrails: no readable text, no logos.")
NO_CAMERA = ("Widescreen 16:9 cinematic. The hero has mud and scratches on worn boots and "
             "a torn cloak. 0-3s: the gate opens; 3-8s: handheld, breath-like float. Ending: no dialogue, "
             "just the empty street. Audio: production audio only, no score. Guardrails: no readable text, no logos.")
NO_GUARDRAIL = ("Widescreen 16:9 cinematic. Shot on an IMAX film camera with a Panavision lens, "
                "35mm at f/4. Mud, scratches and a torn hem on worn boots. 0-3s: the gate opens; 3-8s: handheld, "
                "breath-like float, one slow push-in. Ending: no dialogue, just the empty street at dawn. "
                "Audio: production audio only, no score. The shop signs glow red and gold behind him.")


def test_doc_covers_at_least_six_cases():
    for n in range(1, 7):
        assert f"## Case {n} " in DOC


def test_quoted_lint_scores_match_the_tools():
    for bad, score in [(NAIVE, 2), (NO_ASPECT, 13), (NO_CAMERA, 10), (NO_GUARDRAIL, 12)]:
        assert lint_prompt(bad)["score"] == score
        assert bad in DOC
        assert fix_prompt(bad)["after"]["score"] == 18


def test_quoted_dialect_warnings_match_the_tools():
    kling = validate_prompt_text(
        "A cat walks across a roof at dusk, city lights below.\n"
        "Negative: blur, watermark, extra fingers", "kling", duration=10)
    assert kling and kling[0] in DOC
    veo = validate_prompt_text("a lighthouse at dusk", "veo", duration=25)
    assert veo and veo[0] in DOC
    assert validate_prompt_text("a lighthouse at dusk", "veo", duration=8) == []
