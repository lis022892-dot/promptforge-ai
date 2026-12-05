"""Character consistency sheet — the #1 pain in AI video is a character
whose face / outfit drifts between shots. This builds a reusable 'lock
sheet' you paste into every prompt.
"""
from __future__ import annotations

EXPRESSIONS = ["neutral smile", "joyful laugh", "surprised", "determined", "sleepy", "shy blush"]
ANGLES = ["front view", "three-quarter view", "side profile", "back view", "full body", "close-up portrait"]


def make_character_sheet(name: str, appearance: str, outfit: str, palette: str = "warm pastel", personality: str = "gentle and curious") -> dict:
    lock = (
        f"{name}: {appearance}; always wearing {outfit}; colour palette: {palette}; "
        f"personality read: {personality}. Same face, same hairstyle, same outfit in every shot — never redesign."
    )
    return {
        "name": name,
        "appearance": appearance,
        "outfit": outfit,
        "palette": palette,
        "personality": personality,
        "consistency_lock_prompt": lock,
        "turnaround_prompts": [f"{lock} — {a}, character reference sheet, plain background" for a in ANGLES],
        "expression_prompts": [f"{lock} — expression: {e}, close-up portrait" for e in EXPRESSIONS],
        "do": [
            "Generate the reference sheet first and reuse it as the image reference for every shot.",
            "Copy the lock prompt verbatim — do not paraphrase it between shots.",
            "Check eyes, signature accessory and outfit colours on every generated frame.",
        ],
        "dont": [
            "Do not describe the character differently in different shots.",
            "Do not add new accessories mid-video unless the story beat requires it.",
            "Do not switch art style or palette between scenes.",
        ],
    }


def character_to_markdown(sheet: dict) -> str:
    lines = [f"# Character Sheet: {sheet['name']}", "", f"- Appearance: {sheet['appearance']}", f"- Outfit: {sheet['outfit']}", f"- Palette: {sheet['palette']}", f"- Personality: {sheet['personality']}", "", "## Lock prompt (paste into every shot)", f"`{sheet['consistency_lock_prompt']}`", "", "## Turnaround prompts"]
    lines += [f"- {p}" for p in sheet["turnaround_prompts"]]
    lines += ["", "## Expression prompts"] + [f"- {p}" for p in sheet["expression_prompts"]]
    lines += ["", "## Do"] + [f"- {d}" for d in sheet["do"]] + ["", "## Don't"] + [f"- {d}" for d in sheet["dont"]]
    return "\n".join(lines) + "\n"
