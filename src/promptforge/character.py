"""Character consistency sheet — the #1 pain in AI video is a character
whose face / outfit drifts between shots. This builds a reusable 'lock
sheet' you paste into every prompt.

v1.1: the lock prompt is now a three-part identity lock (the structure
validated across the big Seedance prompt collections): a stable asset
token (@C01 — the same C01 the storyboard asset list uses), an explicit
*inherit* list enumerated item by item, a separate *do-not-inherit*
list for what the reference image must NOT donate (its background,
pose, framing, lighting, text), and a cross-shot clause that restates
the lock for the moments faces usually break — head turns, looking
down, speaking, a hand passing near the face. The lock also carries an
*action signature* — the character's unique way of moving (centre of
gravity, force sequence, speed curve, dominant side, breath pattern,
settle habit) — because a face that stays identical while the movement
drifts still reads as a different, lifeless character.
"""
from __future__ import annotations

import re

EXPRESSIONS = ["neutral smile", "joyful laugh", "surprised", "determined", "sleepy", "shy blush"]
ANGLES = ["front view", "three-quarter view", "side profile", "back view", "full body", "close-up portrait"]

ASSET_ID = "C01"
TOKEN = "@C01"

DO_NOT_INHERIT = [
    "the reference image's background and location",
    "the reference image's pose and body position",
    "the reference image's composition and framing",
    "the reference image's lighting and colour grade",
    "any text, logo or watermark visible in the reference",
    "extra people, and duplicate copies of the character (no cloning, no duplicates, no feature averaging)",
]

CROSS_SHOT_CLAUSE = (
    "Cross-shot clause: the same face must survive head turns, looking down, "
    "speaking and a hand passing near the face. Restate @C01 at the start of "
    "every shot prompt; anything not listed under Inherit is not inherited."
)

# Action signature (v1.1): a face can stay identical while the *way of
# moving* drifts — and viewers read that drift as a different, lifeless
# character. The signature pins the movement itself: where the weight
# sits, where power starts, how speed curves, which side leads, how
# breath couples to motion, and how every action settles. It is part
# of the lock prompt, so it is pasted into every shot with the face.
SIGNATURE_FIELDS = ("centre_of_gravity", "force_sequence", "speed_curve",
                    "dominant_side", "breath_pattern", "settle_habit")

DEFAULT_SIGNATURE = {
    "centre_of_gravity": "low and grounded — weight carried in the hips, knees soft, never bolt-upright",
    "force_sequence": "ground first: feet -> hips -> torso -> limbs; power never starts in the arms or the head",
    "speed_curve": "gather slow, release fast, settle soft — speed always curves, never constant",
    "dominant_side": "right side leads; left side checks and balances",
    "breath_pattern": "breath drives the motion — inhale on the gather, exhale on the release, never held mid-action",
    "settle_habit": "every action settles the same way: exhale, shoulders drop, weight sinks back to centre, gaze lifts last",
}


def make_action_signature(overrides: dict | None = None) -> dict:
    """The character's movement fingerprint. `overrides` may replace
    individual fields; unknown fields are rejected, not ignored."""
    signature = dict(DEFAULT_SIGNATURE)
    for key, value in (overrides or {}).items():
        if key not in SIGNATURE_FIELDS:
            raise ValueError(f"unknown action-signature field {key!r}; "
                             f"use one of {list(SIGNATURE_FIELDS)}")
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"action-signature field {key!r} must be a non-empty string")
        signature[key] = value.strip()
    return signature


# Force-sequence presets (v1.5): where power starts is the one
# signature field most characters need to differ on — ground-first
# suits most bodies, a swordsman leads with the wrist, a dancer with
# the hips. The preset name travels with the board so continuations
# inherit the same movement; "custom" takes free text.
FORCE_PRESETS = {
    "ground": DEFAULT_SIGNATURE["force_sequence"],
    "wrist": "wrist first: wrist -> forearm -> shoulder -> waist; the hand leads and the body follows a fraction behind, power never starts in the feet",
    "breath": "breath first: breath -> chest -> shoulders -> arms; every gesture rides an exhale and the inhale gathers it",
    "hips": "hips first: hips -> torso -> shoulders -> arms; the turn of the waist throws every gesture",
}


def resolve_force_sequence(preset: str = "ground", custom_text: str = "") -> str:
    """Resolve a force-sequence choice to its sentence. Unknown
    presets fall back to ground (never silently invent a movement);
    "custom" uses the given text, or ground when it is empty."""
    if preset == "custom":
        return (custom_text or "").strip() or FORCE_PRESETS["ground"]
    return FORCE_PRESETS.get(preset or "ground", FORCE_PRESETS["ground"])


