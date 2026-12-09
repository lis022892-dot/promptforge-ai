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

import copy
import json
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


# ---------------------------------------------------------------------------
# Portrait lock (exhaustively-locked JSON portrait prompt)
#
# Structure adapted from the portrait-clone skill by agentara/skills
# (MIT License): pin every variable an image model could otherwise
# choose, lock absences explicitly, counter the model's beauty prior
# per drift axis, and de-slop every output. The code below is an
# original implementation of that schema and audit.
# ---------------------------------------------------------------------------

PORTRAIT_SCHEMA_KEYS = (
    "prompt_id", "prompt_language", "critical_constraints",
    "negative_prompt", "subject", "face", "hair", "neck", "hands",
    "jewelry", "accessories", "body_marks", "outfit", "pose",
    "expression", "scene", "lighting", "camera", "color_grading",
    "style", "output", "generation_params", "post_processing",
)

_PORTRAIT_SPEC_META_KEYS = ("name", "medium", "anchor", "deviations")

_DESLOP_NEGATIVE_LINES = [
    "ultra-detailed, hyper-detailed, 8K, 4K, masterpiece, best quality, ultra-realistic, photorealistic render, sharp focus, crisp, intricate details",
    "oversharpened, high clarity, HDR, high micro-contrast, glowing skin, luminous, radiant, dreamy glow, soft glow bloom",
    "flawless skin, poreless, smooth skin, perfect skin, porcelain, waxy, glossy highlights on skin, airbrushed, retouched, plastic skin",
    "perfect symmetry, perfect teeth, perfect hair, every strand defined, shiny hair highlights",
    "pristine clothing, wrinkle-free fabric, perfectly even background, studio perfection",
    "stock photo, advertising photo, magazine cover, professional retouching, beauty campaign",
]

_NOTE_TO_MODEL = (
    "critical_constraints override the default beauty bias. Follow every "
    "field literally. Do not add, remove, beautify, sharpen, reinterpret "
    "any attribute. Anything not described does not exist in the image."
)


def _medium_category(medium: str) -> str:
    m = medium.lower()
    if "film" in m:
        return "film_scan"
    if "video" in m or "frame grab" in m:
        return "video_still"
    if "dslr" in m or "mirrorless" in m:
        return "dslr"
    return "phone_photo"


def _post_processing_for(medium: str) -> dict:
    category = _medium_category(medium)
    if category == "video_still":
        return {
            "step_1": "downscale 50 percent with bilinear resampling, then upscale back to 1080x1350",
            "step_2": "add 3 percent monochrome grain",
            "step_3": "re-export as JPEG quality 80",
        }
    if category == "film_scan":
        return {
            "step_1": "add 5 percent film grain",
            "step_2": "add halation bloom on highlights above 90 percent brightness",
            "step_3": "re-export as JPEG quality 90",
        }
    if category == "dslr":
        return {
            "step_1": "add 2 percent grain",
            "step_2": "downscale 75 percent, then upscale back to 1080x1350",
            "step_3": "re-export as JPEG quality 88",
        }
    return {
        "step_1": "apply noise-reduction smear in shadow areas below 20 percent brightness",
        "step_2": "add faint edge halo 1 px wide at high-contrast edges",
        "step_3": "re-export as JPEG quality 85",
    }


def _capture_pipeline_for(medium: str) -> str:
    category = _medium_category(medium)
    if category == "video_still":
        return "video frame grab pipeline, 1080p H.264 source frame, fixed exposure locked before capture"
    if category == "film_scan":
        return "35 mm film scan pipeline, ISO 400 color negative stock, flat scan profile"
    if category == "dslr":
        return "DSLR still pipeline, RAW capture converted with flat profile, fixed white balance"
    return "phone rear camera pipeline, 24 mm equivalent lens, computational capture with fixed exposure"


