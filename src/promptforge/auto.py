"""One line in, a shootable production package out — `promptforge auto`.

v1.4 folds every discipline the project learned the hard way into one
deterministic pipeline, so a single sentence becomes a complete,
machine-checked production package instead of one prompt:

1. genre resolution (explicit > detected > cue table > healing),
2. a storyboard with the @C01 identity lock, the start/end state
   chain, 50% action cut points and the SNAP snapshot chain
   (core.make_storyboard),
3. one generation prompt per shot — five-stage structure, the shot
   card's light list and imperfection families (lights placed before
   defects, because almost every defect is caused by light), the
   storyboard's own camera/state/cut-point contract, the expression
   discipline (calm faces; "laughing" in a prompt becomes a
   full-frame grin), and Tier-0 aesthetic sentences (light direction,
   colour relation, eye-trace first landing point),
4. a narrative beat layer (v1.7): the board carries a story spine
   (want/need/obstacle/stakes/turn, opening/final mirror, hook
   contract) and per-shot roles with value charges; N1-N5 rules
   score it 0-100 and Error findings block delivery in the MANIFEST;
5. a lint -> repair loop per shot: lint_prompt scores the 18-item
   checklist; missing items get a targeted repair sentence; at most
   three rounds, and anything still short is reported, not hidden,
6. the edit contract as data (edit-decisions.json): cut 0.3-0.5s
   after the action climax with 0.3s of tail residue, seam tiers,
   J/L sound bridges, two-pass loudness to -14 LUFS / -1.5 dBTP,
   and a grade chosen by genre mood (fresh genres stay neutral
   6500K — a warm grade on a blue-white seaside scene is a yellow
   cast, learned from a rejected cut),
6. an audio plan (dialogue shots generate native synced speech with
   the line written verbatim and a young voice; silent shots keep
   production audio), a QC checklist with the four-level verdict
   contract, preview + share-card HTML, and a MANIFEST that records
   every score and every known limit.

Everything is local, deterministic and zero-dependency: the same
input produces byte-identical files. Structure and parameters are
learned from the projects credited in CHANGELOG.md; the wording is
our own.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from .character import make_action_signature, signature_to_text
from .cinematic import GENRE_PACKS, _BEAUTY_GENRES, build_cinematic_prompt, lint_prompt
from .core import detect_genre, make_storyboard, state_to_text, to_markdown
from .fixprompt import _strip_filler
from .realism import (REALISM_THRESHOLD, realism_block, realism_repairs,
                      realism_score)
from .shotcard import build_shot_card, shot_card_to_text

MODELS = ("generic", "seedance", "kling", "veo", "sora")
STYLES = ("live", "anime")

# Genre resolution cues, tried in order when detect_genre finds no
# keyword hit. Travel before kids: a seaside ride is a travel shot
# even when children are in it.
_GENRE_CUES: list[tuple[str, tuple[str, ...]]] = [
    ("dance", ("dance", "dancing", "ballet", "choreography", "k-pop",
               "kpop", "跳舞", "舞蹈", "芭蕾")),
    ("epic", ("sword", "duel", "battle", "warrior", "fight", "war ",
              "knight", "剑", "战斗", "决斗")),
    ("travel", ("sea", "beach", "coast", "ocean", "japan", "journey",
                "trip", "bicycle", "ride", "riding", "lighthouse",
                "海", "骑", "旅行", "日本")),
    ("kids", ("kid", "child", "children", "boy", "girl", "school",
              "playground", "小男孩", "小女孩", "孩子")),
    ("romance", ("love", "couple", "kiss", "wedding", "恋", "情侣")),
    ("food", ("cook", "kitchen", "recipe", "restaurant", "吃", "美食")),
    ("sports", ("run", "race", "football", "basketball", "跑", "比赛")),
    ("drama", ("短剧", "逆袭", "霸总", "豪门", "short drama", "micro drama")),
    ("wuxia", ("武侠", "江湖", "侠客", "古装", "剑客", "wuxia", "swordsman")),
    ("history", ("三国", "历史", "古代", "朝代", "将军", "dynasty", "ancient china")),
    ("pets", ("宠物", "猫咪", "狗狗", "萌宠", "kitten", "puppy", "cat", "dog")),
    ("asmr", ("解压", "助眠", "白噪音", "asmr", "satisfying")),
    ("beauty", ("美妆", "化妆", "穿搭", "护肤", "makeup", "skincare", "outfit")),
    ("fitness", ("健身", "瑜伽", "减肥", "workout", "gym", "yoga")),
    ("knowledge", ("口播", "干货", "观点", "认知", "talking head", "explainer")),
    ("mystery", ("悬疑", "推理", "案件", "线索", "凶手", "whodunit", "mystery")),
    ("scifi", ("科幻", "太空", "星舰", "外星", "sci-fi", "spaceship")),
    ("home", ("家居", "装修", "房间改造", "软装", "renovation", "makeover")),
    ("cars", ("汽车", "驾驶", "赛车", "跑车", "driving", "automotive")),
    ("music", ("音乐", "歌曲", "歌手", "乐队", "music video", "singer")),
    ("nature", ("自然", "野生", "森林", "雪山", "极光", "wildlife", "forest")),
    ("workplace", ("职场", "办公室", "上班", "打工人", "workplace", "office life")),
    ("gaming", ("游戏", "电竞", "开黑", "gaming", "esports", "gameplay")),
]

# Grade by genre mood (v1.4): fresh genres must stay clean and
# neutral; warm grades are reserved for nostalgic material; gritty
# genres take contrast. Learned from a seaside cut rejected for a
# yellow cast.
_FRESH_GENRES = {"travel", "healing", "kids", "romance", "comedy",
                 "education", "food", "sports", "product", "tech", "dance",
                 "drama", "pets", "asmr", "beauty", "fitness", "knowledge", "home", "cars", "music", "nature", "workplace", "gaming"}
_WARM_GENRES = {"documentary", "history", "wuxia"}
_GRITTY_GENRES = {"noir", "horror", "cyberpunk", "epic", "mystery", "scifi"}

EXPRESSION_LINE = ("Expressions: natural calm expressions, soft gentle "
                   "smiles, eyes on the subject and the scene; "
                   "no laughing, no grinning, no looking at camera.")

_DIALOGUE_CUES = re.compile(
    r"dialogue|speaks?|speaking|talks?|talking|says?|conversation|"
    r"对白|对话|说话|问候", re.I)
_QUOTED = re.compile(r"[\"“]([^\"”]{2,120})[\"”]")

# Targeted repairs for the lint -> fix loop: one sentence per missing
# checklist item, written to satisfy that item's own test.
_REPAIRS = {
    "real camera body named": "Shot on an ARRI Alexa film camera.",
    "lens named": "Cooke anamorphic lens.",
    "focal length + aperture": "85mm at f/2.0.",
    "imperfections described":
        "Small true details kept: scuffed edges, dust drifting in the light.",
    "per-second / per-shot beats": "Shot 1 (0-3s) opens the action.",
    "camera movement rule":
        "Camera rules: one single continuous shot, breath-like handheld float.",
    "empty / quiet ending": "Ending: just the empty frame settling, no dialogue.",
    "audio rule": "Audio: production audio only, no score.",
    "no-readable-text guardrail":
        "Guardrails: no readable text, no logos, no watermark.",
    "aspect ratio declared": "Frame: 16:9 widescreen.",
    "camera imperfections kept (focus/exposure/grain)":
        "Camera imperfections kept in: focus breathing and slight exposure drift.",
    "style exclusions listed":
        "Style exclusions: not anime, not a game render.",
    "action cut points stated (non-final beats)":
        "Cut point: the action is cut at 40% of the movement, inside the 33-50% window.",
    "negatives named as elements, not instructions":
        "Guardrails: no readable text, no logos, no watermark, no text artifacts.",
    "explicit end state + chained start state":
        "Start state: continuous from SNAP-00, same posture and breath. "
        "End state: holds on the final frame.",
    "composition anchor is the subject's own shape":
        "Composition anchor: the subject's own shape carries the line — "
        "the natural curve of the subject itself, never an imposed silhouette.",
    "material-motion rule (moving matter moves; fast-cut stills ≤0.6s)":
        "Motion rule: fire, smoke, water, hands and animals keep moving; "
        "only porcelain, paper, cloth and stone may hold still, and no "
        "still shot runs longer than 0.6s in fast-cut passages.",
}

_AESTHETIC_CHECKS = [
    ("light direction stated",
     re.compile(r"frame-(left|right)|backlight|window light|light from|"
                r"sunlight from|key light", re.I),
     "Light direction: clean key light from high frame-left, hard shadows."),
    ("colour relation stated",
     re.compile(r"palette|warm highlights|cool shadows|blue and white|"
                r"teal|complementary|colour relation|color relation", re.I),
     "Colour relation: cool blue shadows against warm white highlights, "
     "one dominant hue family."),
    ("eye-trace first landing point",
     re.compile(r"eye (lands|trace)|first read|leads the eye|"
                r"eye lands first", re.I),
     "Eye trace: the eye lands first on the subject's face, then follows "
     "the movement direction."),
    ("composition anchor",
     re.compile(r"rule of thirds|leading line|foreground|negative space|"
                r"frame edge", re.I),
     "Composition: subject on a rule-of-thirds line, foreground element "
     "at the frame edge for depth."),
    ("concrete detail count",
     re.compile(r"scuffed|dust|wrinkled|chipped|fingerprint|stain|"
                r"scratch|worn", re.I),
     "Concrete details: a scuffed surface, dust in the light path, one "
     "worn edge catching the key light."),
]


def resolve_genre(idea: str, genre: str | None = None) -> str:
    """Explicit genre > detected > cue table > healing."""
    if genre:
        if genre not in GENRE_PACKS:
            raise ValueError(
                f"genre must be one of {sorted(GENRE_PACKS)}, got {genre!r}")
        return genre
    detected, _ = detect_genre(idea)
    if detected in GENRE_PACKS:
        return detected
    low = idea.lower()
    for name, cues in _GENRE_CUES:
        if any(cue in low for cue in cues):
            return name
    return "healing"


def grade_plan(genre: str) -> dict:
    """Post grade chosen by genre mood, as data for the edit contract."""
    if genre in _FRESH_GENRES:
        return {
            "mood": "fresh",
            "white_balance_kelvin": 6500,
            "instruction": ("neutral daylight white balance (6500K); clean "
                            "blue-white palette; no warm yellow cast; "
                            "protect skin tones"),
            "chain": ["white balance 6500K", "gentle S-curve",
                      "vibrance +0.20", "limiter 16-235",
                      "fine grain (per-frame)", "light vignette"],
        }
    if genre in _WARM_GENRES:
        return {
            "mood": "nostalgic",
            "white_balance_kelvin": 5600,
            "instruction": ("warm nostalgic grade (5600K); soft highlight "
                            "roll-off; lived-in colour"),
            "chain": ["white balance 5600K", "S-curve with highlight roll-off",
                      "warm split tone", "limiter 16-235",
                      "film grain (per-frame)", "vignette"],
        }
    return {
        "mood": "gritty",
        "white_balance_kelvin": 6000,
        "instruction": ("high-contrast grade; cool shadows, controlled "
                        "highlights; texture kept, not polished out"),
        "chain": ["white balance 6000K", "strong S-curve",
                  "teal-orange split tone (capped)", "limiter 16-235",
                  "grain stronger in shadows", "vignette"],
    }


# --- Vividness layer (v1.4 quality charter) --------------------------
# Characters must never read as stiff mannequins: every shot carries
# signs of life — breathing, blinking, catchlights, secondary motion
# in hair and cloth, light reacting on skin and materials, and the
# six-field action signature so the character moves like one person
# across every cut. Static wording is temporalized: "standing still"
# becomes weight shifting and cloth moving, because a frozen pose is
# the fastest route to a dead frame.

_STATIC_REWRITES = [
    (re.compile(r"\bstanding still\b", re.I),
     "standing with weight shifting gently, cloth moving in the air"),
    (re.compile(r"\bfrozen pose\b", re.I),
     "a held moment with breath and hair still moving"),
    (re.compile(r"\bmotionless\b", re.I), "quiet but breathing, micro-movements alive"),
    (re.compile(r"\bstatic pose\b", re.I),
     "a settled pose with shoulders rising and falling with breath"),
    (re.compile(r"\bstaring blankly\b", re.I),
     "gaze alive, eyes refocusing with small natural saccades"),
]


def temporalize(text: str) -> str:
    """Rewrite static descriptions into living ones."""
    for pat, replacement in _STATIC_REWRITES:
        text = pat.sub(replacement, text)
    return text


_LIFE_LINES_LIVE = (
    "Signs of life: chest rising and falling with natural breathing, "
    "natural blinking, a bright catchlight in each eye, hair strands "
    "and cloth moving with secondary motion from wind and inertia, "
    "light passing through skin with a subtle flush of blood colour, "
    "small movements in fingers, shoulders and neck between actions.")
_LIFE_LINES_ANIME = (
    "Signs of life: breathing shown in soft shoulder movement, natural "
    "blinking with bright anime eye highlights, hair in flowing locks "
    "moving with secondary motion, cloth fluttering with inertia, "
    "small lively movements in hands and head between actions.")
_SIGNATURE_SHORT = ("Action signature: weight low in the hips; force "
                    "feet->hips->torso->limbs; speed gathers slow, "
                    "releases fast, settles soft; right side leads; "
                    "breath drives the motion; settles with an exhale, "
                    "shoulders dropping, gaze lifting last.")

_VIVIDNESS_CHECKS_LIVE = [
    ("breathing", re.compile(r"breath", re.I),
     "Breathing: chest and shoulders rise and fall naturally throughout."),
    ("blinking / eye life", re.compile(r"blink|catchlight|saccade", re.I),
     "Eyes: natural blinking and a bright catchlight in each eye."),
    ("secondary motion", re.compile(r"secondary motion|hair strands|cloth moving|flutter", re.I),
     "Secondary motion: hair strands and cloth keep moving with wind and inertia."),
    ("skin light reaction", re.compile(r"through skin|blood colour|translucen|flush", re.I),
     "Skin: light passes through skin at the edges with a subtle flush of blood colour."),
    ("micro-movement", re.compile(r"micro|small movements|fingers|shoulders", re.I),
     "Micro-movement: fingers, shoulders and neck keep small natural movements."),
    ("action signature", re.compile(r"action signature|centre of gravity|force sequence", re.I),
     _SIGNATURE_SHORT),
]
_VIVIDNESS_CHECKS_ANIME = [
    ("breathing", re.compile(r"breath", re.I),
     "Breathing: soft shoulder movement shows each breath."),
    ("anime eye highlights", re.compile(r"eye highlights|blink", re.I),
     "Eyes: natural blinking with bright anime eye highlights."),
    ("secondary motion", re.compile(r"secondary motion|flowing locks|flutter", re.I),
     "Secondary motion: hair in flowing locks and cloth flutter with inertia."),
    ("cel light reaction", re.compile(r"cel shading|two-tone|hard shadows", re.I),
     "Light: cel shading with clean two-tone hard shadows reacting to the key light."),
    ("micro-movement", re.compile(r"micro|small .*movements|squash", re.I),
     "Micro-movement: small lively hand and head movements, slight squash-and-stretch on accents."),
    ("action signature", re.compile(r"action signature|centre of gravity|force sequence", re.I),
     _SIGNATURE_SHORT),
]

VIVIDNESS_THRESHOLD = 80


_MOTION_EASING_RE = re.compile(
    r"ease-out|ease-in|easing|cubic-bezier|spring|overshoot|"
    r"motion design|personality", re.I)
_MOTION_CRAFT_RE = re.compile(
    r"anticipation|follow-through|follow through|secondary motion|"
    r"squash|stretch|trailing|inertia", re.I)
_MOTION_LINEAR_RE = re.compile(
    r"\blinear\b[^.]{0,40}\b(motion|movement|move|pan|tracking|"
    r"easing|speed)\b|\bconstant[- ]speed\b", re.I)


def vividness_score(text: str, style: str = "live") -> dict:
    """Heuristic life-signs screen: six signals, ~17 points each,
    plus a motion-design adjustment (v2.1): quantified timing
    language earns up to +10, linear spatial movement costs 10.
    The base screen and its 100-point ceiling are unchanged."""
    checks = _VIVIDNESS_CHECKS_ANIME if style == "anime" else _VIVIDNESS_CHECKS_LIVE
    hits, misses = [], []
    for name, pat, _sentence in checks:
        (hits if pat.search(text) else misses).append(name)
    base = round(100 * len(hits) / len(checks))
    bonus = 0
    if _MOTION_EASING_RE.search(text):
        bonus += 5
        hits.append("motion easing")
    else:
        misses.append("motion easing")
    if _MOTION_CRAFT_RE.search(text):
        bonus += 5
        hits.append("motion craft")
    else:
        misses.append("motion craft")
    penalty = 10 if _MOTION_LINEAR_RE.search(text) else 0
    if penalty:
        misses.append("linear spatial movement")
    score = max(0, min(100, base + bonus - penalty))
    return {"score": score, "max": 100, "hits": hits, "misses": misses,
            "base_score": base, "motion_bonus": bonus,
            "motion_penalty": penalty}


_MOTION_TIMING_LINE = (
    "Motion timing: ease-out entrances and ease-in exits with a "
    "small anticipation before each main move, follow-through "
    "trailing 50–100 ms, exits at 65–75% of entrance time; no "
    "linear spatial movement.")


def _vividness_block(style: str, compact: bool = False,
                     signature: dict | None = None) -> str:
    if compact:
        return (_SIGNATURE_SHORT + " Breathing, blinking, catchlights, "
                "hair and cloth secondary motion, skin light flush, "
                "micro-movements throughout. " + _MOTION_TIMING_LINE)
    life = _LIFE_LINES_ANIME if style == "anime" else _LIFE_LINES_LIVE
    return (life + "\nAction signature: "
            + signature_to_text(signature or make_action_signature())
            + ".\n" + _MOTION_TIMING_LINE)


_ANIME_BLOCK = (
    "Anime style: clean line art, cel shading with two-tone hard shadows, "
    "bright anime eye highlights, hair in flowing locks, bright anime sky "
    "with layered clouds and sparkling light, slight squash-and-stretch on "
    "accents, sakuga-smooth flowing motion. Guardrails add: no "
    "photorealistic skin, no 3D render look, no live-action texture.")

_CLOSEUP_BLOCK_LIVE = (
    "Beauty close-up (generate at this framing, not a later crop): "
    "85mm at f/1.4, face fills the frame, bright catchlights, skin "
    "translucent where light passes, individual hair strands sharp at "
    "the edges, shallow depth of field dissolving the background; "
    "beauty from light and translucency, not from pore detail.")
_CLOSEUP_BLOCK_ANIME = (
    "Beauty close-up (generate at this framing, not a later crop): "
    "85mm at f/1.4 framing, face fills the frame, large bright anime "
    "eye highlights, clean line art on hair strands, cel shading with "
    "a soft rim light, shallow depth of field dissolving the background.")


def _closeup_shot_index(board: dict) -> int:
    """The emotion-peak shot gets the beauty close-up: the middle
    shot of the film (never the opening hook or the final settle
    when the film has three or more shots)."""
    shots = board["shots"]
    if len(shots) <= 2:
        return shots[-1]["index"]
    return shots[len(shots) // 2]["index"]


def aesthetic_score(text: str) -> dict:
    """Tier-0 zero-dependency aesthetic screen for one prompt.

    Five binary signals (light direction, colour relation, eye-trace
    first landing point, composition anchor, concrete details),
    20 points each. A screen, not a verdict: pure aesthetic
    predictors predict human choice at ~57%, so this score only
    catches prompts that name no light, no colour relation and no
    landing point at all.
    """
    hits, misses = [], []
    for name, pat, _sentence in _AESTHETIC_CHECKS:
        (hits if pat.search(text) else misses).append(name)
    return {"score": 20 * len(hits), "max": 100, "hits": hits, "misses": misses}


def _repair(text: str, missing: list[str]) -> str:
    additions = [_REPAIRS[name] for name in missing if name in _REPAIRS]
    if "no empty aesthetic filler words" in missing:
        text = _strip_filler(text)
    if additions:
        text = text.rstrip() + "\n" + "\n".join(additions)
    return text


def _lint_fix_loop(text: str, rounds: int = 3) -> tuple[str, dict, int]:
    """Lint, repair missing items, re-lint. Returns (text, report, rounds_used)."""
    report = lint_prompt(text)
    used = 0
    while report["score"] < report["max"] and used < rounds:
        text = _repair(text, report["missing"])
        report = lint_prompt(text)
        used += 1
    return text, report, used


def generation_seconds(shot_seconds: float, model: str) -> int:
    """Per-generation duration snapped to the model's capability card:
    allowed-duration lists snap to the nearest documented length,
    max-duration caps clamp, everything else rounds."""
    seconds = max(4, int(round(shot_seconds)))
    if model == "generic":
        return seconds
    from .dialects import capability_card
    limits = capability_card(model)["hard_limits"]
    allowed = limits["allowed_durations"]
    if allowed:
        return min(allowed, key=lambda a: (abs(a - seconds), a))
    if limits["max_seconds"]:
        return max(limits["min_seconds"] or 4, min(seconds, limits["max_seconds"]))
    return seconds


def _shot_prompt(idea: str, genre: str, aspect: str, shot: dict,
                 total_shots: int, card: dict, dialogue_line: str | None,
                 model: str = "generic", style: str = "live",
                 closeup: bool = False,
                 board: dict | None = None,
                 reference=None) -> str:
    duration = generation_seconds(shot["seconds"], model)
    clean_idea = temporalize(_strip_filler(idea))
    board = board or {}
    # Board contracts (v1.5): the storyboard's signature, prop chain,
    # dance identity and continuation locks are authoritative; the
    # cinematic base is built with the same values so the two halves
    # of the prompt never argue.
    signature = board.get("action_signature")
    prop_lock = board.get("prop_lock") or {}
    prop_label = prop_lock.get("label") or "the signature prop"
    from .core import prop_lock_line as _prop_line
    states = [{"start": s.get("start_prop_state") or {},
               "end": s.get("end_prop_state") or {}}
              for s in board.get("shots", [])] or [shot]
    shot_prop_line = _prop_line(prop_label, bool(prop_lock.get("fixed")),
                                states, shot["index"] - 1) \
        if shot.get("start_prop_state") else ""
    dance = board.get("dance")
    dance_cont = None
    if dance:
        dance_cont = {"dance": {"style": dance["style"],
                                "tempo": dance["tempo"]},
                      "dance_bars": dance["bars"] - total_shots}
    is_continuation = bool(board.get("continuity"))
    if is_continuation and board.get("character_lock"):
        character = (f"the same character as the previous segment's final "
                     f"frame ({board['character_lock']}); identical face, "
                     "hair, outfit and age in every shot, the character "
                     "design fixed and unchanged")
    else:
        character = (f"the character from the idea — {clean_idea}; "
                     "outfit, hairstyle and features fixed for the whole film")
    # Kling's 2500-character ceiling: use the single-shot variant
    # (one beat, ~2300 chars) without the long identity-lock paragraph
    # instead of the full three-beat prompt, plus a compact appendix.
    base = build_cinematic_prompt(
        clean_idea, genre=genre, duration=duration, aspect=aspect,
        character=None if model == "kling" else character,
        dialogue=[dialogue_line] if dialogue_line else None,
        shot=((shot["index"] - 1) % 3) + 1 if model == "kling" else None,
        prop=None if prop_label == "the signature prop" else prop_label,
        prop_fixed=bool(prop_lock.get("fixed")),
        signature_override=signature,
        prop_state_line=shot_prop_line if model == "kling" else None,
        dance_cont=dance_cont,
        compact_locks=model == "kling",
        reference=reference)
    lights = card["lights"]
    defects = "; ".join(
        f"{d['label']}: {' '.join(d['sentences'])}" for d in card["defects"])
    if model == "kling":
        # Short lines, most expendable last: the 2500-char trim drops
        # trailing lines, so expression/state discipline sits early.
        lines = [base]
        # State/cut discipline first: the char trim drops trailing
        # lines, and this line carries two lint items.
        lines.append(
            f"Start state: continuous from {shot['start_snapshot_id']}. "
            f"End state: holds on the final frame. "
            f"Cut point: cut at {shot['cut_point']['progress_pct']}% of the movement.")
        # Realism discipline sits early too: the char trim drops
        # trailing lines, and fake-tell prevention must survive it.
        lines.append(realism_block(idea, style, compact=True))
        from .narrative import narrative_prompt_line as _nline
        if _nline(shot):
            lines.append(_nline(shot))
        if dance and shot.get("choreography"):
            ch = shot["choreography"]
            lines.append(
                f"Dance: {dance['style_label']}, bar {ch['bar']} counts 1-8 — "
                f"{ch['phrase'].split(',')[0]}; cut lands on the musical "
                "accent. Complete limbs, five fingers, no reversed feet, "
                "no floating.")
        if is_continuation:
            lines.append(
                f"Reference frame: generate image-to-video from the "
                f"previous segment's final frame "
                f"({board['continuity']['from_snapshot_id']}); same "
                "character, same light, action continuous.")
        if genre in _BEAUTY_GENRES:
            lines.append("Expressions: calm; no laughing, no grinning, "
                         "no looking at camera.")
        lines.append(_vividness_block(style, compact=True))
        if closeup:
            lines.append("Beauty close-up: 85mm at f/1.4, face fills "
                         "the frame, catchlights, shallow depth of field.")
        lines.append(
            f"Lights: key light from frame-left. Imperfections: "
            f"{', '.join(d['label'] for d in card['defects'])}.")
        lines.append("Eye lands first on the subject's face.")
    else:
        lines = [
            f"Shot {shot['index']} of {total_shots} — {shot['beat']} "
            f"({shot['start']:.0f}-{shot['end']:.0f}s), camera: {shot['camera']}. "
            f"Snapshots: opens on {shot['start_snapshot_id']}, "
            f"ends on {shot['end_snapshot_id']}.",
            base,
            f"Light list (placed before defects): setting — {lights['setting']} "
            f"Key light: {lights['key']} Point sources: "
            f"{'; '.join(lights['points'])}. Fill: {lights['fill']}.",
            f"Imperfection list: {defects}.",
            f"Start state: {state_to_text(shot['start_state'])}. "
            f"End state: {state_to_text(shot['end_state'])}. "
            f"Cut point: {shot['cut_point']['action']} is cut at "
            f"{shot['cut_point']['progress_pct']}%; next viewpoint: "
            f"{shot['cut_point']['next_viewpoint']}; "
            f"{shot['cut_point']['resume_point']}.",
        ]
        from .narrative import narrative_prompt_line as _nline
        if _nline(shot):
            lines.append(_nline(shot))
        if shot_prop_line:
            lines.append(shot_prop_line)
        if dance and shot.get("choreography"):
            ch = shot["choreography"]
            acc = shot["cut_point"].get("musical_accent", {})
            lines.append(
                f"Choreography contract: bar {ch['bar']} counts 1-8 — "
                f"{ch['phrase']}; musical accent at {acc.get('time_s')}s "
                "closes the shot, cut and downbeat one event.")
        if is_continuation:
            lines.append(
                f"Reference frame: generate this segment image-to-video, "
                f"using the previous segment's final frame "
                f"({board['continuity']['from_snapshot_id']}) as the input "
                "image; match its faces, outfits, light direction and "
                "colour exactly — the action extends from that frame, the "
                "scene continuous and unrestarted.")
        if genre in _BEAUTY_GENRES:
            lines.append(EXPRESSION_LINE)
    if dialogue_line:
        from .voice import direct_line, voice_spec
        _vd = direct_line(dialogue_line, beat=shot.get("beat", ""))
        lines.append(
            f"Dialogue (native synced speech): \"{dialogue_line}\" — "
            f"{voice_spec(_vd)}; "
            "the non-speaking character's mouth stays closed.")
    if style == "anime" and model != "kling":
        lines.append(_ANIME_BLOCK)
    if model == "kling" and style == "anime":
        lines.append("Anime: cel shading, two-tone hard shadows, anime "
                     "eye highlights, flowing hair locks; no "
                     "photorealistic skin, no 3D render look.")
    if closeup and model != "kling":
        lines.append(_CLOSEUP_BLOCK_ANIME if style == "anime"
                     else _CLOSEUP_BLOCK_LIVE)
    if model != "kling":
        lines.append(_vividness_block(style, signature=signature))
        lines.append(realism_block(idea, style))
    if model == "seedance":
        lines.append(
            "Reference roles: @Image 1 = subject identity and outfit "
            "(@C01, first frame); @Image 2 = scene and lighting (S01).")
    if model == "veo":
        lines.append(
            f"Dialect note: submit the guardrails/exclusions from "
            f"shot-{shot['index']:02d}.negative.txt in the separate "
            f"negativePrompt field.")
    text = "\n".join(lines)
    if style == "anime":
        # The cinematic base speaks live-action: swap its exclusions
        # and skin modelling for the anime equivalents so the prompt
        # never argues with itself.
        text = text.replace("not anime", "not photorealistic live-action")
        text = text.replace(
            "with clean smooth clear skin, even skin tone and a natural "
            "healthy glow, well-groomed and photogenic",
            "as a clean anime character design with cel-shaded colour")
        text = text.replace(
            "with natural skin and lived-in clothing",
            "as a clean anime character design with cel-shaded colour")
    # Tier-0 aesthetic sentences: append any signal the text lacks,
    # then let the lint loop judge the result. Kling's character
    # ceiling leaves no room for the full sentences; its compact
    # appendix already carries the light/eye signals, and the lower
    # Tier-0 score is reported honestly.
    if model != "kling":
        aes = aesthetic_score(text)
        for name, _pat, sentence in _AESTHETIC_CHECKS:
            if name in aes["misses"]:
                text += "\n" + sentence
    return text


def _negative_text(genre: str) -> str:
    """The separate-field negative prompt for dialects that want one
    (Kling negative_prompt / Veo negativePrompt): named elements only,
    mirroring the guardrails inside the positive prompt."""
    parts = ["no readable text", "no logos", "no watermark",
             "no text artifacts", "no extra fingers", "no deformed hands",
             "no face changing between shots", "no flicker",
             "no split screen", "no panels", "no duplicated figures",
             "no painted-on colour patch", "no instant transformation"]
    if genre in _BEAUTY_GENRES:
        parts += ["no acne", "no pimples", "no blemishes",
                  "no enlarged pores", "no rough skin texture",
                  "no skin imperfections"]
    if genre == "dance":
        parts += ["no extra limbs", "no fused or missing fingers",
                  "no reversed feet", "no floating above the floor",
                  "no frozen mannequin pose"]
    return ", ".join(parts)


def _edit_decisions(board: dict, genre: str) -> dict:
    from .narrative import narrative_check as _ncheck
    _nrep = _ncheck(board)
    shots = board["shots"]
    seams = []
    for prev, nxt in zip(shots, shots[1:]):
        seams.append({
            "after_shot": prev["index"],
            "before_shot": nxt["index"],
            "at_seconds": prev["end"],
            "cut_rule": ("cut 0.3-0.5s after the action climax; keep 0.3s "
                         "of tail residue; asymmetric margins (out +0.5s, "
                         "in +0.2s)"),
            "action_cut_point": prev["cut_point"],
            "motion_rule": "adjacent motion direction within 30 degrees; no reverse hard cuts",
            "seam": {
                # The board's typed transition (grammar v2) is the plan;
                # fallbacks stay for seams that fail QC.
                "planned": nxt.get("transition_in", {"type": "hard_cut"}),
                "cut_reason": nxt.get("cut_reason", ""),
                "fallback": "dissolve 0.2-0.4s (max 0.5s) only to hide pose/light mismatch, or insert the spare insert",
                "time_jump": "flash white/black 0.15-0.25s",
                "verify": "extract the transition midpoint frame",
            },
            "sound_bridge": {
                "planned_offset_seconds": nxt.get("transition_in", {}).get("audio_offset_s", 0.0),
                "j_cut_seconds": "0.25-0.75 (next sound early; ambience prefers J)",
                "l_cut_seconds": "0.5-3.0 (previous sound late; reactions and dialogue prefer L)",
                "micro_fade_seconds": "0.05-0.1 on hard cuts",
                "bed_rule": "the audio bed never cuts on the same frame as the picture",
            },
        })
    return {
        "format": "promptforge.edit-decisions/1",
        "title": board["title"],
        "genre": genre,
        "total_seconds": board["total_seconds"],
        "aspect_ratio": board["aspect_ratio"],
        "seams": seams,
        "loudness": {
            "target_lufs": -14,
            "true_peak_dbtp": -1.5,
            "method": ("two-pass loudnorm: measure first, then linear "
                       "normalization with measured values; measure the "
                       "joined film, never normalize segments separately"),
        },
        "grade": grade_plan(genre),
        "retakes": {
            "policy": "regenerate only failing segments",
            "max_retries_per_segment": 3,
            "selection": ("technical veto first, then aesthetic ranking "
                          "(median + P10 + max drop), then seam contact sheets"),
        },
        "smoothness": {
            "motion_angle_max_degrees": 30,
            "cut_after_climax_seconds": "0.3-0.5",
            "tail_residue_seconds": 0.3,
            "interpolation": "within segments only, never across seams",
            "speed_change_cap_pct": 10,
            "sound_bridges": "J 0.2-0.5s / L 0.3-1.0s, continuous ambience bed",
        },
        "closeup_shot": _closeup_shot_index(board),
        "closeup_rule": ("beauty close-up generated at close framing "
                         "(85mm f/1.4), never a post crop"),
        "prop_lock": board.get("prop_lock"),
        "prop_rule": ("the prop opens every shot exactly where the previous "
                      "shot left it (position/holder/condition); state "
                      "changes only inside a shot, on camera"),
        "dance": board.get("dance"),
        "narrative": {
            "shape": (board.get("narrative") or {}).get("shape"),
            "segment": (board.get("narrative") or {}).get("segment"),
            "story_sentence": (board.get("narrative") or {}).get("story_sentence"),
            "score": _nrep["score"],
            "verdict": _nrep["verdict"],
            "blocked": _nrep["blocked"],
            "dimensions": _nrep["dimensions"],
            "findings": _nrep["findings"],
            "retell": _nrep["retell"],
        },
        "verification": [
            "PySceneDetect re-detects actual cuts vs this table (deviation <= 2 frames)",
            "seam loudness jump <= 1 LU in 1s windows; no silent gaps at seams",
            "no black or frozen frames outside designed fades",
            "transition midpoint frames extracted and inspected",
            "subtitles never split across a seam; re-time after any re-cut",
            "prop state matches across every seam (position/holder/condition); a fixed prop never moves",
        ] + (["dance cuts land on the musical accent (accent time = shot end, deviation <= 2 frames); choreography bars advance one per shot"]
             if board.get("dance") else []),
    }


def _audio_plan(board: dict, dialogue: dict[int, str]) -> str:
    lines = [
        "# Audio plan",
        "",
        "## Dialogue shots — native synced speech",
        "",
        "Generate each dialogue shot with the line written verbatim in the "
        "prompt and a young voice (bright, early twenties); speech and "
        "lip movement come from the same generation, which is the only "
        "true lip-sync route on a CPU-only machine (post lip-sync models "
        "need a GPU or carry non-commercial weights). The non-speaking "
        "character's mouth stays closed. Verify afterwards: word-level "
        "transcription against the line + mouth-strip frames (open-mouth "
        "window aligned with the speech window).",
        "",
    ]
    if dialogue:
        for idx in sorted(dialogue):
            lines.append(f"- Shot {idx}: \"{dialogue[idx]}\"")
    else:
        lines.append("- No dialogue in this package (production audio only).")
    from .voice import voice_plan as _voice_plan
    lines += ["", _voice_plan(board, dialogue)]
    if board.get("dance"):
        dn = board["dance"]
        lines += [
            "",
            "## Dance music",
            "",
            f"{dn['music']} at {dn['tempo_feel']}. Choreography is counted "
            "in bars of eight; every cut lands on a musical accent, so the "
            "edit must preserve the accent times in edit-decisions.json "
            "(accent time = shot end). Breath and fabric stay audible "
            "under the music; no spoken dialogue.",
        ]
    lines += [
        "",
        "## Silent shots — production audio",
        "",
        "Keep the real sounds of the scene (ambience, movement, props) "
        "continuous across seams; no unexplained silent gaps. Generated "
        "audio that contains voices must never sit under dialogue as an "
        "ambience bed — mute it and build the bed from voice-free "
        "material.",
        "",
        "## Subtitles",
        "",
        "Timestamps from a WhisperX-style word-level transcript "
        "(`promptforge subtitles`), regrouped on speaker / sentence / "
        "silence breaks with reading-speed limits; low-confidence words "
        "stay flagged, never trusted blindly for cut points. Layout by "
        "frame height: font 4.2-4.5% of height, stroke 9% of font size, "
        "contrast >= 4.5:1.",
        "",
        "## Loudness",
        "",
        "Two-pass loudnorm to -14 LUFS, true peak <= -1.5 dBTP, measured "
        "on the joined film (see edit-decisions.json).",
        "",
    ]
    return "\n".join(lines)


def _qc_checklist(board: dict, genre: str, shot_reports: list[dict]) -> str:
    from .qc import build_qc_checklist, format_qc

    lines = [
        "# QC checklist",
        "",
        "Verdicts are four-level: ready / post_fix / regenerate / reject. "
        "Guardrail and voiceover failures can be fixed in post; identity, "
        "frame and continuity failures regenerate that segment only "
        "(max 3 retries).",
        "",
        "## Gate A — technical veto (any hit eliminates the take)",
        "",
        "- black or frozen frames outside designed fades",
        "- duration off plan, near-zero motion, or abnormal shake",
        "- scene-score discontinuity inside the shot",
        "- expression failure: big grin, laughing, or looking at camera "
        "in a calm-expression genre — reshoot that shot",
        "",
        "## Gate B — aesthetic ranking (Tier-0 screen, then human call)",
        "",
        "Rank takes within the same shot batch: median frame score first, "
        "P10 second, max adjacent drop as the collapse alarm. The "
        "prompt-level Tier-0 scores recorded at build time:",
        "",
        "| Shot | Lint | Tier-0 aesthetic |",
        "|---|---|---|",
    ]
    for r in shot_reports:
        lines.append(f"| {r['shot']} | {r['lint']['score']}/{r['lint']['max']} "
                     f"| {r['aesthetic']['score']}/{r['aesthetic']['max']} |")
    lines += [
        "",
        "## Gate D — seam acceptance (9 items, every seam)",
        "",
        "1. PySceneDetect actual cut vs edit-decisions.json: deviation <= 2 frames",
        "2. cut lands 0.3-0.5s after the action climax, 0.3s tail residue kept",
        "3. motion direction within 30 degrees, no reverse hard cut",
        "4. start/end states match across the seam (posture, momentum, breath)",
        "5. seam loudness jump <= 1 LU; no silent gap",
        "6. no black/frozen frames at the seam",
        "7. transition midpoint frame extracted and inspected",
        "8. subtitles not split across the seam",
        "9. skin check on close-ups (beauty genres): acne/blemish/rough "
        "grain = reshoot that shot",
        "",
        "## Gate R — realism acceptance (fake-tell screen, every shot)",
        "",
        "Watch the take the way someone who knows the real activity "
        "would. Any hit regenerates that segment:",
        "",
        "1. prop contact: every action prop visibly touches its "
        "surface — a real contact frame exists, the state changes "
        "after contact, hands do not fidget with the tool",
        "2. gradual build: the result accumulates over repetitions; "
        "nothing appears complete in a single touch",
        "3. material edges: colour and finish feather out; no hard "
        "patch edge, skin sheen and highlight continue across the "
        "worked area",
        "4. process logic: preparation, tool loading, a check-and-"
        "adjust pause, both sides matched where the task is "
        "two-sided",
        "5. set and light: the set is lived-in, not catalogue-"
        "perfect; no light source beyond the shot's light list",
        "6. frame integrity: one single continuous frame — no split "
        "panels, no duplicated figures; the two sides of the "
        "subject are not mirror-identical",
        "7. motion weight: contact compresses the surface briefly, "
        "hair and cloth lag, actions settle with breath",
        "",
        "## Gate N — narrative acceptance (N1-N5, checked at build time)",
        "",
        "The finished film must retell as the story sentence in the "
        "MANIFEST. Check the cut against it: the turn lands where "
        "planned, the value visibly flips, every setup is paid, the "
        "final frame re-reads the opening with new meaning. A cut "
        "that is only pictures — no change a stranger can retell — "
        "fails this gate however clean the frames are.",
        "",
        "## Per-shot frame checklist (from the storyboard contract)",
        "",
        "```",
        format_qc(build_qc_checklist(board)).rstrip(),
        "```",
        "",
    ]
    return "\n".join(lines)


def build_auto_package(idea: str, model: str = "generic", seconds: int = 30,
                       aspect: str = "16:9", genre: str | None = None,
                       style: str = "live",
                       out_dir: str | Path | None = None,
                       write: bool = True,
                       from_board: dict | None = None,
                       time_skip: bool = False,
                       character: str | None = None,
                       prop: str | None = None, prop_fixed: bool = False,
                       force_sequence: str = "ground",
                       force_sequence_text: str = "",
                       dance_style: str | None = None,
                       tempo: str | None = None,
                       narrative_segment: str = "full",
                       reference=None,
                       dry_run_gate: bool = False) -> dict:
    """Build the full production package for one idea.

    Returns {"files": {relative_path: content}, "manifest": {...},
    "summary": str}. With write=True (CLI default) files are also
    written under out_dir (default ./promptforge-package/).

    ``dry_run_gate`` (v1.9, default off — existing behaviour is
    unchanged): run the compilation dry run over the board and the
    compiled per-shot prompts before anything is written. A blocked
    verdict withholds every ``shots/*.txt`` generation prompt (the
    package carries only the dry-run report and the planning files)
    so a failing pack can never be spent on generation by mistake.
    """
    idea = " ".join(str(idea).split()).strip()
    if not idea:
        raise ValueError("idea is empty")
    if model not in MODELS:
        raise ValueError(f"model must be one of {MODELS}, got {model!r}")
    if style not in STYLES:
        raise ValueError(f"style must be one of {STYLES}, got {style!r}")
    if aspect not in ("16:9", "9:16", "1:1", "2.39:1"):
        raise ValueError(f"aspect must be 16:9, 9:16, 1:1 or 2.39:1, got {aspect!r}")
    if not 5 <= seconds <= 600:
        raise ValueError("seconds must be between 5 and 600")
    genre = resolve_genre(idea, genre)
    platform = {"16:9": "youtube", "9:16": "short", "1:1": "square",
                "2.39:1": "youtube"}[aspect]
    shots = max(1, min(10, math.ceil(seconds / 10)))
    if from_board is not None:
        # Continuation segment: inherit state/SNAP/axis/assets from the
        # previous segment's board so the package stitches onto it.
        from .core import make_continuation
        board = make_continuation(from_board, idea, total_seconds=seconds,
                                  shots=shots, platform=platform,
                                  time_skip=time_skip, character=character,
                                  reference=reference)
        genre = board["genre"]
    else:
        board = make_storyboard(idea, total_seconds=seconds, shots=shots,
                                platform=platform, character=character,
                                prop=prop, prop_fixed=prop_fixed,
                                force_sequence=force_sequence,
                                force_sequence_text=force_sequence_text,
                                dance_style=dance_style, tempo=tempo,
                                genre=genre,
                                narrative_segment=narrative_segment,
                                reference=reference)
    board["genre"] = genre
    board["aspect_ratio"] = aspect
    from .casebook import load_case as _load_case
    _ref = board.get("reference_case") or {}
    ref_case = _load_case(_ref["id"]) if _ref.get("id") else None

    # Dialogue: quoted lines win; a dialogue cue without quotes gets
    # editable placeholder lines on the middle shots.
    dialogue: dict[int, str] = {}
    quoted = _QUOTED.findall(idea)
    if quoted:
        for i, line in enumerate(quoted[:shots]):
            dialogue[i + 1] = line
    elif _DIALOGUE_CUES.search(idea):
        mid = list(range(2, shots)) or [1]
        placeholders = ["Morning! Ready to go?", "Ready. Let's head out."]
        for i, idx in enumerate(mid[:2]):
            dialogue[idx] = placeholders[i]

    files: dict[str, str] = {}
    files["storyboard.json"] = json.dumps(board, ensure_ascii=False,
                                          indent=2, sort_keys=True) + "\n"
    files["storyboard.md"] = to_markdown(board)

    closeup_idx = _closeup_shot_index(board)
    shot_reports = []
    cards_text = ["# Shot cards", "",
                  "Lights are placed before defects: almost every defect "
                  "is caused by light, so the light list is written first "
                  "and the imperfection list picks 2-3 families it can "
                  "actually produce.", ""]
    dialect_warnings: list[str] = []
    compiled_prompts: list[str] = []
    for shot in board["shots"]:
        card = build_shot_card(
            idea, genre=genre,
            character=board.get("character_lock") or
            f"the character from the idea — {_strip_filler(idea)}",
            lights=board.get("lights"),
            action=f"{shot['beat']} beat: {shot['note']}",
            dialogue=dialogue.get(shot["index"]), aspect=aspect,
            reference=ref_case)
        cards_text += [f"## Shot {shot['index']} — {shot['beat']}", "",
                       shot_card_to_text(card), ""]
        text = _shot_prompt(idea, genre, aspect, shot, shots, card,
                            dialogue.get(shot["index"]), model=model,
                            style=style,
                            closeup=(shot["index"] == closeup_idx),
                            board=board, reference=ref_case)
        text, report, rounds = _lint_fix_loop(text)
        # Vividness repair: below threshold, append the missing
        # life-sign sentences and re-lint (max 2 rounds).
        vivid = vividness_score(text, style)
        v_rounds = 0
        checks = _VIVIDNESS_CHECKS_ANIME if style == "anime" else _VIVIDNESS_CHECKS_LIVE
        while vivid["score"] < VIVIDNESS_THRESHOLD and v_rounds < 2:
            for name, _pat, sentence in checks:
                if name in vivid["misses"]:
                    text += "\n" + sentence
            if "motion easing" in vivid["misses"] \
                    or "motion craft" in vivid["misses"]:
                text += "\n" + _MOTION_TIMING_LINE
            text, report, extra = _lint_fix_loop(text)
            rounds += extra
            vivid = vividness_score(text, style)
            v_rounds += 1
        # Realism repair (v2.4): below threshold, append the missing
        # process-mechanics sentences and re-lint (max 2 rounds).
        real = realism_score(text, idea)
        r_rounds = 0
        while real["score"] < REALISM_THRESHOLD and r_rounds < 2:
            for sentence in realism_repairs(real["misses"]):
                text += "\n" + sentence
            text, report, extra = _lint_fix_loop(text)
            rounds += extra
            real = realism_score(text, idea)
            r_rounds += 1
        if model == "kling":
            # 2500-char ceiling: trim to a target with headroom, then
            # spend the headroom on lint/vividness repair sentences
            # that fit — the ceiling must not silently eat checklist
            # items. The final report is recomputed honestly.
            from .dialects import capability_card
            limit = capability_card("kling")["hard_limits"]["max_prompt_chars"]
            if limit:
                target = limit - 260
                while len(text) > target and "\n" in text:
                    text = text.rsplit("\n", 1)[0]
                for _ in range(2):
                    report = lint_prompt(text)
                    grew = False
                    for name in report["missing"]:
                        sentence = _REPAIRS.get(name)
                        if sentence and len(text) + 1 + len(sentence) <= limit:
                            text += "\n" + sentence
                            grew = True
                    # Realism spends headroom before vividness: the
                    # compact vividness block is already in the text,
                    # while process mechanics are what the trim ate.
                    real = realism_score(text, idea)
                    for sentence in realism_repairs(real["misses"],
                                                    compact=True):
                        if len(text) + 1 + len(sentence) <= limit:
                            text += "\n" + sentence
                            grew = True
                    vivid = vividness_score(text, style)
                    checks = (_VIVIDNESS_CHECKS_ANIME if style == "anime"
                              else _VIVIDNESS_CHECKS_LIVE)
                    for name, _pat, sentence in checks:
                        if name in vivid["misses"] and \
                                len(text) + 1 + len(sentence) <= limit:
                            text += "\n" + sentence
                            grew = True
                    if not grew:
                        break
            report = lint_prompt(text)
            vivid = vividness_score(text, style)
            real = realism_score(text, idea)
        aes = aesthetic_score(text)
        compiled_prompts.append(text)
        files[f"shots/shot-{shot['index']:02d}.txt"] = text + "\n"
        if model in ("kling", "veo"):
            files[f"shots/shot-{shot['index']:02d}.negative.txt"] = (
                _negative_text(genre) + "\n")
        shot_reports.append({
            "shot": shot["index"], "beat": shot["beat"],
            "generation_seconds": generation_seconds(shot["seconds"], model),
            "closeup": shot["index"] == closeup_idx,
            "lint": report, "repair_rounds": rounds, "aesthetic": aes,
            "vividness": vivid, "vividness_rounds": v_rounds,
            "realism": real, "realism_rounds": r_rounds,
        })
        if model != "generic":
            from .dialects import format_warnings, validate_prompt_text
            dialect_warnings += [
                f"shot {shot['index']}: {w}" for w in format_warnings(
                    validate_prompt_text(
                        text, model,
                        duration=generation_seconds(shot["seconds"], model),
                        aspect=aspect))]
    files["shotcards.md"] = "\n".join(cards_text)
    files["edit-decisions.json"] = json.dumps(
        _edit_decisions(board, genre), ensure_ascii=False, indent=2,
        sort_keys=True) + "\n"
    files["audio-plan.md"] = _audio_plan(board, dialogue)
    files["qc-checklist.md"] = _qc_checklist(board, genre, shot_reports)

    from .preview import board_to_html
    from .sharecard import share_card_html
    files["preview.html"] = board_to_html(board)
    files["share-card.html"] = share_card_html(board)

    capability = None
    if model != "generic":
        from .dialects import capability_card
        capability = capability_card(model)

    from .narrative import narrative_check as _narrative_check
    _nrep = _narrative_check(board)

    # Dry-run gate (v1.9, opt-in): check the compiled pack before
    # anything is written to disk. Compiled prompts (not the draft
    # board prompts) are linted strictly; a blocked verdict withholds
    # the generation prompts and ships only the report.
    dry_report = None
    if dry_run_gate:
        from .dryrun import dry_run as _dry_run, format_dry_run
        dry_report = _dry_run(board, prompts=compiled_prompts,
                              target=model if model != "generic" else "none",
                              strict_lint=True)
        files["dry-run-report.txt"] = format_dry_run(dry_report) + "\n"
        if not dry_report["ok"]:
            for rel in [r for r in files if r.startswith("shots/")]:
                del files[rel]

    manifest = {
        "idea": idea,
        "genre": genre,
        "style": style,
        "closeup_shot": closeup_idx,
        "model": model,
        "seconds": seconds,
        "aspect": aspect,
        "shots": shots,
        "dialogue_shots": sorted(dialogue),
        "grade": grade_plan(genre),
        "character_lock": board.get("character_lock"),
        "prop_lock": board.get("prop_lock"),
        "force_sequence": {
            "preset": force_sequence,
            "text": (board.get("action_signature") or {}).get("force_sequence"),
        },
        "dance": board.get("dance"),
        "continuation": bool(from_board),
        "reference_case": (board.get("reference_case") or {}).get("id"),
        "narrative": {
            "shape": (board.get("narrative") or {}).get("shape"),
            "segment": (board.get("narrative") or {}).get("segment"),
            "story_sentence": (board.get("narrative") or {}).get("story_sentence"),
            "score": _nrep["score"],
            "verdict": _nrep["verdict"],
            "blocked": _nrep["blocked"],
            "dimensions": _nrep["dimensions"],
            "findings": _nrep["findings"],
            "retell": _nrep["retell"],
        },
        "shot_reports": [
            {"shot": r["shot"], "beat": r["beat"],
             "generation_seconds": r["generation_seconds"],
             "closeup": r["closeup"],
             "lint_score": r["lint"]["score"], "lint_max": r["lint"]["max"],
             "lint_missing": r["lint"]["missing"],
             "repair_rounds": r["repair_rounds"],
             "aesthetic_score": r["aesthetic"]["score"],
             "aesthetic_max": r["aesthetic"]["max"],
             "aesthetic_misses": r["aesthetic"]["misses"],
             "vividness_score": r["vividness"]["score"],
             "vividness_max": r["vividness"]["max"],
             "vividness_misses": r["vividness"]["misses"],
             "vividness_rounds": r["vividness_rounds"],
             "realism_score": r["realism"]["score"],
             "realism_max": r["realism"]["max"],
             "realism_misses": r["realism"]["misses"],
             "realism_pack": r["realism"]["pack"],
             "realism_rounds": r["realism_rounds"]}
            for r in shot_reports],
        "dialect_warnings": dialect_warnings,
        "capability_card": capability,
        "dry_run": ({"ok": dry_report["ok"],
                     "errors": dry_report["summary"]["errors"],
                     "warnings": dry_report["summary"]["warnings"],
                     "lint_min": dry_report["scores"]["lint_min"],
                     "findings": dry_report["findings"]}
                    if dry_report is not None else None),
        "files": sorted([*files, "MANIFEST.md", "manifest.json", "LEARN.md"]),
    }
    # Stage traceability (v1.9): the manifest carries the same _meta
    # block as boards and ledgers.
    from .meta import stamp as _stamp
    _stamp(manifest, stage="manifest", source="build_auto_package")
    files["MANIFEST.md"] = _manifest_md(manifest, files)
    files["manifest.json"] = json.dumps(manifest, ensure_ascii=False,
                                        indent=2, sort_keys=True) + "\n"
    files["LEARN.md"] = _learn_md(manifest)

    if write:
        out = Path(out_dir) if out_dir else Path("promptforge-package")
        for rel, content in files.items():
            target = out / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        manifest["out_dir"] = str(out)

    summary_lines = [
        f"Package: {manifest.get('out_dir', '(in memory)')} — "
        f"{shots} shots, genre {genre}, style {style}, model {model}, "
        f"{seconds}s {aspect}; beauty close-up: shot {closeup_idx}",
        "Locks: prop @P01 "
        + (f"'{board['prop_lock']['label']}'"
           + (" (fixed)" if board["prop_lock"].get("fixed") else "")
           if board.get("prop_lock") else "—")
        + f"; force sequence: {force_sequence}"
        + (f"; dance: {board['dance']['style_label']}, "
           f"{board['dance']['bars']} bars, cuts on accents"
           if board.get("dance") else ""),
        "Lint: " + ", ".join(
            f"shot {r['shot']} {r['lint']['score']}/{r['lint']['max']}"
            for r in shot_reports),
        f"Narrative: {_nrep['score']}/100 ({_nrep['verdict']}, "
        f"{manifest['narrative']['shape']}) — "
        f"{manifest['narrative']['story_sentence']}",
        "Tier-0 aesthetic: " + ", ".join(
            f"shot {r['shot']} {r['aesthetic']['score']}/100"
            for r in shot_reports),
        "Vividness: " + ", ".join(
            f"shot {r['shot']} {r['vividness']['score']}/100"
            for r in shot_reports),
        "Realism: " + ", ".join(
            f"shot {r['shot']} {r['realism']['score']}/100"
            f" ({r['realism']['pack']})"
            for r in shot_reports),
    ]
    short = [r for r in shot_reports if r["lint"]["score"] < r["lint"]["max"]]
    if short:
        summary_lines.append(
            "Below 18/18 after repairs (see MANIFEST): "
            + ", ".join(f"shot {r['shot']}" for r in short))
    if dialect_warnings:
        summary_lines.append(
            f"Dialect warnings for {model}: {len(dialect_warnings)} "
            "(listed in MANIFEST.md)")
    if dry_report is not None:
        if dry_report["ok"]:
            summary_lines.append(
                "Dry-run gate: PASS — compiled prompts cleared to "
                "generate (see dry-run-report.txt)")
        else:
            summary_lines.append(
                "DRY-RUN GATE BLOCKED — shots/*.txt withheld; fix "
                "the errors in dry-run-report.txt and rebuild")
    if _nrep["blocked"]:
        summary_lines.append(
            "NARRATIVE BLOCKED — N1-N5 errors must be fixed before "
            "generating (see MANIFEST.md Narrative section): "
            + "; ".join(_nrep["top_fixes"]))
    summary_lines.append(
        "Next: generate each shots/shot-NN.txt, then run "
        "`promptforge qc storyboard.json` on the results.")
    return {"files": files, "manifest": manifest,
            "summary": "\n".join(summary_lines)}


_FILE_PURPOSES = {
    "storyboard.json": "machine-readable storyboard (state chain, cut points, SNAP chain)",
    "storyboard.md": "human-readable storyboard",
    "shotcards.md": "per-shot compositor cards: character lock -> lights -> defects -> blocking",
    "edit-decisions.json": "edit contract: cuts, seams, sound bridges, loudness, grade",
    "audio-plan.md": "dialogue route, production-audio rules, subtitle contract",
    "qc-checklist.md": "four-level QC: technical veto, aesthetic ranking, seam acceptance",
    "preview.html": "self-contained storyboard preview page",
    "share-card.html": "1200x630 share card (screenshot and post)",
    "dry-run-report.txt": "compilation dry-run verdict (v1.9 gate): errors block generation",
    "MANIFEST.md": "this file: parameters, scores, warnings, known limits",
    "manifest.json": "machine-readable manifest (input for `promptforge learn`)",
    "LEARN.md": "self-review: repairs, weak shots, next-time suggestions",
}


def _learn_md(manifest: dict) -> str:
    """Per-package self-review: what the build had to repair, where
    the weak shots are, and what to do better next time. `promptforge
    learn` aggregates these across packages."""
    lines = [
        "# Learn — self-review of this package",
        "",
        f"- Idea: {manifest['idea']}",
        f"- Genre {manifest['genre']} · style {manifest['style']} · "
        f"model {manifest['model']} · beauty close-up on shot "
        f"{manifest['closeup_shot']}",
        "",
        "## Findings",
        "",
    ]
    findings = []
    for r in manifest["shot_reports"]:
        if r["repair_rounds"]:
            findings.append(
                f"shot {r['shot']}: needed {r['repair_rounds']} lint "
                f"repair round(s) to reach {r['lint_score']}/{r['lint_max']}")
        if r["lint_missing"]:
            findings.append(
                f"shot {r['shot']}: still missing "
                f"{', '.join(r['lint_missing'])} after repairs")
        if r["vividness_score"] < VIVIDNESS_THRESHOLD:
            findings.append(
                f"shot {r['shot']}: vividness {r['vividness_score']}/100 "
                f"below {VIVIDNESS_THRESHOLD} "
                f"(missing: {', '.join(r['vividness_misses']) or 'none'})")
        if r["realism_score"] < REALISM_THRESHOLD:
            findings.append(
                f"shot {r['shot']}: realism {r['realism_score']}/100 "
                f"below {REALISM_THRESHOLD} "
                f"(missing: {', '.join(r['realism_misses']) or 'none'})")
        if r["aesthetic_misses"]:
            findings.append(
                f"shot {r['shot']}: Tier-0 aesthetic misses "
                f"{', '.join(r['aesthetic_misses'])}")
    lines += [f"- {f}" for f in findings] or [
        "- Clean build: every shot reached 18/18 with no repairs and "
        "vividness at or above threshold."]
    lines += ["", "## Suggestions for the next package", ""]
    suggestions = []
    if any(r["repair_rounds"] for r in manifest["shot_reports"]):
        suggestions.append(
            "Repairs were needed: check which checklist items keep "
            "failing across packages with `promptforge learn` and "
            "strengthen the generator sentence for that item.")
    if any(r["vividness_score"] < VIVIDNESS_THRESHOLD
           for r in manifest["shot_reports"]):
        suggestions.append(
            "A shot stayed stiff: add one concrete secondary-motion "
            "detail tied to the scene (wind, water, fabric) instead of "
            "generic life-sign wording.")
    if any(r["realism_score"] < REALISM_THRESHOLD
           for r in manifest["shot_reports"]):
        suggestions.append(
            "A shot still reads fake on process: name the real "
            "activity's preparation, tool loading and check-and-"
            "adjust steps concretely (mirror, tasting, test pass) "
            "instead of describing only the finished result.")
    if manifest["dialect_warnings"]:
        suggestions.append(
            f"{len(manifest['dialect_warnings'])} dialect warning(s) for "
            f"{manifest['model']}: review the capability card before "
            "generating; routing may beat rewriting.")
    suggestions.append(
        "After generating, fill the QC checklist honestly and keep "
        "the case card: real failures are the next version's repairs.")
    lines += [f"- {s}" for s in suggestions]
    lines.append("")
    return "\n".join(lines)


def _manifest_md(manifest: dict, files: dict[str, str]) -> str:
    lines = [
        "# Production package manifest",
        "",
        f"- Idea: {manifest['idea']}",
        f"- Genre: {manifest['genre']} · Style: {manifest['style']} · "
        f"Model target: {manifest['model']} · "
        f"{manifest['seconds']}s · {manifest['aspect']} · {manifest['shots']} shots",
        f"- Beauty close-up: shot {manifest['closeup_shot']} "
        "(generated at close framing, 85mm f/1.4, never a post crop)",
        f"- Dialogue shots: {manifest['dialogue_shots'] or 'none (production audio only)'}",
        f"- Grade: {manifest['grade']['mood']} — {manifest['grade']['instruction']}",
        f"- Character lock @C01: {manifest.get('character_lock')}",
        f"- Prop lock @P01: {(manifest.get('prop_lock') or {}).get('label')}"
        f"{' (fixed — holds one state for the whole film)' if (manifest.get('prop_lock') or {}).get('fixed') else ' (state chain: rest -> pick-up -> put-back)'}",
        f"- Force sequence: {manifest['force_sequence']['preset']} — {manifest['force_sequence']['text']}",
    ]
    if manifest.get("dance"):
        dn = manifest["dance"]
        lines.append(f"- Dance: {dn['style_label']} · {dn['tempo_feel']} · "
                     f"{dn['bars']} bars of eight; every cut on a musical accent")
    lines += [
        "",
        "## Files",
        "",
        "| File | Purpose |",
        "|---|---|",
    ]
    for rel in manifest["files"]:
        purpose = _FILE_PURPOSES.get(
            rel, "separate-field negative prompt for this shot"
            if rel.endswith(".negative.txt")
            else "generation prompt for this shot (lint-checked)"
            if rel.startswith("shots/") else "")
        lines.append(f"| {rel} | {purpose} |")
    lines += ["", "## Per-shot scores", "",
              "| Shot | Beat | Lint | Repair rounds | Tier-0 aesthetic | Vividness |",
              "|---|---|---|---|---|---|"]
    for r in manifest["shot_reports"]:
        mark = " (close-up)" if r["closeup"] else ""
        lines.append(
            f"| {r['shot']}{mark} | {r['beat']} | {r['lint_score']}/{r['lint_max']} "
            f"| {r['repair_rounds']} | {r['aesthetic_score']}/{r['aesthetic_max']} "
            f"| {r['vividness_score']}/{r['vividness_max']} |")
        if r["lint_missing"]:
            lines.append(f"| | still missing: {', '.join(r['lint_missing'])} | | | | |")
    _nv = manifest.get("narrative") or {}
    if _nv:
        lines += ["", "## Narrative (N1-N5 beat layer)", "",
                  f"- Story: {_nv.get('story_sentence')}",
                  f"- Shape: {_nv.get('shape')} | segment: {_nv.get('segment')} | "
                  f"score: **{_nv.get('score')}/100** ({_nv.get('verdict')})"
                  + (" — **BLOCKED: fix the errors below before generating**"
                     if _nv.get("blocked") else ""),
                  "- Dimensions: " + ", ".join(
                      f"{k} {v}/25" for k, v in (_nv.get("dimensions") or {}).items()),
                  f"- Stranger retell: {_nv.get('retell')}"]
        for _f in _nv.get("findings") or []:
            lines.append(f"- [{_f['rule']} · {_f['severity']}] {_f['message']}")
    lines += [
        "",
        "## Smoothness contract",
        "",
        "- Motion direction between adjacent shots within 30 degrees; "
        "no reverse hard cuts",
        "- Cuts land 0.3-0.5s after the action climax with 0.3s of "
        "tail residue; 50% action cut points carry motion across seams",
        "- Interpolation only within segments, never across seams; "
        "speed changes capped at ±10%",
        "- J/L sound bridges (J 0.2-0.5s, L 0.3-1.0s) over a "
        "continuous ambience bed; seam loudness jump <= 1 LU",
        "- Verified after editing with PySceneDetect (deviation <= 2 frames)",
    ]
    if manifest["capability_card"]:
        card = manifest["capability_card"]
        lines += ["", f"## Model capability card — {card['display']}",
                  "",
                  f"- Measured: {card['measured']}",
                  f"- Hard limits: {json.dumps(card['hard_limits'], ensure_ascii=False)}",
                  "- Failure modes: " + "; ".join(card["failure_modes"]),
                  f"- Upgrade route: {card['upgrade_to']}"]
    if manifest["dialect_warnings"]:
        lines += ["", "## Dialect warnings", ""]
        lines += [f"- {w}" for w in manifest["dialect_warnings"]]
    lines += [
        "",
        "## Known limits (read before generating)",
        "",
        "- These prompts are plans, not footage: generation quality "
        "depends on the model; run the QC checklist on every take.",
        "- Tier-0 aesthetic scores are a zero-dependency screen (light "
        "direction, colour relation, eye trace, composition, concrete "
        "details). Pure aesthetic predictors predict human choice at "
        "~57%, so the score screens out empty prompts; it does not "
        "certify a beautiful frame.",
        "- Dialogue lines marked as placeholders must be edited before "
        "generation; native synced speech is verified afterwards by "
        "word-level transcription, not assumed.",
        "- Identity lock (@C01) reduces drift but no text prompt "
        "guarantees cross-shot identity on every model; the capability "
        "card names the routing target for strict face-lock work.",
        "",
        "## Next step",
        "",
        "Generate each `shots/shot-NN.txt` on the target model, then "
        "score the results with `promptforge qc storyboard.json`.",
        "",
    ]
    return "\n".join(lines)