def signature_with_force(preset: str = "ground", custom_text: str = "",
                         overrides: dict | None = None) -> dict:
    """Action signature with the force sequence resolved from a preset
    (or custom text), then any field overrides applied."""
    merged = dict(overrides or {})
    merged.setdefault("force_sequence",
                      resolve_force_sequence(preset, custom_text))
    return make_action_signature(merged)


def signature_to_text(signature: dict) -> str:
    return "; ".join(f"{k.replace('_', ' ')}: {signature[k]}" for k in SIGNATURE_FIELDS)


def _inherit_list(appearance: str, outfit: str, palette: str, personality: str) -> list[str]:
    items = ["identity — the same character in every shot; never redesign the face, hairstyle or outfit"]
    for part in (p.strip() for p in re.split(r"[,;]", appearance)):
        if part:
            items.append(f"appearance: {part}")
    items.append(f"outfit, complete and unchanged: {outfit}")
    items.append(f"colour palette: {palette}")
    items.append(f"personality read: {personality}")
    return items


def make_character_sheet(name: str, appearance: str, outfit: str, palette: str = "warm pastel", personality: str = "gentle and curious", action_signature: dict | None = None, force_sequence: str = "ground", force_sequence_text: str = "") -> dict:
    inherit = _inherit_list(appearance, outfit, palette, personality)
    signature = signature_with_force(force_sequence, force_sequence_text,
                                     action_signature)
    lock = (
        f"{TOKEN} — identity lock for {name}.\n"
        f"Inherit (copy exactly, every shot): {'; '.join(inherit)}.\n"
        f"Do not inherit: {'; '.join(DO_NOT_INHERIT)}.\n"
        f"{CROSS_SHOT_CLAUSE}\n"
        f"Action signature (the same way of moving in every shot): {signature_to_text(signature)}."
    )
    return {
        "name": name,
        "asset_id": ASSET_ID,
        "token": TOKEN,
        "appearance": appearance,
        "outfit": outfit,
        "palette": palette,
        "personality": personality,
        "action_signature": signature,
        "force_sequence": force_sequence if force_sequence in (*FORCE_PRESETS, "custom") else "ground",
        "force_sequence_text": signature["force_sequence"],
        "identity_lock": {
            "token": TOKEN,
            "inherit": inherit,
            "do_not_inherit": list(DO_NOT_INHERIT),
            # Reference scope (v1.3): the same inherit/exclude split as
            # an explicit scope declaration for image-reference
            # generation — say what the reference donates and what it
            # must not, so the model stops copying its background,
            # pose and framing along with the face. Structure follows
            # the reference-scope practice of
            # masonmosen/muse-video-prompt-skill (MIT).
            "ref_scope": {
                "inherit_from_reference": ["identity and face", "hairstyle", "outfit", "colour palette"],
                "exclude_from_reference": ["background and location", "pose and body position",
                                           "composition and framing", "lighting and colour grade",
                                           "text, logos and watermarks"],
                "filename_rule": "reference image filenames must be ASCII only",
            },
            "cross_shot": CROSS_SHOT_CLAUSE,
            "action_signature": signature,
        },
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
    lock = sheet["identity_lock"]
    lines = [f"# Character Sheet: {sheet['name']}", "", f"- Asset: {sheet['asset_id']} (token {sheet['token']})", f"- Appearance: {sheet['appearance']}", f"- Outfit: {sheet['outfit']}", f"- Palette: {sheet['palette']}", f"- Personality: {sheet['personality']}", "", "## Identity lock (three-part)", "", "### Inherit — copy exactly, every shot"]
    lines += [f"- {i}" for i in lock["inherit"]]
    lines += ["", "### Do not inherit — the reference must not donate these"]
    lines += [f"- {i}" for i in lock["do_not_inherit"]]
    scope = lock["ref_scope"]
    lines += ["", "### Reference scope — what a reference image may donate",
              f"- Inherit from reference: {', '.join(scope['inherit_from_reference'])}",
              f"- Exclude from reference: {', '.join(scope['exclude_from_reference'])}",
              f"- Filename rule: {scope['filename_rule']}"]
    lines += ["", f"- {lock['cross_shot']}", "", "## Action signature — the same way of moving in every shot"]
    lines += [f"- {k.replace('_', ' ')}: {v}" for k, v in sheet["action_signature"].items()]
    lines += ["", "## Lock prompt (paste into every shot)", f"`{sheet['consistency_lock_prompt']}`", "", "## Turnaround prompts"]
    lines += [f"- {p}" for p in sheet["turnaround_prompts"]]
    lines += ["", "## Expression prompts"] + [f"- {p}" for p in sheet["expression_prompts"]]
    lines += ["", "## Do"] + [f"- {d}" for d in sheet["do"]] + ["", "## Don't"] + [f"- {d}" for d in sheet["dont"]]
    return "\n".join(lines) + "\n"