def _portrait_defaults(medium: str) -> dict:
    """One concrete locked value per schema field. Absences lock to
    "none"; measurements carry degrees, cm, mm, counts, percents and
    hex colors; imperfections are located, never zero."""
    return {
        "subject": {
            "count": 1,
            "gender": "woman",
            "ethnicity": "East Asian appearance",
            "apparent_age": "28 years old",
            "attractiveness_level": "ordinary real person, 5 out of 10",
            "height_impression": "162 cm tall",
            "build": "slim straight frame, shoulder width 38 cm, waist 68 cm, hips 88 cm, waist-to-hip difference 20 cm",
            "posture": "upright posture, spine straight, shoulders level within 2 degrees",
            "weight_distribution": "weight 60 percent on left leg, 40 percent on right leg",
        },
        "face": {
            "shape": "long oval face shape",
            "length_width_ratio": "length to width ratio 1.35 to 1, face length 19 cm, face width 14 cm",
            "forehead": "forehead height 5.5 cm, flat plane, hairline straight across",
            "cheekbones": "cheekbones at 55 percent of face height, width 13.5 cm, projection 3 mm",
            "midface": "flat midface, projection 2 mm at cheek apex",
            "jaw": "jaw angle 125 degrees, jawline soft curve",
            "chin": "rounded chin, width 4 cm, projection 8 mm",
            "philtrum": "philtrum length 12 mm, columns faint",
            "eye_spacing": "inner eye corners 32 mm apart, one eye width 30 mm between the eyes",
            "asymmetry": "left cheek sits 2 mm lower than right cheek; right eye aperture 1 mm narrower than left eye aperture; left brow 1 mm higher than right brow",
            "skin": {
                "tone": "light warm beige, hex #E8C39E",
                "undertone": "warm yellow undertone, hex #E3B98F at jawline",
                "texture": "visible pores 0.3 mm wide on nose and inner cheeks; peach fuzz 1 mm long along jawline; micro-texture bumps 0.2 mm on forehead",
                "color_variation": "redness patch 2 cm wide on each cheek apex, hex #D89A84; under-eye band hex #9A8F8A",
                "shine_zones": "shine band 1 cm wide on nose bridge, shine oval 3 cm wide on forehead center at 92 percent brightness",
                "blemishes": "2 small blemishes: 1 mm spot on chin frame left, 1 mm spot beside right nostril",
                "freckles": "6 faint freckles across nose bridge, each 1 mm wide, hex #B07B5A",
                "moles": "3 moles: 2 mm mole 1 cm left of left nose wing; 1 mm mole on right jawline; 1 mm mole 2 cm below left ear",
                "sweat": "none",
            },
            "eyes": {
                "type": "double eyelid, parallel crease 3 mm above lash line, epicanthic fold covering 20 percent of inner corner",
                "shape": "almond shape, outer corner pointed 2 mm",
                "tilt": "outer corner 3 degrees higher than inner corner",
                "size": "eye width 30 mm, 21 percent of face width",
                "height_width_ratio": "height to width ratio 0.38, aperture height 11 mm",
                "lid": "upper lid skin fold covers 15 percent of iris top",
                "aperture": "iris visibility 85 percent, lower iris edge touches lower lid",
                "blink_state": "both eyes fully open, blink phase 0 percent",
                "smile_behavior": "lower lids rise 1 mm during smile, crow lines 0",
                "iris_color": "dark brown, hex #3B2416, limbal ring hex #1E120A",
                "liner": "dark brown liner hex #2A1D16 along upper lash line, wing 2 mm at outer corner, thickness 1 mm",
                "eyeshadow": "matte taupe hex #A98F7D washed across lid to crease, 0 shimmer particles",
                "lashes": "upper lashes 7 mm long, curl 25 degrees upward, lower lashes 3 mm sparse",
                "under_eye": "aegyo sal band 1 mm tall; blue-grey shadow hex #9A8F8A, 4 mm tall under each eye",
            },
            "eyebrows": {
                "shape": "soft straight brow, arch peak at 70 percent of brow length",
                "position": "brow sits 12 mm above upper lash line",
                "thickness": "brow thickness 5 mm at head, 3 mm at tail",
                "color": "dark brown, hex #3A2A1E",
                "texture": "dense brow hair, 4 stray hairs below left brow tail",
            },
            "nose": {
                "bridge": "low bridge, height 4 mm at eye line, straight profile",
                "tip": "rounded tip, tip width 14 mm",
                "nostrils": "nostril width 32 mm total, each nostril oval 8 mm wide",
            },
            "mouth": {
                "lip_shape": "full lips, cupid bow dip 1 mm deep",
                "lip_ratio": "upper to lower lip ratio 1 to 1.3, upper lip 8 mm tall, lower lip 10 mm tall",
                "lip_color": "muted rose, hex #B96A5E, center 10 percent lighter at hex #C97B6B",
                "lip_finish": "matte finish, 0 gloss highlights",
                "opening": "mouth closed, opening 0 mm",
                "visible_teeth": "0 teeth visible",
                "tongue": "not visible",
            },
            "makeup": {
                "foundation": "light coverage base, pore texture visible through base layer",
                "blush": "muted rose hex #C97B6B, oval 3 cm wide on each cheek apex, blended edge 5 mm wide",
                "highlighter": "none",
                "contour": "none",
            },
            "ears": {
                "left": "left ear 0 percent visible, fully covered by hair",
                "right": "right ear 40 percent visible, earlobe visible, helix covered by 1 hair strand",
            },
        },
        "hair": {
            "color": "black-brown, hex #241A12",
            "highlight_color": "warm brown highlights, hex #4A3220, on 15 percent of strands at ends",
            "length": "ends reach 6 cm below collarbones, total length 42 cm from crown",
            "texture": {
                "roots": "roots straight, lying flat against scalp",
                "mids": "mids straight with 5 degree bend at shoulder level",
                "ends": "ends dry, 3 clumps 1 cm wide, split ends on 10 percent of strands",
            },
            "density": "medium density, part line 2 mm wide showing scalp hex #E8C39E",
            "volume": "crown volume low, hair surface 2 cm above scalp at crown, sides flat within 1 cm of head",
            "cut": "straight blunt cut, 0 layers, ends aligned within 3 mm",
            "fringe": "none, forehead 100 percent exposed, hairline visible across full width",
            "part": "left part, 3 cm left of center line, part line runs 8 cm back from hairline",
            "crown": "crown flat, whorl at back-left, 0 lift at crown",
            "placement": {
                "left_shoulder": "14 strands rest on left shoulder front, reaching 6 cm below collarbone",
                "right_shoulder": "10 strands rest on right shoulder front, remaining hair behind right shoulder",
            },
            "behind_ears": {
                "left": "yes, tucked behind left ear, 2 strands loose in front of ear",
                "right": "no, hair falls in front of right ear covering 60 percent of ear",
            },
            "imperfections": "8 flyaway strands at crown frame left, 3 clumps at ends, 1 strand crossing forehead frame right",
            "shine": "low shine, specular band 2 cm wide at mid-length frame left, ends matte",
        },
        "neck": "neck length 9 cm from jaw to collarbone, left sternocleidomastoid ridge 3 mm visible",
        "hands": {
            "front_hand": "right hand in front, resting at waist height 90 cm above floor",
            "nails": {
                "length_mm": "2",
                "shape": "oval nail shape",
                "color": "clear pink, hex #E8B4A6, 0 pigment polish",
            },
            "rings": {
                "left_hand": "0 rings on left hand",
                "right_hand": "0 rings on right hand",
            },
            "fingers": "5 fingers per hand, knuckle creases visible on 4 fingers of right hand, right index finger extended 160 degrees at middle joint",
        },
        "jewelry": {
            "necklace": "none",
            "bracelet": "none",
            "earrings": "none",
            "watch": "none",
            "other": "none",
        },
        "accessories": {
            "glasses": "none",
            "headwear": "none",
            "bag": "none",
            "other": "none",
        },
        "body_marks": {
            "tattoos": "none",
            "moles": "1 mole on left forearm, 2 mm wide, 8 cm below elbow",
            "scars": "none",
        },
        "outfit": {
            "top": {
                "item": "plain crew-neck t-shirt",
                "color": "washed sage green, hex #9CAF88",
                "fabric": "cotton jersey, 180 gsm weight",
                "fit": {
                    "shoulders": "shoulder seam sits 1 cm past shoulder point",
                    "chest": "chest ease 6 cm, fabric drapes straight down",
                    "waist": "waist ease 8 cm, hem hangs straight",
                },
                "neckline": "crew neck, ribbed band 2 cm tall, lowest point 3 cm below collarbone notch",
                "sleeves": "short sleeves ending 8 cm above elbow, sleeve opening 16 cm wide",
                "construction": "single-needle seams, 0 chest pockets, 0 buttons",
                "hem": "hem at hip bone level, 62 cm below shoulder point",
                "tuck": "untucked, hem overlaps waistband by 4 cm",
                "skin_gap": "skin gap 0 cm between hem and waistband",
                "logo": "none, 0 logos, 0 printed text",
                "wrinkles": "3 horizontal creases across abdomen, 2 diagonal creases under left arm",
                "wear": "fading 5 percent lighter at shoulder seams than body hex #9CAF88",
            },
            "bottom": {
                "item": "straight-leg jeans",
                "color": "medium indigo, hex #3E5A7A, faded 8 percent at thighs",
                "fabric": "denim, 12 oz weight, stretch 0 percent",
                "fit": "straight leg, thigh ease 4 cm, hem width 20 cm",
                "rise": "mid rise, waistband sits 2 cm below navel",
                "details": "5 pockets, 1 metal button hex #8A8A8A at waistband, zip fly 12 cm",
                "wrinkles": "2 horizontal creases behind each knee, 1 crease at front hip fold each side",
            },
            "belt": "none",
            "shoes": "white canvas low-top sneakers, hex #F2F0EB, grey scuff 2 cm wide on frame-left toe cap, laces tied in 2 bows",
        },
        "pose": {
            "stance": "standing stance, feet planted, knees straight at 180 degrees",
            "legs": "feet 18 cm apart, left foot turned 10 degrees outward, right foot 0 degrees",
            "body_orientation": "torso rotated 12 degrees toward frame left",
            "shoulder_tilt": "left shoulder 2 degrees lower than right shoulder",
            "head": "head turned 8 degrees toward frame right, tilted 4 degrees toward left shoulder",
            "gaze": "gaze 5 degrees left of lens axis, target 2 m behind camera",
            "right_arm": "right shoulder angle 15 degrees, elbow bent 35 degrees, hand at hip height 90 cm, wrist angle 10 degrees",
            "left_arm": "left shoulder angle 12 degrees, elbow bent 20 degrees, hand at thigh height 75 cm, wrist angle 5 degrees",
            "gesture_meaning": "standing still with empty hands, gesture intensity 2 out of 10",
            "moment": "mid-breath still moment, chest rise 1 cm at capture",
        },
        "expression": {
            "mouth": "lips closed, corners lifted 2 mm",
            "eyes": "aperture 85 percent, lower lids raised 1 mm",
            "brows": "brows at rest height, raise 0 mm",
            "cheeks": "cheek lift 3 mm on each side",
            "smile_symmetry": "left mouth corner 1 mm higher than right mouth corner",
            "emotion": "calm contentment",
            "intensity": "4 out of 10",
        },
        "scene": {
            "location": "plain indoor wall, visible area 3 m wide",
            "background": "matte off-white wall, hex #EDE8E0",
            "background_texture": "fine plaster grain, bumps 1 mm tall",
            "background_variation": "darker patch 40 cm wide at frame right, 4 percent darker than hex #EDE8E0",
            "background_distance": "wall 120 cm behind subject",
            "props": "none",
            "floor": "light wood floor boards 12 cm wide visible in bottom 15 percent of frame",
            "visible_edges": "none",
        },
        "lighting": {
            "key": "window daylight from frame left, azimuth 45 degrees, elevation 30 degrees, distance 2 m from subject",
            "fill": "ambient room bounce fill, fill ratio 1 to 3 against key",
            "background_light": "window light on wall at 70 percent of subject brightness",
            "hair_light": "none, rim light 0 percent",
            "shadows": "soft shadow falling frame right, edge transition 6 cm wide",
            "color_temperature": "5600 K",
            "clipping": "highlight clipping on forehead shine zone, 2 percent of face area",
            "catchlights": "1 catchlight per eye at 10 o'clock position, rectangular 3 mm wide",
        },
        "camera": {
            "capture_pipeline": _capture_pipeline_for(medium),
            "camera_height": "150 cm above floor",
            "subject_distance": "1.2 m from subject",
            "shot_type": "half-body shot",
            "crop_top": "crop 8 cm above head top",
            "crop_bottom": "crop at mid-thigh, 45 cm above knees",
            "subject_position": "subject center at 50 percent frame width, eyes on upper third line",
            "headroom": "8 percent of frame height",
            "lead_room": "12 percent of frame width on frame left",
            "angle": "camera level with subject eyes, pitch 0 degrees",
            "horizon_tilt": "0 degrees",
            "lens": "24 mm equivalent focal length",
            "lens_distortion": "barrel distortion 1 percent at frame corners",
            "aperture": "f/1.8",
            "shutter": "1/125 s",
            "iso": "ISO 200",
            "focus": "focus plane on near eye at 1.2 m, eyelash detail resolved, background soft at 120 cm behind subject",
            "depth_of_field": "depth of field 25 cm at subject plane",
            "sharpness": "no sharpening, low micro-contrast, mild capture softness across skin texture",
            "motion": "fingertip motion blur 2 mm wide, face static at 0 mm blur",
            "noise": "fine luminance noise, 3 percent amplitude in shadow areas",
        },
        "color_grading": {
            "style": "flat profile, low contrast curve, muted saturation",
            "saturation": "saturation 88 percent of neutral",
            "contrast": "contrast 92 percent of neutral, lifted blacks",
            "black_level": "black level 8 percent, shadow detail retained",
            "white_balance": "5600 K, neutral cast, green-magenta tint 0",
            "palette": ["#E8C39E", "#9CAF88", "#EDE8E0", "#3B2416"],
        },
        "style": {
            "medium": f"real photograph: {medium}",
            "genre": "candid everyday portrait",
            "realism": "unretouched, unpolished, true-to-life, no idealization",
            "overall_vibe": "quiet everyday moment, documentary honesty, staging cues 0",
        },
        "output": {
            "aspect_ratio": "4:5",
            "resolution": "1080x1350",
            "orientation": "portrait",
            "num_images": 1,
        },
        "generation_params": {
            "seed": 20260911,
            "guidance_scale": 4,
            "steps": 28,
            "sampler": "DPM++ 2M Karras",
            "reference_image": "none",
            "note_to_model": _NOTE_TO_MODEL,
        },
        "post_processing": _post_processing_for(medium),
    }


