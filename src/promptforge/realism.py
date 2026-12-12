"""Realism layer (v2.4) — real-world process mechanics and fake-tell
prevention.

Why this exists: generated clips read as fake when the action has no
real-world process behind it. A powder puff that never touches the
cheek, blush that appears as a saturated patch, a set arranged like
a catalogue — viewers who know how the real activity works spot the
missing mechanics instantly. "AI footage looks fake because it is
too perfect" (shot-card doctrine) applies to actions as much as to
light: real processes have preparation, tool loading, contact
physics, gradual build-up, a check-and-adjust loop, and small
imperfections.

This module encodes that as prompt grammar:

1. ``PROCESS_PACKS`` — domain knowledge for common filmed
   activities (makeup, cooking, drinks, crafts, instruments,
   sports, gardening, cleaning, painting). Each pack carries the
   preparation steps, tool handling, contact pattern, gradual
   build, check/adjust loop and material behaviour a real person
   follows, in prompt-ready sentences (EN, with ZH cue words for
   detection).

2. ``realism_block(idea, genre)`` — the staging sentences injected
   into every shot prompt: the detected pack's process chain plus
   the generic anti-fake clauses (material behaviour, set
   imperfection, light discipline, single-frame integrity).

3. ``realism_score(text)`` — a heuristic screen like
   ``vividness_score``: nine signals, repair sentences per miss,
   and hard penalties for fake-tell phrasing (split panels,
   catalogue-perfect sets, instant transformations). The Auto
   pipeline runs a repair loop until the score clears
   ``REALISM_THRESHOLD``.

The screen is a heuristic, not a verdict: it catches prompts that
name no contact, no build-up and no check loop at all — the exact
shape of the clips viewers call fake.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

REALISM_THRESHOLD = 80

# ---------------------------------------------------------------------------
# Physics vocabulary (v2.5): gravity scale, restitution and
# friction bands, damping feel, and the rigid-body three types.
# Parameter model after pmndrs/react-three-rapier (MIT binding;
# Rapier engine Apache-2.0) as method only — PromptForge emits
# specifications, never simulations. Tables live in
# data/realism/physics.json.
# ---------------------------------------------------------------------------

_PHYSICS = json.loads(
    (Path(__file__).parent / "data" / "realism" / "physics.json")
    .read_text(encoding="utf-8"))
GRAVITY_SCALE: dict[str, float] = {
    g["name"]: float(g["scale"]) for g in _PHYSICS["gravity_scale"]}
RESTITUTION_BANDS: list[dict] = list(_PHYSICS["restitution_bands"])
FRICTION_BANDS: list[dict] = list(_PHYSICS["friction_bands"])
DAMPING_FEEL: list[dict] = list(_PHYSICS["damping_feel"])
BODY_TYPES = ("dynamic", "fixed", "kinematic")


def _band_label(bands: list[dict], value: float) -> str:
    for band in bands:
        lo, hi = band["range"]
        if lo <= value <= hi:
            return band["label"]
    return bands[-1]["label"] if value > bands[-1]["range"][1] \
        else bands[0]["label"]


def physics_spec(gravity: str | float = "earth",
                 restitution: float = 0.2,
                 friction: float = 0.5,
                 linear_damping: float = 0.1,
                 angular_damping: float = 0.1) -> dict:
    """A quantified physics spec for a shot's matter: gravity
    scale (name or number), restitution/friction with their
    material bands, and damping with its feel label."""
    if isinstance(gravity, str):
        key = gravity.strip().lower()
        if key not in GRAVITY_SCALE:
            raise ValueError(
                f"unknown gravity {gravity!r}; expected one of "
                f"{sorted(GRAVITY_SCALE)} or a scale number")
        scale = GRAVITY_SCALE[key]
        gravity_name = key
    else:
        scale = float(gravity)
        if not math.isfinite(scale) or scale < 0:
            raise ValueError(
                f"gravity scale must be a finite number >= 0, "
                f"got {gravity}")
        gravity_name = min(GRAVITY_SCALE,
                           key=lambda k: abs(GRAVITY_SCALE[k] - scale))
    if not 0 <= restitution <= 1:
        raise ValueError(
            f"restitution must be in [0, 1], got {restitution}")
    if not math.isfinite(friction) or friction < 0:
        raise ValueError(f"friction must be >= 0, got {friction}")
    for _name, _val in (("linear_damping", linear_damping),
                        ("angular_damping", angular_damping)):
        if not math.isfinite(_val) or _val < 0:
            raise ValueError(f"{_name} must be >= 0, got {_val}")
    feel = min(DAMPING_FEEL,
               key=lambda d: abs(d["linear"] - linear_damping))
    return {
        "gravity": gravity_name, "gravity_scale": scale,
        "restitution": float(restitution),
        "restitution_band": _band_label(RESTITUTION_BANDS, restitution),
        "friction": float(friction),
        "friction_band": _band_label(FRICTION_BANDS, friction),
        "linear_damping": float(linear_damping),
        "angular_damping": float(angular_damping),
        "damping_feel": feel["feel"],
    }


def physics_prompt_text(spec: dict) -> str:
    """The quantified physics sentence carried in prompt text."""
    return (
        f"Physics: gravity x{spec['gravity_scale']:g} "
        f"({spec['gravity']}); restitution "
        f"{spec['restitution']:g} ({spec['restitution_band']} — "
        "landings thud and stay, no rubber bounce); friction "
        f"{spec['friction']:g} ({spec['friction_band']}); "
        f"damping {spec['linear_damping']:g} — "
        f"{spec['damping_feel']}; every falling object "
        "accelerates, lands with weight, and settles through "
        "its contacts instead of stopping dead.")


def body_type_for_state(state: dict, fixed: bool = False) -> str:
    """Rigid-body type of a prop state: held -> kinematic
    (driven by the hand), fixed-lock -> fixed, free -> dynamic."""
    if fixed:
        return "fixed"
    holder = str((state or {}).get("holder") or "").strip().lower()
    if holder and not holder.startswith("none"):
        return "kinematic"
    return "dynamic"


def annotate_prop_bodies(board: dict) -> dict:
    """Return a copy of the board with body_type stamped on
    every prop state (start/end), derived from holder + the
    fixed lock. The input board is not mutated."""
    import copy as _copy

    out = _copy.deepcopy(board)
    fixed = bool((out.get("prop_lock") or {}).get("fixed"))
    for shot in out.get("shots") or []:
        if not isinstance(shot, dict):
            continue
        for label in ("start_prop_state", "end_prop_state"):
            state = shot.get(label)
            if isinstance(state, dict):
                state["body_type"] = body_type_for_state(state, fixed)
    return out


def lint_prop_physics(board: dict) -> list[dict]:
    """Prop body-type checks over the state chain (warnings and
    errors in the physics.* family):

    - a prop declared kinematic whose holder is gone at shot
      end (released but never turned dynamic) — it would hover;
    - a fixed prop whose position changes — an error;
    - a dynamic prop held in a hand with no grip action —
      it should be kinematic while held.
    Derived types (annotate_prop_bodies) always pass; declared
    body_type fields are what get checked."""
    findings: list[dict] = []

    def add(level, rule, message, fix):
        findings.append({"level": level, "rule": rule,
                         "message": message, "fix": fix})

    fixed = bool((board.get("prop_lock") or {}).get("fixed"))
    shots = board.get("shots", [])
    for i, s in enumerate(shots):
        if not isinstance(s, dict):
            continue
        start = s.get("start_prop_state") or {}
        end = s.get("end_prop_state") or {}
        if not start and not end:
            continue
        declared_end = end.get("body_type")
        derived_end = body_type_for_state(end, fixed)
        if declared_end == "kinematic" and derived_end == "dynamic":
            add("warning", "physics.kinematic-hover",
                f"shot {i + 1}: prop leaves the hand but stays "
                "kinematic — a released prop must turn dynamic "
                "and fall/settle under gravity, or it hovers",
                "on release, switch the prop to dynamic: it "
                "drops, lands with weight, and settles")
        if declared_end == "dynamic" and derived_end == "kinematic":
            add("warning", "physics.dynamic-held",
                f"shot {i + 1}: prop is dynamic while held — a "
                "held prop is kinematic (the hand drives it; "
                "gravity does not fight the grip)",
                "mark held props kinematic; dynamic begins at "
                "release")
        if declared_end is not None and declared_end not in BODY_TYPES:
            add("warning", "physics.body-type",
                f"shot {i + 1}: body_type {declared_end!r} is "
                f"not one of {BODY_TYPES}",
                "use dynamic, fixed or kinematic")
        if (fixed or declared_end == "fixed" or start.get("body_type") == "fixed") \
                and start and end \
                and start.get("position") != end.get("position"):
            add("error", "physics.fixed-moved",
                f"shot {i + 1}: fixed prop changed position "
                f"({start.get('position')!r} -> "
                f"{end.get('position')!r}) — a fixed body never "
                "moves; the camera and eyelines do the moving",
                "hold the fixed prop's state for the whole "
                "film, or reclassify it dynamic/kinematic")
    return findings

# ---------------------------------------------------------------------------
# Process packs: how the real activity actually goes.
# Each pack: detection cues (EN + ZH substrings), the process chain in
# prompt sentences, and the material-behaviour line for its matter.
# ---------------------------------------------------------------------------

PROCESS_PACKS: dict[str, dict] = {
    "makeup": {
        "label_en": "Makeup & grooming",
        "label_zh": "美妆理容",
        "cues": ["makeup", "blush", "powder puff", "foundation", "lipstick",
                 "eyeshadow", "mascara", "vanity", "cushion compact",
                 "化妆", "腮红", "粉扑", "粉底", "口红", "眼影", "梳妆"],
        "prep": ("Preparation: hair tucked behind the ear on the working "
                 "side so it cannot fall into the product; the free hand "
                 "holds a small round mirror up at face height, and her "
                 "eyes keep checking the reflection while she works."),
        "load": ("Tool loading: the puff is tapped twice into the compact "
                 "to load it, then tapped once on the compact edge to "
                 "knock off the excess — never pressed straight from a "
                 "full load onto skin."),
        "contact": ("Contact pattern: quick light pats, three to four small "
                    "taps along the cheekbone with the wrist turning the "
                    "puff slightly between taps; each tap makes a tiny "
                    "soft compression dimple in the cheek skin that "
                    "releases as the puff lifts. Pressed powder is matte "
                    "and dry: no powder cloud or dust escapes the puff "
                    "when it presses — the deposit is a thin matte veil "
                    "that slightly dulls the skin sheen exactly where "
                    "the puff touched, and loose powder only ever shows "
                    "as a faint smudge on the compact rim where the "
                    "excess was tapped off."),
        "build": ("Gradual build: the first pass is barely visible; colour "
                  "and coverage build over two to three passes, the puff "
                  "edge feathering the border upward so no edge line "
                  "ever shows."),
        "check": ("Check and adjust: she pauses, tilts her face toward "
                  "the mirror light to compare both sides, adds one "
                  "correcting tap where the colour is light, then "
                  "matches the other cheek with the same number of taps "
                  "so both sides carry the same weight."),
        "material": ("Material behaviour: blush lives under the skin "
                     "surface like natural blood colour — sheer, "
                     "rose-beige, low saturation, strongest at the "
                     "cheekbone centre and melting invisibly into the "
                     "surrounding skin; skin sheen and the travelling "
                     "highlight continue uninterrupted across it; "
                     "foundation evens tone where it is patted and "
                     "leaves the skin's own sheen on the nose bridge "
                     "and forehead."),
    },
    "cooking": {
        "label_en": "Cooking",
        "label_zh": "烹饪",
        "cues": ["cooking", "cook ", "frying", "stir-fry", "recipe", "kitchen",
                 "simmer", "bake", "做饭", "炒菜", "烹饪", "下厨", "煎", "炖"],
        "prep": ("Preparation: ingredients washed, cut and laid out in "
                 "small bowls within reach before the heat goes on; "
                 "sleeves pushed up, a towel over one shoulder."),
        "load": ("Tool handling: the pan is heated first and the oil "
                 "swirled to coat it; ingredients go in in order of "
                 "cooking time, never all at once."),
        "contact": ("Contact pattern: the spatula scrapes the pan bottom "
                    "so nothing sticks; steam bursts up when wet "
                    "ingredients hit the oil and settles as the water "
                    "cooks off; sizzling is loudest at first contact "
                    "and quiets as the surface dries."),
        "build": ("Gradual build: colour develops in stages — pale, then "
                  "golden at the edges, then deep where the heat is "
                  "strongest; sauce thickens slowly and coats the "
                  "spatula before it coats the food."),
        "check": ("Check and adjust: a taste from the spatula edge, a "
                  "pinch more salt, the heat lowered a notch, one "
                  "ingredient fished out and pressed to test doneness."),
        "material": ("Material behaviour: oil shimmers and runs to the "
                     "low side of the pan; steam condenses on cooler "
                     "surfaces; browning is uneven, deeper at contact "
                     "points, never a uniform colour wash."),
    },
    "drinks": {
        "label_en": "Drinks & coffee",
        "label_zh": "饮品咖啡",
        "cues": ["coffee", "espresso", "latte", "pour-over", "tea", "cocktail",
                 "brewing", "咖啡", "手冲", "拉花", "泡茶", "调酒"],
        "prep": ("Preparation: the cup is warmed first; beans weighed and "
                 "ground, grounds levelled with a tap of the portafilter "
                 "on the counter."),
        "load": ("Tool handling: water poured in a slow spiral from the "
                 "centre out, the kettle never lifted high enough to "
                 "splash; milk steamed until the pitcher is just too "
                 "hot to hold comfortably."),
        "contact": ("Contact pattern: the first pour blooms the grounds "
                    "and they swell and bubble before settling; foam "
                    "folds into the liquid in ribbons that thin as "
                    "they spread."),
        "build": ("Gradual build: colour deepens from pale gold to dark "
                  "as extraction runs; crema forms at the edges first "
                  "and closes toward the centre."),
        "check": ("Check and adjust: a sip from the spoon, the grind "
                  "adjusted one notch, the next pour slowed where the "
                  "stream ran thin."),
        "material": ("Material behaviour: liquid surfaces stay level "
                     "while the vessel moves; foam clings to the cup "
                     "wall above the liquid line; condensation beads "
                     "on cold glass and runs down in single drops."),
    },
    "crafts": {
        "label_en": "Crafts & repair",
        "label_zh": "手工维修",
        "cues": ["repair", "fixing", "woodwork", "sewing", "knitting",
                 "pottery", "painting a", "craft", "维修", "手工", "缝纫",
                 "木工", "陶艺", "修理"],
        "prep": ("Preparation: the workpiece is clamped or held steady "
                 "before any tool touches it; tools laid out in the "
                 "order they will be used, offcuts swept to one side."),
        "load": ("Tool handling: the tool is tested on a scrap edge "
                 "first; grip changes between the power stroke and "
                 "the finishing stroke."),
        "contact": ("Contact pattern: material comes off in small "
                    "amounts — shavings, dust, a thread pulling "
                    "through with slight resistance; the surface "
                    "changes where the tool passed and stays rough "
                    "where it has not."),
        "build": ("Gradual build: shape emerges over repeated passes; "
                  "early passes are rough and fast, later passes "
                  "slower and lighter; the finish is built in thin "
                  "layers, each left to settle before the next."),
        "check": ("Check and adjust: the work is held up to the light, "
                  "turned over, a thumb runs along the edge feeling "
                  "for burrs, and one spot gets an extra pass."),
        "material": ("Material behaviour: dust settles on horizontal "
                     "surfaces and on the worker's hands; fresh cuts "
                     "are lighter than weathered surfaces; glue and "
                     "paint skin over at the edges first."),
    },
    "instrument": {
        "label_en": "Musical instruments",
        "label_zh": "乐器演奏",
        "cues": ["piano", "guitar", "violin", "playing the", "musician",
                 "钢琴", "吉他", "小提琴", "演奏", "弹琴"],
        "prep": ("Preparation: a moment of tuning or settling — a string "
                 "checked, shoulders dropped, breath taken before the "
                 "first note."),
        "load": ("Tool handling: fingers find their positions by feel, "
                 "eyes on the music or the far wall, not staring at "
                 "the hands."),
        "contact": ("Contact pattern: strings vibrate visibly after "
                    "being struck and the vibration decays; keys and "
                    "pedals move with weight, the body swaying "
                    "slightly behind the beat rather than on it."),
        "build": ("Gradual build: the phrase grows from the first "
                  "tentative notes; dynamics rise through the body "
                  "before they rise in volume."),
        "check": ("Check and adjust: a wrong note is absorbed without "
                  "stopping; the player glances at the score at the "
                  "phrase turn and recovers the line."),
        "material": ("Material behaviour: polished wood and strings "
                     "catch the light only at grazing angles; "
                     "resonance shows in sympathetic shimmer on "
                     "untouched strings."),
    },
    "sports": {
        "label_en": "Sport & training",
        "label_zh": "运动训练",
        "cues": ["training", "workout", "running", "basketball", "football",
                 "tennis", "boxing", "训练", "跑步", "篮球", "足球",
                 "网球", "拳击", "健身"],
        "prep": ("Preparation: a short warm-up — joints rolled, breath "
                 "settled, stance tested with a small bounce before "
                 "the first real effort."),
        "load": ("Tool handling: grip and footing are set before force "
                 "is applied; the eyes fix the target before the "
                 "body commits."),
        "contact": ("Contact pattern: impact deforms briefly — ball "
                    "compresses, shoe sole grips and releases, dust "
                    "or chalk puffs at the contact point; follow-"
                    "through carries past the target."),
        "build": ("Gradual build: effort accumulates — breathing "
                  "deepens, sweat appears at the hairline first, "
                  "movements lose a fraction of their snap as "
                  "fatigue builds."),
        "check": ("Check and adjust: a glance at form between reps, "
                  "stance reset, one repetition done slower to "
                  "correct the line."),
        "material": ("Material behaviour: fabric darkens where sweat "
                     "reaches it; chalk and dust hang in the light "
                     "after impact and settle slowly."),
    },
    "gardening": {
        "label_en": "Gardening & plants",
        "label_zh": "园艺种植",
        "cues": ["garden", "planting", "watering", "pruning", "seedling",
                 "园艺", "种花", "浇水", "修剪", "盆栽"],
        "prep": ("Preparation: soil loosened and checked with a finger "
                 "for moisture before anything is planted or watered."),
        "load": ("Tool handling: the watering can is filled and carried "
                 "with both hands when full; shears are wiped between "
                 "cuts."),
        "contact": ("Contact pattern: water darkens the soil where it "
                    "lands and the dark patch spreads slowly outward; "
                    "leaves bounce back after being brushed and "
                    "settle with a lag."),
        "build": ("Gradual build: the soil surface changes from dry and "
                  "pale to dark and settled; drips keep falling from "
                  "leaf tips after the watering stops."),
        "check": ("Check and adjust: a leaf turned over to inspect the "
                  "underside, a stem straightened and firmed with "
                  "two fingers."),
        "material": ("Material behaviour: wet soil clings to tools and "
                     "fingertips; water beads on waxy leaves and runs "
                     "off matte ones; cut stems weep a clear bead."),
    },
    "painting": {
        "label_en": "Painting & drawing",
        "label_zh": "绘画",
        "cues": ["painting", "drawing", "sketching", "watercolour",
                 "watercolor", "canvas", "画画", "绘画", "素描", "水彩"],
        "prep": ("Preparation: colours mixed on the palette first and "
                 "tested on a corner; the brush rinsed and blotted "
                 "before the first stroke."),
        "load": ("Tool handling: the brush is loaded, then touched to "
                 "the palette edge to shed the excess; the hand "
                 "rests lightly, strokes come from the wrist and "
                 "shoulder, not the fingers alone."),
        "contact": ("Contact pattern: paint leaves the brush where "
                    "pressure is highest and thins where the stroke "
                    "lifts; wet edges stay glossy and darken as they "
                    "dry; paper buckles slightly where it gets wet."),
        "build": ("Gradual build: washes go down light and deepen in "
                  "layers; details arrive last, after the big shapes "
                  "have settled."),
        "check": ("Check and adjust: the artist steps back, squints, "
                  "turns the page, and softens one edge with a clean "
                  "damp brush."),
        "material": ("Material behaviour: pigment granulates and "
                     "settles into paper texture; colours bleed "
                     "further into wet areas than dry ones; dried "
                     "passages are matte where wet ones shone."),
    },
}

_GENERIC_PROCESS = {
    "prep": ("Preparation: the subject sets up before acting — tools "
             "and materials within reach, workspace cleared just "
             "enough, one small preparatory movement (a grip "
             "adjusted, a surface wiped, a stance tested)."),
    "load": ("Tool handling: the tool is loaded or readied and the "
             "excess shed before it touches the work; grip and "
             "posture change between the heavy and the fine parts "
             "of the task."),
    "contact": ("Contact pattern: the tool meets the material with "
                "visible physics — pressure deforms the surface "
                "briefly, material transfers where contact happens "
                "and only there, and the effect builds over repeated "
                "contacts rather than appearing complete at once."),
    "build": ("Gradual build: the result accumulates in stages — "
              "the first pass changes little, later passes deepen "
              "it; edges are worked last and feathered so no hard "
              "border shows."),
    "check": ("Check and adjust: the subject pauses to inspect the "
              "result from a second angle, compares sides or "
              "stages, and makes one small correcting pass before "
              "finishing."),
    "material": ("Material behaviour: surfaces keep their own sheen "
                 "and texture through the change; light reacts on "
                 "the worked area the same way it reacts on the "
                 "untouched area; dust, moisture or residue from "
                 "the work settles where physics puts it."),
}

_ANTI_FAKE_CLAUSES = (
    "Realism discipline: nothing is catalogue-perfect — the set is "
    "slightly untidy the way a used space is, with one scuffed or "
    "worn detail in frame; colour changes feather out with no "
    "visible edge and never sit on the surface as a flat patch; "
    "the light list is exhaustive — no light source appears that "
    "the list does not name; one single continuous frame throughout, "
    "no split screen, no panels, no duplicated figures; the "
    "subject's two sides are not mirror-identical — small natural "
    "asymmetry in expression, hair and posture.")

_COMPACT_REALISM = (
    "Realism: real process — prepare, load the tool and shed the "
    "excess, repeated light contacts that build the result "
    "gradually, pause to check and adjust, match both sides; "
    "material changes feather out with sheen continuous across "
    "them, contact briefly deforms the surface; set slightly "
    "untidy, light list exhaustive, one single frame, no split "
    "screen or duplicated figures.")


def detect_process(idea: str) -> str | None:
    """Return the process-pack key whose cues match the idea, else None."""
    low = (idea or "").lower()
    best, best_hits = None, 0
    for key, pack in PROCESS_PACKS.items():
        hits = sum(1 for cue in pack["cues"] if cue.lower() in low)
        if hits > best_hits:
            best, best_hits = key, hits
    return best


def process_chain(idea: str) -> dict:
    """The process sentences for this idea: pack or generic fallback."""
    key = detect_process(idea)
    if key:
        pack = PROCESS_PACKS[key]
        chain = {part: pack[part] for part in
                 ("prep", "load", "contact", "build", "check", "material")}
        chain["pack"] = key
        return chain
    chain = dict(_GENERIC_PROCESS)
    chain["pack"] = "generic"
    return chain


def realism_block(idea: str, style: str = "live",
                  compact: bool = False,
                  physics: dict | None = None) -> str:
    """Prompt block carrying the real-process staging for one shot.
    With ``physics`` (a physics_spec dict) the quantified physics
    sentence is appended; without it the block is unchanged."""
    if style == "anime":
        # Anime keeps its own grammar; only the process logic and
        # single-frame integrity carry over.
        if compact:
            return ("Realism: real process logic — prepare, repeated "
                    "contacts build the result gradually, check and "
                    "adjust; one single frame, no split panels.")
        chain = process_chain(idea)
        return ("Process realism (anime grammar, real logic): "
                + chain["contact"] + " " + chain["build"] + " "
                + chain["check"]
                + " One single continuous frame throughout, no "
                  "split screen, no panels, no duplicated figures.")
    if compact:
        block = _COMPACT_REALISM
    else:
        chain = process_chain(idea)
        parts = [chain["prep"], chain["load"], chain["contact"],
                 chain["build"], chain["check"], chain["material"]]
        block = ("Real process staging: " + " ".join(parts)
                 + "\n" + _ANTI_FAKE_CLAUSES)
    if physics:
        block += "\n" + physics_prompt_text(physics)
    return block


# ---------------------------------------------------------------------------
# The screen: nine signals + fake-tell penalties.
# ---------------------------------------------------------------------------

_CONTACT_RE = re.compile(
    r"press|pat|tap|touch|contact|stroke|sweep|scrape|rub|apply|"
    r"meets the|against (the|her|his|its)|贴|按压|轻拍|涂抹|接触", re.I)
_PROP_RE = re.compile(
    r"puff|brush|spatula|knife|tool|compact|pan|kettle|shears|"
    r"粉扑|刷|刀|工具|粉饼", re.I)
_BUILD_RE = re.compile(
    r"gradual|builds|build up|layer|pass(es)?\b|barely visible|"
    r"first pass|stages|deepens|accumulat|渐进|逐步|一层|慢慢", re.I)
_CHECK_RE = re.compile(
    r"mirror|check|compare|adjust|correct|inspect|second pass|"
    r"step(s)? back|镜子|检查|对比|调整|修正", re.I)
_MATERIAL_RE = re.compile(
    r"feather|melts? (into|invisibly)|sheen (continue|across)|"
    r"under the skin|blood colour|compression dimple|"
    r"no visible edge|settles where|羽化|融进|光泽连续", re.I)
_SYMMETRY_RE = re.compile(
    r"other (cheek|side|hand)|both sides|match(es|ing)? the|"
    r"symmetr|另一侧|两边|对称", re.I)
_SET_RE = re.compile(
    r"untidy|scuffed|worn|dust|lived-in|slightly (messy|untidy)|"
    r"凌乱|磨损|灰尘|生活气", re.I)
_LIGHT_RE = re.compile(
    r"light list|exhaustive|no (other|extra) (light|fill)|"
    r"only .*light|光源清单|没有.*光源", re.I)
_WEIGHT_RE = re.compile(
    r"compression|deforms|lag|inertia|breath|settle|"
    r"压缩|惯性|呼吸|沉降", re.I)

_SPLIT_RE = re.compile(
    r"split[- ]screen|triptych|collage|side[- ]by[- ]side panels|"
    r"three panels|分屏|三联|拼贴", re.I)
_PERFECT_SET_RE = re.compile(
    r"perfectly arranged|pristine display|catalogue[- ]perfect|"
    r"showroom|flawless display|整齐陈列|完美无瑕的陈列", re.I)
_INSTANT_RE = re.compile(
    r"instantly (transform|becomes|turns)|suddenly (perfect|complete)|"
    r"in one (press|touch|stroke) (it|the|her|his)|"
    r"瞬间(变|完成)|一下子就", re.I)
_PATCH_RE = re.compile(
    r"saturated (pink|red) (patch|block)|painted[- ]on|"
    r"flat (colour|color) (patch|block)|色块|贴上去的", re.I)
# Pressed powder is matte: a puff press releases no visible dust.
# A powder plume at contact is a physics error viewers catch.
_POWDER_CLOUD_RE = re.compile(
    r"(powder|dust) (cloud|plume|burst|puff of)|cloud of (powder|dust)|"
    r"wisp of (powder|dust)|粉尘(飞|飘|扬)|粉末飞散", re.I)

# (name, pattern, repair sentence). A check only applies when its
# trigger is present in the text/idea; inapplicable checks are
# reported as such instead of silently passed.
_REALISM_CHECKS = [
    ("prop contact stated", _CONTACT_RE,
     "Contact: the tool meets the surface with visible contact — "
     "pressure briefly deforms the surface and material transfers "
     "only where contact happens."),
    ("gradual build", _BUILD_RE,
     "Gradual build: the result accumulates over repeated light "
     "passes; the first pass changes little, edges feather out."),
    ("check-and-adjust loop", _CHECK_RE,
     "Check and adjust: the subject pauses to inspect the result, "
     "compares both sides, and makes one small correcting pass."),
    ("material behaviour", _MATERIAL_RE,
     "Material behaviour: colour and finish feather out with no "
     "visible edge; sheen and highlight continue uninterrupted "
     "across the worked area."),
    ("symmetry completion", _SYMMETRY_RE,
     "Symmetry: the other side is matched with the same number of "
     "passes so both sides carry the same weight."),
    ("lived-in set detail", _SET_RE,
     "Set: slightly untidy the way a used space is, one scuffed "
     "or worn detail in frame, dust settled where physics puts it."),
    ("light discipline", _LIGHT_RE,
     "Light discipline: the light list is exhaustive; no light "
     "source appears that the list does not name."),
    ("motion weight", _WEIGHT_RE,
     "Motion weight: contact briefly compresses the surface, "
     "hair and cloth lag behind each movement, every action "
     "settles with an exhale."),
]

_PENALTIES = [
    ("split-screen wording", _SPLIT_RE, 25),
    ("catalogue-perfect set", _PERFECT_SET_RE, 15),
    ("instant transformation", _INSTANT_RE, 15),
    ("painted-on patch wording", _PATCH_RE, 15),
    ("powder cloud from a matte puff", _POWDER_CLOUD_RE, 15),
]


def realism_score(text: str, idea: str = "") -> dict:
    """Heuristic realism screen for one prompt.

    Eight positive signals share 100 points; fake-tell phrasing
    subtracts. ``prop contact`` and ``symmetry`` only apply when
    the prompt/idea actually involves a tool or a one-sided
    action — inapplicable signals are excluded from the
    denominator and named in ``inapplicable`` rather than counted
    as passes.
    """
    haystack = f"{idea}\n{text}"
    has_prop = bool(_PROP_RE.search(haystack))
    one_sided = bool(re.search(
        r"cheek|one side|left|right|单侧|一侧|左|右", haystack, re.I))
    hits, misses, inapplicable = [], [], []
    applicable = 0
    for name, pat, _sentence in _REALISM_CHECKS:
        if name == "prop contact stated" and not has_prop:
            inapplicable.append(name)
            continue
        if name == "symmetry completion" and not one_sided:
            inapplicable.append(name)
            continue
        applicable += 1
        (hits if pat.search(text) else misses).append(name)
    base = round(100 * len(hits) / applicable) if applicable else 100
    penalty = 0
    for name, pat, cost in _PENALTIES:
        # A penalty pattern inside a negation ("no split screen")
        # is the guardrail working, not a fake tell.
        for m in pat.finditer(text):
            window = text[max(0, m.start() - 24):m.start()].lower()
            if any(neg in window for neg in
                   ("no ", "not ", "never", "nothing", "without")):
                continue
            penalty += cost
            misses.append(name)
            break
    score = max(0, min(100, base - penalty))
    return {"score": score, "max": 100, "hits": hits, "misses": misses,
            "inapplicable": inapplicable, "base_score": base,
            "penalty": penalty, "pack": detect_process(haystack) or "generic"}


_COMPACT_REPAIRS = {
    "prop contact stated":
        "Contact: the tool touches the surface, pressure dimples it briefly.",
    "gradual build":
        "Build: result accumulates over repeated light passes, edges feathered.",
    "check-and-adjust loop":
        "Check: pause, compare both sides, one correcting pass.",
    "material behaviour":
        "Material: colour feathers out, sheen continues across it, no edge line.",
    "symmetry completion":
        "Symmetry: the other side matched with the same passes.",
    "lived-in set detail":
        "Set: slightly untidy, one scuffed detail, dust settled naturally.",
    "light discipline":
        "Light list exhaustive: no source beyond the named lights.",
    "motion weight":
        "Weight: contact compresses, cloth lags, actions settle with breath.",
}


def realism_repairs(misses: list[str], compact: bool = False) -> list[str]:
    """Repair sentences for the named realism misses."""
    by_name = {name: sentence for name, _pat, sentence in _REALISM_CHECKS}
    if compact:
        return [_COMPACT_REPAIRS[name] for name in misses
                if name in _COMPACT_REPAIRS]
    return [by_name[name] for name in misses if name in by_name]