def _deep_merge(base: dict, override: dict) -> dict:
    for key, value in override.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_merge(base[key], value)
        else:
            base[key] = copy.deepcopy(value)
    return base


def _is_none_value(value) -> bool:
    return isinstance(value, str) and value.strip().lower() in ("none", "not visible")


# Absence fields whose "none" must also appear in negative_prompt,
# mapped to the negative keywords that prove the lock.
_ABSENCE_NEGATIVE_KEYWORDS = {
    ("accessories", "glasses"): ("glasses",),
    ("accessories", "headwear"): ("hat", "headwear"),
    ("accessories", "bag"): ("bag",),
    ("jewelry", "earrings"): ("earrings",),
    ("body_marks", "tattoos"): ("tattoo",),
    ("body_marks", "scars"): ("scar",),
    ("scene", "props"): ("props",),
}

_ABSENCE_NEGATIVE_WORDS = {
    ("accessories", "glasses"): "glasses",
    ("accessories", "headwear"): "hat, headwear",
    ("accessories", "bag"): "bag",
    ("jewelry", "earrings"): "earrings",
    ("jewelry", "necklace"): "necklace",
    ("jewelry", "bracelet"): "bracelet",
    ("jewelry", "watch"): "watch",
    ("body_marks", "tattoos"): "tattoos",
    ("body_marks", "scars"): "scars",
    ("scene", "props"): "props",
    ("face", "skin", "sweat"): "sweat",
}


def _get_path(lock: dict, path: tuple):
    node = lock
    for part in path:
        if not isinstance(node, dict) or part not in node:
            return None, False
        node = node[part]
    return node, True


def portrait_lock(spec: dict, *, version: int = 1) -> dict:
    """Build an exhaustively-locked JSON portrait prompt from a spec.

    `spec` mirrors the schema sections (subject, face, hair, ...)
    and accepts convenience keys: name (required), medium, anchor
    (reference-image usage), deviations (drift-axis counter-steering:
    {label, constraint, default}). Every schema field left unsupplied
    receives one concrete locked default; absences lock to "none" and
    are mirrored into negative_prompt. Extra keys merge into the
    output — the schema is a floor, not a ceiling — while schema keys
    keep their fixed order.
    """
    if not isinstance(spec, dict):
        raise ValueError("portrait spec must be a dict")
    name = spec.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("portrait spec requires a non-empty 'name'")
    name = name.strip()
    medium = spec.get("medium")
    medium = medium.strip() if isinstance(medium, str) and medium.strip() else "phone photo"
    snake = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "character"

    defaults = _portrait_defaults(medium)
    sections: dict = {}
    for key in PORTRAIT_SCHEMA_KEYS:
        if key in ("prompt_id", "prompt_language", "critical_constraints",
                   "negative_prompt"):
            continue
        base = copy.deepcopy(defaults[key])
        supplied = spec.get(key)
        if isinstance(base, dict) and isinstance(supplied, dict):
            sections[key] = _deep_merge(base, supplied)
        elif supplied is not None:
            sections[key] = copy.deepcopy(supplied)
        else:
            sections[key] = base

    # De-slop locks that the spec may not weaken.
    sections["style"]["medium"] = f"real photograph: {medium}"
    sharpness = sections["camera"].get("sharpness", "")
    if not (isinstance(sharpness, str)
            and "no sharpening" in sharpness.lower()
            and "low micro-contrast" in sharpness.lower()):
        sections["camera"]["sharpness"] = defaults["camera"]["sharpness"]
    gen = sections["generation_params"]
    gen["guidance_scale"] = 4
    gen["steps"] = 28
    gen["sampler"] = "DPM++ 2M Karras"
    gen["note_to_model"] = _NOTE_TO_MODEL
    if not isinstance(gen.get("seed"), int):
        gen["seed"] = 20260911
    anchor = spec.get("anchor")
    if isinstance(anchor, str) and anchor.strip():
        gen["reference_image"] = anchor.strip()
    post = _post_processing_for(medium)
    for step_key, step_value in post.items():
        sections["post_processing"][step_key] = step_value

    deviations = spec.get("deviations") or []
    constraints: list[str] = []
    deviation_negatives: list[str] = []
    for deviation in deviations:
        if not isinstance(deviation, dict):
            continue
        label = str(deviation.get("label") or "LOOK").strip().upper() or "LOOK"
        constraint = str(deviation.get("constraint") or "").strip()
        default = str(deviation.get("default") or "").strip()
        if constraint:
            constraints.append(f"{label}: {constraint}")
        if default:
            deviation_negatives.append(default)
    for line in spec.get("critical_constraints") or []:
        line = str(line).strip()
        if line and not line.upper().startswith("MEDIUM:"):
            constraints.append(line)
    constraints.append(
        f"MEDIUM: must read as an unretouched {medium}, never as a render or retouched photo")

    negatives: list[str] = list(_DESLOP_NEGATIVE_LINES)
    negatives.extend(deviation_negatives)
    absent_words: list[str] = []
    for path, words in _ABSENCE_NEGATIVE_WORDS.items():
        value, present = _get_path(sections, path)
        if present and _is_none_value(value):
            absent_words.append(words)
    absent_words.extend(["second person", "text", "logos"])
    negatives.append(", ".join(absent_words))
    negatives.append("extra fingers, missing fingers, fused fingers, deformed hands, extra arms")
    negatives.append("illustration, 3D render, CGI, painting, cartoon, watermark, text, subtitles")
    for line in spec.get("negative_prompt") or []:
        line = str(line).strip()
        if line and line not in negatives:
            negatives.append(line)

    lock: dict = {
        "prompt_id": f"{snake}_locked_v{version}",
        "prompt_language": "en",
        "critical_constraints": constraints,
        "negative_prompt": negatives,
    }
    for key in PORTRAIT_SCHEMA_KEYS[4:]:
        lock[key] = sections[key]
    for key, value in spec.items():
        if key not in PORTRAIT_SCHEMA_KEYS and key not in _PORTRAIT_SPEC_META_KEYS:
            lock[key] = copy.deepcopy(value)
    return lock


# ---------------------------------------------------------------------------
# De-slop / freedom audit
# ---------------------------------------------------------------------------

_VAGUE_PATTERNS = [
    (re.compile(r"\s+or\s+", re.I), "offers an 'or' alternative",
     "pick the single concrete value and delete the alternative"),
    (re.compile(r"\d\s*[-–—]\s*\d"), "gives a numeric range",
     "replace the range with one exact number"),
    (re.compile(r"e\.g\.", re.I), "uses 'e.g.'",
     "state the one locked value instead of an example"),
    (re.compile(r"\boptional\b", re.I), "marks a value optional",
     "lock it in or lock it to 'none'"),
    (re.compile(r"\[[^\]]*\]"), "contains a bracket placeholder",
     "fill the slot with one concrete value"),
    (re.compile(r"\bvarious\b", re.I), "says 'various'",
     "name the exact item and count"),
    (re.compile(r"\bsome\b", re.I), "uses 'some' as a quantifier",
     "give an exact count or measurement"),
    (re.compile(r"\bseveral\b", re.I), "says 'several'",
     "give an exact count"),
    (re.compile(r"\ba bit\b", re.I), "says 'a bit'",
     "give an exact measurement"),
    (re.compile(r"natural[- ]looking", re.I), "says 'natural-looking' without specifics",
     "describe the concrete texture, zones and measurements"),
]

_APPROX_WORDS = re.compile(r"\b(around|approximately|about)\b", re.I)
_NATURAL_WORD = re.compile(r"\bnatural\b", re.I)
_HEX_RE = re.compile(r"#[0-9A-Fa-f]{3,8}\b")

_BOOSTERS = [
    "4k", "8k", "ultra-detailed", "hyper-detailed", "ultra-realistic",
    "masterpiece", "best quality", "stunning", "flawless", "perfect",
    "photorealistic render", "photorealistic", "sharp focus", "crisp",
    "intricate details",
]
_BOOSTER_RES = [
    (booster, re.compile(r"\b" + re.escape(booster) + r"\b", re.I))
    for booster in _BOOSTERS
]

_DESLOP_NEGATIVE_GROUPS = [
    ("oversharpened", ("oversharpened",)),
    ("poreless skin", ("poreless",)),
    ("flawless skin", ("flawless",)),
    ("perfect symmetry", ("perfect symmetry",)),
    ("stock photo", ("stock photo",)),
]


def _walk_strings(node, path: str = ""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _walk_strings(value, f"{path}.{key}" if path else str(key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _walk_strings(value, f"{path}[{index}]")
    elif isinstance(node, str):
        yield path, node


def _is_exempt_path(path: str) -> bool:
    return (path.startswith("negative_prompt")
            or path.startswith("critical_constraints")
            or path in ("prompt_id", "prompt_language"))


def portrait_deslop_check(lock: dict) -> dict:
    """Audit a portrait lock for model freedom and AI slop.

    Returns {"ok": bool, "issues": [{"field", "problem", "fix"}]}.
    Flags vague values, quality boosters in positive fields, missing
    absence locks, missing de-slop negatives, a missing MEDIUM
    constraint, off-spec generation params, and colors without hex.
    """
    issues: list[dict] = []

    def flag(field: str, problem: str, fix: str) -> None:
        issues.append({"field": field, "problem": problem, "fix": fix})

    for path, value in _walk_strings(lock):
        if _is_exempt_path(path):
            continue
        if not value.strip():
            flag(path, "empty string leaves the variable to the model",
                 "give one concrete value, or 'none' for a locked absence")
            continue
        for pattern, problem, fix in _VAGUE_PATTERNS:
            if pattern.search(value):
                flag(path, problem, fix)
        has_specific = bool(re.search(r"\d", value) or _HEX_RE.search(value))
        if _APPROX_WORDS.search(value) and not re.search(r"\d", value):
            flag(path, "approximates without a number",
                 "state the exact measurement")
        if _NATURAL_WORD.search(value) and not has_specific:
            flag(path, "says 'natural' without specifics",
                 "describe the concrete texture, zones and measurements")
        for booster, pattern in _BOOSTER_RES:
            if pattern.search(value):
                flag(path, f"quality booster '{booster}' in a positive field",
                     "remove the booster; describe the capture pipeline instead")

    negative_text = " ".join(
        str(line) for line in lock.get("negative_prompt") or []).lower()
    for path, keywords in _ABSENCE_NEGATIVE_KEYWORDS.items():
        field = ".".join(path)
        value, present = _get_path(lock, path)
        if not present:
            flag(field, "absence lock missing",
                 "add the field with a concrete value or 'none'")
        elif not isinstance(value, str) or not value.strip():
            flag(field, "absence lock is empty",
                 "give a concrete value or 'none'")
        elif _is_none_value(value) and not any(k in negative_text for k in keywords):
            flag(field, "locked as 'none' but missing from negative_prompt",
                 f"add '{keywords[0]}' to negative_prompt")

    for group, keywords in _DESLOP_NEGATIVE_GROUPS:
        if not any(k in negative_text for k in keywords):
            flag("negative_prompt", f"de-slop negative group '{group}' missing",
                 f"add '{keywords[0]}' to negative_prompt")

    constraints = lock.get("critical_constraints") or []
    if not any(str(c).strip().upper().startswith("MEDIUM:") for c in constraints):
        flag("critical_constraints", "MEDIUM constraint missing",
             "end critical_constraints with a 'MEDIUM:' line naming the capture medium")

    gen = lock.get("generation_params") or {}
    if gen.get("guidance_scale") != 4:
        flag("generation_params.guidance_scale",
             f"guidance_scale is {gen.get('guidance_scale')!r}, de-slop locks it to 4",
             "set guidance_scale to 4")
    if gen.get("steps") != 28:
        flag("generation_params.steps",
             f"steps is {gen.get('steps')!r}, de-slop locks it to 28",
             "set steps to 28")

    for path, value in _walk_strings(lock):
        if _is_exempt_path(path):
            continue
        leaf = path.rsplit(".", 1)[-1].split("[")[0].lower()
        if leaf == "color_temperature":
            continue
        if ("color" in leaf or "tone" in leaf or "palette" in leaf) \
                and not _is_none_value(value) and not _HEX_RE.search(value):
            flag(path, "color value has no hex",
                 "add the exact hex, e.g. 'dark brown, hex #3B2416'")

    return {"ok": not issues, "issues": issues}


def portrait_lock_to_json(lock: dict) -> str:
    return json.dumps(lock, indent=2, ensure_ascii=False)


def portrait_lock_summary(lock: dict) -> str:
    medium = str((lock.get("style") or {}).get("medium", ""))
    medium = medium.removeprefix("real photograph: ").strip() or "unknown medium"
    check = portrait_deslop_check(lock)
    verdict = "PASS" if check["ok"] else f"FAIL ({len(check['issues'])} issues)"
    return (
        f"{lock.get('prompt_id', 'unknown')} | medium: {medium} | "
        f"critical_constraints: {len(lock.get('critical_constraints') or [])} | "
        f"negative lines: {len(lock.get('negative_prompt') or [])} | "
        f"deslop: {verdict}"
    )
