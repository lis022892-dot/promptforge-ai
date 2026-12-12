"""Storyboard generation — deterministic, offline, zero dependencies.

Turns a one-line idea into a shot-by-shot storyboard for AI video tools:
visual prompt, negative prompt, camera, duration and an English voiceover
line for every shot. No network, no API key, no model download.

v0.2: 10 bilingual genres, platform presets, up to 10 beats.
v0.9: five more storyboard genres (noir, cyberpunk, documentary, food,
sports), matching the cinematic pack list.
v1.8: sixteen more genres (history, drama, pets, asmr, beauty, wuxia,
fitness, knowledge, mystery, scifi, home, cars, music, nature,
workplace, gaming) — 32 total, chosen by creator-demand evidence.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, asdict

from .assets import (register_asset as _register_asset,
                     resolve_asset as _resolve_asset,
                     scan_asset_mentions as _scan_asset_mentions,
                     validate_refs as _validate_refs)

GENRES: dict[str, dict] = {
    "healing": {
        "keys": ["healing", "cozy", "calm", "治愈", "温馨", "日常"],
        "style": "soft natural light, warm pastel palette, gentle slow motion",
        "camera": ["slow push-in", "gentle pan", "static wide shot"],
        "music": "soft piano and ambient pads, low volume",
    },
    "comedy": {
        "keys": ["funny", "comedy", "搞笑", "幽默", "梗", "fun"],
        "style": "bright daylight, exaggerated expressions, quick cuts",
        "camera": ["quick zoom-in", "whip pan", "close-up reaction shot"],
        "music": "playful pizzicato, comic timing pauses",
    },
    "epic": {
        "keys": ["epic", "hero", "battle", "史诗", "英雄", "战斗"],
        "style": "strong contrast, dramatic rim light from frame-left, low angle",
        "camera": ["low-angle dolly", "slow orbit", "crane reveal"],
        "music": "orchestral swell, deep drums",
    },
    "romance": {
        "keys": ["love", "romance", "date", "爱情", "约会", "浪漫"],
        "style": "golden hour, shallow depth of field, dreamy bokeh",
        "camera": ["over-the-shoulder", "slow tracking shot", "two-shot close-up"],
        "music": "warm strings and soft guitar",
    },
    "product": {
        "keys": ["product", "ad", "commercial", "sell", "产品", "广告", "带货", "种草"],
        "style": "clean studio light, hero product shot, crisp reflections, brand palette",
        "camera": ["360 orbit product shot", "macro detail close-up", "hands-on demo shot"],
        "music": "upbeat light electronic, confident beat",
    },
    "education": {
        "keys": ["how to", "tutorial", "learn", "explain", "教程", "教学", "科普", "讲解"],
        "style": "bright even light, clear diagrams, readable text space, step-by-step framing",
        "camera": ["top-down flat lay", "medium explainer shot", "screen-and-hands shot"],
        "music": "neutral background loop, voiceover first",
    },
    "travel": {
        "keys": ["travel", "trip", "vlog", "city", "旅行", "旅游", "探店", "城市"],
        "style": "vivid location colour, golden daylight, sense of place, local detail",
        "camera": ["drone-style establishing shot", "walking POV", "landmark reveal pan"],
        "music": "light acoustic travel groove",
    },
    "horror": {
        "keys": ["horror", "scary", "ghost", "恐怖", "惊悚", "鬼"],
        "style": "low-key light, deep shadows, desaturated palette, uneasy stillness",
        "camera": ["slow creep-in", "handheld subtle shake", "doorway framing"],
        "music": "dissonant strings, sub-bass drone, silence before scares",
    },
    "kids": {
        "keys": ["kids", "children", "cartoon for kids", "儿童", "亲子", "宝宝"],
        "style": "bright saturated colours, rounded shapes, friendly faces, safe and cheerful",
        "camera": ["eye-level friendly shot", "gentle bounce move", "group wide shot"],
        "music": "cheerful ukulele and xylophone",
    },
    "tech": {
        "keys": ["tech", "ai", "software", "app", "科技", "软件", "数码", "评测"],
        "style": "sleek modern set, neon accent light, clean UI close-ups",
        "camera": ["screen close-up", "over-desk tracking", "presenter medium shot"],
        "music": "minimal electronic pulse",
    },
    "noir": {
        "keys": ["noir", "detective", "film noir", "侦探", "黑色电影"],
        "style": "high-contrast monochrome, venetian-blind shadows, rain-slick streets",
        "camera": ["low-key silhouette shot", "slow push through blind shadows", "smoke-filled close-up"],
        "music": "sparse jazz piano and muted trumpet",
    },
    "cyberpunk": {
        "keys": ["cyberpunk", "赛博朋克"],
        "style": "neon-drenched night streets, wet reflections, dense haze",
        "camera": ["tracking shot through a neon alley", "drone dive between towers", "close-up on an augmented visor"],
        "music": "dark synthwave pulse",
    },
    "documentary": {
        "keys": ["documentary", "纪录片", "纪实"],
        "style": "natural light, observational framing, real locations, unposed moments",
        "camera": ["handheld observational shot", "interview medium shot", "slow establishing pan"],
        "music": "minimal ambient, location sound first",
    },
    "food": {
        "keys": ["food", "cooking", "recipe", "美食", "做菜", "食谱", "菜"],
        "style": "warm kitchen light, steam and texture in macro detail, appetising colour",
        "camera": ["macro steam close-up", "top-down cooking shot", "slow pull-back to the finished dish"],
        "music": "light acoustic, kitchen ambience",
    },
    "sports": {
        "keys": ["sports", "football", "basketball", "运动", "足球", "篮球", "比赛"],
        "style": "dynamic daylight, sweat and motion detail, stadium atmosphere",
        "camera": ["tracking sideline shot", "slow-motion action replay", "crowd reaction shot"],
        "music": "driving drums and crowd energy",
    },
    "dance": {
        "keys": ["dance", "dancing", "dancer", "ballet", "k-pop", "kpop",
                 "latin dance", "latin", "choreography",
                 "舞蹈", "跳舞", "芭蕾", "古典舞", "拉丁舞"],
        "style": "soft stage light, shallow depth of field, clean backdrop",
        "camera": ["slow orbit around the dancer",
                   "low tracking shot gliding with the traveling steps",
                   "push-in to beauty close-up on the musical accent"],
        "music": "lyrical piano and strings",
    },
    "history": {
        "keys": ["history", "historical", "ancient china", "dynasty", "三国", "历史", "古代", "朝代", "帝王", "将军", "谋士"],
        "style": "aged parchment palette, candle-and-dusk light, weathered wood and bronze textures, period-true costumes",
        "camera": ["slow push across a campaign map or timeline prop",
                   "low-angle hero framing before a gate or banner",
                   "slow orbit as banners stir in the wind"],
        "music": "low strings and war-drum pulses, sparse plucked notes",
    },
    "drama": {
        "keys": ["short drama", "micro drama", "melodrama", "短剧", "剧情", "逆袭", "霸总", "豪门", "反转"],
        "style": "polished modern interiors, clean key light on faces, shallow depth of field, punchy colour",
        "camera": ["tight two-shot confrontation",
                   "push-in on the reaction beat",
                   "over-the-shoulder reveal shot"],
        "music": "tension strings under dialogue, a sting on the reversal",
    },
    "pets": {
        "keys": ["pet", "cat", "dog", "kitten", "puppy", "宠物", "猫咪", "狗狗", "萌宠", "猫", "狗"],
        "style": "warm home light, fur detail in macro, camera at the animal's eye level",
        "camera": ["floor-level tracking at pet height",
                   "macro close-up on paws and whiskers",
                   "static wide letting the pet cross the frame"],
        "music": "light playful plucks, real pet sounds first",
    },
    "asmr": {
        "keys": ["asmr", "satisfying", "relaxing sounds", "sleep sounds", "sleep", "rain sounds", "解压", "助眠", "白噪音", "沉浸式", "治愈系声音", "雨声"],
        "style": "macro texture light, slow deliberate motion, sound-led pacing",
        "camera": ["extreme macro slow push",
                   "locked-off texture shot",
                   "slow top-down drift"],
        "music": "no score \u2014 layered natural sound only, close-miked",
    },
    "beauty": {
        "keys": ["makeup", "beauty", "skincare", "fashion", "outfit", "美妆", "化妆", "穿搭", "护肤", "口红", "妆容", "妆"],
        "style": "clean beauty light, skin-true colour, glossy texture detail",
        "camera": ["beauty close-up push-in",
                   "mirror two-shot",
                   "macro texture swipe shot"],
        "music": "soft confident pop groove, low under the voice",
    },
    "wuxia": {
        "keys": ["wuxia", "martial arts", "swordsman", "jianghu", "武侠", "江湖", "侠客", "古装", "剑客", "轻功"],
        "style": "misty bamboo and stone, flowing robes, steel glint in soft mountain light",
        "camera": ["tracking glide alongside the duel",
                   "low-angle robe-and-blade framing",
                   "slow orbit as leaves fall through the fight"],
        "music": "plucked strings and wind, steel accents on the beats",
    },
    "fitness": {
        "keys": ["fitness", "workout", "gym", "exercise", "yoga", "健身", "锻炼", "瑜伽", "减肥", "训练", "增肌"],
        "style": "bright gym light, sweat and muscle detail, energetic colour",
        "camera": ["low tracking shot along the movement",
                   "slow-motion form close-up",
                   "locked wide for the full rep"],
        "music": "beat-driven training groove, breath audible",
    },
    "knowledge": {
        "keys": ["talking head", "knowledge", "explainer", "opinion", "知识", "口播", "干货", "观点", "认知", "读书"],
        "style": "clean presenter set, soft key on the face, readable depth behind",
        "camera": ["locked medium close-up, eye-line to lens",
                   "slow push-in on the key claim",
                   "cutaway to the evidence prop"],
        "music": "none under speech \u2014 room tone and voice only",
    },
    "mystery": {
        "keys": ["mystery", "whodunit", "clue", "悬疑", "推理", "案件", "线索", "凶手", "密室"],
        "style": "controlled pools of light, clue objects in sharp relief, withheld space",
        "camera": ["slow push toward the clue object",
                   "over-the-shoulder reading shot",
                   "locked wide that withholds the corner"],
        "music": "sparse piano figures, weighted silence",
    },
    "scifi": {
        "keys": ["sci-fi", "science fiction", "spaceship", "alien planet", "科幻", "太空", "星舰", "外星", "未来世界"],
        "style": "vast engineered spaces, cold starlight against warm interiors, scale contrast",
        "camera": ["slow reveal of impossible scale",
                   "tracking through the vessel corridor",
                   "low angle against the sky structure"],
        "music": "deep synth pads and distant metallic resonance",
    },
    "home": {
        "keys": ["home renovation", "interior design", "room makeover", "家居", "装修", "房间改造", "软装", "户型", "租房改造"],
        "style": "daylight through real windows, material texture close, before-and-after contrast",
        "camera": ["slow room reveal pan",
                   "top-down material flat lay",
                   "tracking through the doorway into the finished space"],
        "music": "light acoustic, tool sounds woven in",
    },
    "cars": {
        "keys": ["car", "driving", "automotive", "汽车", "驾驶", "赛车", "跑车", "自驾"],
        "style": "gloss paint reflections, road texture, speed in the background blur",
        "camera": ["low tracking shot at wheel height",
                   "interior over-the-shoulder driving shot",
                   "slow orbit on the parked hero car"],
        "music": "engine note first, light electronic under",
    },
    "music": {
        "keys": ["music video", "singer", "song", "音乐", "歌曲", "歌手", "乐队", "MV"],
        "style": "stage light sculpted to the beat, haze and colour washes, performance energy",
        "camera": ["beat-synced push-in on the chorus",
                   "orbit around the performer",
                   "macro on hands and instruments"],
        "music": "the song itself leads; cuts land on its accents",
    },
    "nature": {
        "keys": ["nature", "wildlife", "forest", "自然", "野生", "森林", "雪山", "草原", "极光", "山野"],
        "style": "untouched natural light, vast scale, weather as a character",
        "camera": ["locked wide letting the weather move",
                   "slow aerial-style reveal",
                   "telephoto compression on distant wildlife"],
        "music": "natural sound first, sparse ambient tones",
    },
    "workplace": {
        "keys": ["workplace", "office life", "career", "职场", "办公室", "上班", "打工人", "周报", "汇报"],
        "style": "clean office daylight, screen-glow accents, relatable everyday detail",
        "camera": ["over-desk two-shot",
                   "push-in on the screen decision",
                   "corridor tracking shot"],
        "music": "light corporate groove, keyboard sounds woven in",
    },
    "gaming": {
        "keys": ["gaming", "game", "esports", "gameplay", "游戏", "电竞", "游戏解说", "开黑"],
        "style": "screen-glow lighting, saturated game colour, player reaction detail",
        "camera": ["over-the-shoulder screen shot",
                   "reaction close-up on the clutch moment",
                   "slow push toward the screen as the play unfolds"],
        "music": "game audio first, light electronic under the commentary",
    },
}
DEFAULT_GENRE = {
    "style": "clean composition, consistent characters, soft window light",
    "camera": ["establishing wide shot", "medium shot", "close-up"],
    "music": "fitting background music, balanced mix",
}

# Six-school stamps (v2.0): every genre carries its Muse school and
# measured prompt-length budget (schools.py, from the 205-prompt
# study). Stamped here so GENRES stays the single genre surface
# every consumer already reads.
from .schools import GENRE_BUDGETS as _GENRE_BUDGETS
from .schools import GENRE_SCHOOL as _GENRE_SCHOOL

for _gname, _g in GENRES.items():
    _g["school"] = _GENRE_SCHOOL.get(_gname)
    _budget = _GENRE_BUDGETS.get(_gname)
    _g["prompt_budget"] = list(_budget) if _budget else None
PLATFORMS: dict[str, dict] = {
    "short": {"aspect_ratio": "9:16", "note": "Vertical short platform: hook in first 1s, keep faces centre-safe, captions on."},
    "douyin": {"aspect_ratio": "9:16", "note": "抖音/TikTok: 前1秒强钩子，字幕常开，结尾留互动问题。"},
    "tiktok": {"aspect_ratio": "9:16", "note": "TikTok/Reels/Shorts: hook in first 1s, captions on, loopable ending."},
    "youtube": {"aspect_ratio": "16:9", "note": "YouTube long-form: wider establishing shots, chapter-friendly pacing."},
    "bilibili": {"aspect_ratio": "16:9", "note": "Bilibili: 16:9 横屏，信息密度可高一点，弹幕梗适量。"},
    "square": {"aspect_ratio": "1:1", "note": "Square feed post: centred subject, bold first frame."},
}
NEGATIVE = (
    "extra fingers, deformed hands, face changing between shots, "
    "flicker, watermark, text artifacts, low quality"
)

# Restrictions (v1.3): the negative prompt as a first-class structured
# field instead of one prose string — a failure-taxonomy list that
# QC can check item by item and that case cards can feed back into
# (a restriction that failed in generation gets recorded, not
# re-derived). Structure follows the restrictions-list practice of
# masonmosen/muse-video-prompt-skill (MIT); wording is our own.
BASE_RESTRICTIONS = [
    "no interpenetration or clipping through objects",
    "no morphing or deformation of face, hands or body",
    "no skin smoothing or beauty-filter look",
    "no extra fingers, limbs or duplicated people",
    "no readable text, logos or watermarks",
    "no flicker, aspect-ratio drift or style change mid-shot",
]


def shot_restrictions(beat: str, camera: str) -> list[str]:
    """Per-shot restrictions: the base taxonomy plus shot-specific bans."""
    restrictions = list(BASE_RESTRICTIONS)
    if "static" in camera.lower() or "locked" in camera.lower():
        restrictions.append("no camera drift — the frame stays locked for the whole shot")
    if beat in ("Hook", "Button"):
        restrictions.append("no slow fade-in — the first frame must already read")
    return restrictions
BEATS = [
    ("Hook", "Open on the strongest visual moment. No slow intro."),
    ("Setup", "Show who / where / what, in one clear image."),
    ("Build", "Add context, a second detail, or a step forward."),
    ("Turn", "Something changes: a discovery, a joke, a problem."),
    ("Escalation", "Raise the stakes or the emotion."),
    ("Detail", "One close-up that proves quality / feeling."),
    ("Reaction", "Show the human (or character) response."),
    ("Payoff", "Deliver the emotion the hook promised."),
    ("Callback", "Echo the hook image with a new meaning."),
    ("Button", "End on a memorable still frame, easy to loop or share."),
]


@dataclass
class Shot:
    index: int
    beat: str
    seconds: float
    start: float
    end: float
    visual_prompt: str
    negative_prompt: str
    camera: str
    voiceover_en: str
    note: str
    asset_refs: list[str]
    start_state: dict
    end_state: dict
    cut_point: dict
    start_snapshot_id: str = "SNAP-00"
    end_snapshot_id: str = "SNAP-01"
    restrictions: list[str] = None  # filled by make_storyboard; see BASE_RESTRICTIONS
    # Storyboard grammar v2 fields (defaults keep hand-built boards valid).
    shot_size: str = "MS"
    size_band: int = 3
    camera_angle_deg: int = 0
    camera_move: str = ""
    screen_direction: str = "left to right"
    eyeline: str = ""
    cut_reason: str = ""
    transition_in: dict = None
    energy: float = 0.5
    verb_task: str = ""
    rhythm: str = ""
    move_spec: dict = None
    is_beauty_closeup: bool = False
    is_insert: bool = False
    is_reaction: bool = False
    # Prop state chain (v1.5): the signature prop carries structured
    # state (position / holder / condition) shot to shot, exactly like
    # the character start/end state chain.
    start_prop_state: dict = None
    end_prop_state: dict = None
    prop_action: str = ""
    # Dance choreography (v1.5, dance genre only): bar/phrase/accent.
    choreography: dict = None
    # Motion design (v2.1): quantified timing spec — personality,
    # easing, duration band, overshoot budget, Disney defaults.
    # The same numbers ride in visual_prompt as a Motion design
    # sentence; make_storyboard fills both from the genre's
    # default personality.
    motion_design: dict = None
    # Narrative beat layer (v1.7): the shot's story job — role, McKee
    # value charge, causal link, information gap, setup/payoff refs
    # and micro-reward times. Defaults keep hand-built boards valid;
    # make_storyboard fills them from narrative.build_narrative.
    beat_role: str = ""
    value_name: str = ""
    value_before: str = "0"
    value_after: str = "0"
    causal_link: str = "and_then"
    info_gap: float = 0.0
    open_question: str = ""
    setup_ref: str = ""
    payoff_ref: str = ""
    micro_reward: str = ""
    micro_reward_times: list = None
    obstacle_intro: bool = False
    want_progress: float = 0.0

    def __post_init__(self):
        if self.restrictions is None:
            self.restrictions = shot_restrictions(self.beat, self.camera)
        if self.transition_in is None:
            self.transition_in = {"type": "hard_cut", "audio_offset_s": 0.0}
        if self.micro_reward_times is None:
            self.micro_reward_times = []
        if self.move_spec is None:
            self.move_spec = {"move": self.camera_move, "start": "", "end": "",
                              "speed": "", "invariant": "subject stays on its screen side; axis unchanged"}


STATE_KEYS = ("posture", "motion", "gaze", "breath_fabric", "cut_progress_pct")

_DIRECTIONS = ["toward camera-left", "across the frame", "toward the camera",
               "away from the camera", "in a slow arc"]
_SPEEDS = ["a gathering walk, still speeding up", "a quickening stride",
           "full committed speed", "a decelerating glide",
           "a held, trembling near-stillness"]


def _opening_state() -> dict:
    """Shot 1 does not start from a statue: the character is alive and
    already breathing when the segment opens — a frozen neutral pose
    at the head of every clip is what makes stitched video feel
    lifeless (the 'reset' feel)."""
    return {
        "posture": "alive at rest — weight shifting softly from foot to foot, chest rising, nothing posed",
        "motion": "the first movement is already beginning; there is no still frame and no neutral pose",
        "gaze": "gaze settles onto the action's target as the movement starts",
        "breath_fabric": "a fresh inhale; hair and loose fabric still, then stirring as the body commits",
        "cut_progress_pct": 0,
    }


def _end_state(beat: str, index: int, pct: int = 50) -> dict:
    """The state a shot hands to the next one, at the action cut
    point: posture, motion (direction + speed), gaze, and the
    breath/fabric dynamics — all four, or the next shot has nothing
    to continue from."""
    return {
        "posture": (f"caught mid-{beat.lower()} — weight shifted onto the leading foot, "
                    "torso turned three-quarter, limbs between positions, nothing at rest"),
        "motion": (f"travelling {_DIRECTIONS[index % len(_DIRECTIONS)]} at "
                   f"{_SPEEDS[index % len(_SPEEDS)]} — momentum unfinished at the cut"),
        "gaze": "gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second",
        "breath_fabric": "mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled",
        "cut_progress_pct": pct,
    }


def state_to_text(state: dict) -> str:
    text = (f"posture: {state['posture']}; motion: {state['motion']}; "
            f"gaze: {state['gaze']}; breath & fabric: {state['breath_fabric']}")
    if state.get("cut_progress_pct"):
        text += f"; cut at {state['cut_progress_pct']}%"
    return text


def validate_state_chain(board: dict) -> list[str]:
    """The continuity contract: every shot's start_state must equal
    the previous shot's end_state, verbatim — posture, motion, gaze
    and breath/fabric alike. Only the viewpoint changes. Returns the
    list of violations (empty = the chain is watertight)."""
    problems: list[str] = []
    shots = board.get("shots", [])
    for i, s in enumerate(shots):
        for label in ("start_state", "end_state"):
            state = s.get(label)
            if not isinstance(state, dict) or any(k not in state for k in STATE_KEYS):
                problems.append(f"shot {i + 1}: {label} missing or incomplete "
                                f"(needs {', '.join(STATE_KEYS)})")
        if i and s.get("start_state") != shots[i - 1].get("end_state"):
            problems.append(f"shot {i + 1}: start_state does not equal "
                            f"shot {i} end_state — the motion chain is broken")
    return problems


# ---------------------------------------------------------------------------
# Prop state chain (v1.5). Props carry structured state (position /
# holder / condition) from shot to shot exactly like the character
# start_state/end_state chain: shot N+1 opens with the prop
# bit-identical to where shot N left it. A prop state may change only
# inside a shot, through a declared on-screen prop action — never
# across a cut. A fixed prop (the fixed-mug proof: one mug, three
# shots, zero moves) holds one state for the whole film. Movable
# props follow an action arc: hook rest -> turn pick-up -> payoff
# put-back, so the prop's journey is planned, not improvised.
# ---------------------------------------------------------------------------

PROP_ANCHOR = "its anchor spot in the scene, exactly where the hook beat placed it"
PROP_STATE_KEYS = ("prop", "position", "holder", "condition")


def _prop_resting() -> dict:
    return {"prop": "P01", "position": PROP_ANCHOR,
            "holder": "none — resting untouched",
            "condition": "untouched, exactly as placed"}


def _prop_held() -> dict:
    return {"prop": "P01",
            "position": "in C01's hand, raised clear of its anchor",
            "holder": "C01",
            "condition": "held steady, same grip and facing as when lifted"}


def _prop_settled() -> dict:
    return {"prop": "P01", "position": PROP_ANCHOR,
            "holder": "none — resting untouched",
            "condition": "settled back at its anchor, untouched again"}


def prop_arc(beat_names: list[str], fixed: bool = False,
             cont_state: dict | None = None) -> list[dict]:
    """Per-shot prop states for a beat plan. Returns one
    {start, end, action} dict per beat; the chain is continuous by
    construction (each start equals the previous end)."""
    states = []
    cur = dict(cont_state) if cont_state else _prop_resting()
    for i, name in enumerate(beat_names):
        start = dict(cur)
        held = not str(start.get("holder", "")).startswith("none")
        if fixed:
            action = ("none — the prop stays exactly where it rests; "
                      "the camera and the eyelines do the moving")
            end = dict(start)
        elif name == "Hook":
            action = ("introduced at its anchor and left resting"
                      if i == 0 and not cont_state
                      else "none — already resting at its anchor from the previous segment")
            end = dict(start)
        elif name in ("Detail", "Turn", "Escalation", "Build"):
            if not held:
                action = "C01's hand closes on the prop and lifts it clear of its anchor"
                end = _prop_held()
            else:
                action = "C01 turns the prop in the hand, grip unchanged"
                end = {"prop": "P01", "position": _prop_held()["position"],
                       "holder": "C01",
                       "condition": "turned in the hand, same grip, facing the light"}
        elif name in ("Payoff", "Button", "Callback"):
            if held:
                action = "the prop is set back down at its anchor and released"
                end = _prop_settled()
            else:
                action = "none — the prop rests at its anchor while the moment lands around it"
                end = dict(start)
        else:
            action = "none — the prop holds its state while the beat plays"
            end = dict(start)
        states.append({"start": start, "end": end, "action": action})
        cur = end
    return states


def prop_lock_line(label: str, fixed: bool, states: list[dict], i: int) -> str:
    """The per-shot prop lock sentence written into shot prompts."""
    st = states[i]["start"]
    if fixed:
        return (f"Prop lock @P01: {label} — fixed at its anchor in every "
                "shot, same position, same facing, untouched; hands stay "
                "clear of it.")
    if str(st.get("holder", "")).startswith("none"):
        return (f"Prop lock @P01: {label} rests at its anchor, untouched, "
                + ("exactly as placed in the opening frame."
                   if i == 0 else
                   "same position and facing as the previous shot."))
    return (f"Prop lock @P01: {label} stays in C01's hand, same grip and "
            "facing as the previous shot.")


def film_prop_lock_line(label: str, fixed: bool, states: list[dict]) -> str:
    """The film-level prop lock sentence for whole-film prompts."""
    if fixed:
        return prop_lock_line(label, True, states, 0)
    return (f"Prop lock @P01: {label} — one prop, one anchor; its position "
            "changes only inside a shot, on camera, and every shot opens "
            "with the prop exactly where the previous shot left it.")


def _prop_state_diff(a: dict | None, b: dict | None) -> list[str]:
    if not a or not b:
        return ["state"]
    return [k for k in ("position", "holder", "condition") if a.get(k) != b.get(k)]


def validate_prop_chain(board: dict) -> list[str]:
    """The prop continuity contract: state changes only inside a shot
    through a declared on-screen action; the cut contract carries the
    chained state; a fixed prop never moves; no teleporting across
    seams."""
    problems: list[str] = []
    shots = board.get("shots", [])
    fixed = bool((board.get("prop_lock") or {}).get("fixed"))
    for i, s in enumerate(shots):
        start, end = s.get("start_prop_state"), s.get("end_prop_state")
        if not start or not end:
            continue
        in_diff = _prop_state_diff(start, end)
        action = s.get("prop_action") or ""
        if in_diff and (not action or action.startswith("none")):
            problems.append(
                f"shot {i + 1}: prop state changes ({'/'.join(in_diff)}) "
                "with no on-screen prop action — the change must be shown, "
                "not implied")
        cp_state = (s.get("cut_point") or {}).get("prop_state")
        if cp_state is not None and cp_state != end:
            problems.append(
                f"shot {i + 1}: cut_point.prop_state disagrees with "
                "end_prop_state — the cut contract must carry the chained state")
        if fixed and shots and start != shots[0].get("start_prop_state"):
            problems.append(
                f"shot {i + 1}: fixed prop moved — a locked prop holds one "
                "state for the whole film")
        if i and shots[i - 1].get("end_prop_state"):
            seam_diff = _prop_state_diff(shots[i - 1]["end_prop_state"], start)
            if seam_diff:
                problems.append(
                    f"seam {i}->{i + 1}: prop state changes across the cut "
                    f"({'/'.join(seam_diff)}) — a prop cannot teleport or "
                    "change hands without an on-screen action")
    return problems


# ---------------------------------------------------------------------------
# Dance choreography (v1.5). Dance is counted in bars of eight: every
# shot carries a choreography phrase, bars advance one per shot, and
# every cut lands exactly on its musical accent (the accent time is
# the shot's end time, so the cut and the downbeat are one event).
# The dance action signature leads with the hips, arms lagging the
# torso, turns pivoting on the ball of the foot; costume motion is
# written per style because fabric carries the motion between shots.
# ---------------------------------------------------------------------------

DANCE_STYLES: dict[str, dict] = {
    "ballet": {
        "label_en": "Ballet-modern", "label_zh": "优雅芭蕾现代舞",
        "default_tempo": "slow",
        "music": "lyrical piano and strings in 3/4",
        "costume": "a flowing layered skirt over a fitted bodice; the skirt lifts on each turn and settles a fraction after the body, the hem tracing the arc of the leg",
        "signature": {
            "centre_of_gravity": "weight rides low through the hips; every shift travels hip-first and the upper body answers",
            "force_sequence": "hips first: hips -> torso -> arms -> fingertips; the arms arrive a fraction after the torso and that lag is the line",
            "speed_curve": "long glides between quick accents; turns gather slowly and resolve in one clean arrival",
            "dominant_side": "the right leg leads the traveling steps; the left arm carries the long line",
            "breath_pattern": "breath marks the phrase ends: the inhale gathers the body, the exhale releases the line",
            "settle_habit": "each phrase settles into a held line for one full count before the next begins",
        },
        "phrases": [
            "opening phrase: weight settles through the hips, arms unfold from the sternum into a long line, first slow turn on the ball of the foot",
            "build phrase: traveling steps carry her across the frame, the skirt catching air, arms lagging the torso by half a beat",
            "accent phrase: the turn resolves into a held line exactly on the downbeat, chin lifted, gaze steady",
        ],
    },
    "classical": {
        "label_en": "Classical Chinese dance", "label_zh": "中国古典舞",
        "default_tempo": "slow",
        "music": "guqin and soft strings, unhurried and spacious",
        "costume": "a silk costume with long water sleeves; the sleeves trail in arcs behind every arm movement and settle like slow water",
        "signature": {
            "centre_of_gravity": "weight sinks through the waist; the torso spirals from the waist and the limbs follow the spiral",
            "force_sequence": "waist first: waist -> torso -> shoulders -> sleeves; the sleeve tips arrive last and draw the curve",
            "speed_curve": "movement gathers and releases like breath; stillness inside the motion, accents soft and round",
            "dominant_side": "the left hand leads the sleeve work; the gaze follows the leading hand",
            "breath_pattern": "breath leads every phrase: the inhale lifts the chest, the exhale pours the sleeves out",
            "settle_habit": "each phrase settles into a curved held shape, sleeves still drifting for one count after the body stops",
        },
        "phrases": [
            "opening phrase: the waist turns first, one water sleeve pours out in a long arc, gaze following the fingertips",
            "build phrase: small gliding steps under a turning torso, both sleeves circling, the body spiraling through the waist",
            "accent phrase: the sleeves settle into a held curve on the downbeat, chin lowered, one hand at the brow",
        ],
    },
    "kpop": {
        "label_en": "K-pop stage", "label_zh": "K-pop 舞台舞",
        "default_tempo": "fast",
        "music": "a driving pop stage track with a hard downbeat",
        "costume": "a fitted stage outfit with fringe and sequin detail; fringe snaps on every accent and the sequins catch the light as she turns",
        "signature": {
            "centre_of_gravity": "weight stays springy through the knees; isolations stack chest over hips in clean layers",
            "force_sequence": "hips first: hips -> chest -> shoulders -> arms; each layer hits its accent a fraction after the one below",
            "speed_curve": "sharp hits on the accents, clean freezes between; no movement drifts off the beat",
            "dominant_side": "the right shoulder leads the isolations; the head snaps last on every accent",
            "breath_pattern": "breath stays short and controlled; the exhale lands with each hit",
            "settle_habit": "each phrase locks into a freeze for one count, gaze straight into the lens",
        },
        "phrases": [
            "opening phrase: chest isolations stack over the hips, arms slicing clean lines, hair swinging with the turns",
            "build phrase: traveling steps with shoulder hits on every accent, a hair flip exactly on the downbeat",
            "accent phrase: the final hit locks into a freeze on the downbeat, gaze into the lens, fringe still swinging",
        ],
    },
    "latin": {
        "label_en": "Latin", "label_zh": "拉丁舞",
        "default_tempo": "mid",
        "music": "Latin percussion and piano montuno, syncopated and warm",
        "costume": "a ruffled skirt that flares wide on every spin and snaps back as the hips settle; the hem keeps the rhythm visible",
        "signature": {
            "centre_of_gravity": "weight rolls through the hips in a figure-eight; the ribcage answers a fraction behind",
            "force_sequence": "hips first: hips -> ribs -> shoulders -> arms; the arms frame the hip work and arrive last",
            "speed_curve": "staccato footwork under a rolling hip line; spins gather fast and stop dead on the accent",
            "dominant_side": "the left hip leads the figure-eight; the right arm carries the frame",
            "breath_pattern": "breath rides the syncopation: quick inhales on the off-beats, the exhale on the settle",
            "settle_habit": "each phrase settles with the hips completing the figure-eight, skirt still flaring for one count",
        },
        "phrases": [
            "opening phrase: the hips roll through a figure-eight, arms framing the line, one clean spin on the ball of the foot",
            "build phrase: staccato traveling steps, the ruffled skirt flaring on each turn, head snapping to the new focus",
            "accent phrase: the spin stops dead on the downbeat, hips settled, skirt snapping back into place",
        ],
    },
}

DANCE_TEMPOS: dict[str, dict] = {
    "slow": {"label_en": "Slow / lyrical", "label_zh": "慢板抒情",
             "feel": "a slow lyrical tempo, phrases breathing in long counts of eight"},
    "mid": {"label_en": "Mid-tempo groove", "label_zh": "中速律动",
            "feel": "a mid-tempo groove, one clear accent closing every bar of eight counts"},
    "fast": {"label_en": "Fast / driving", "label_zh": "快板推进",
             "feel": "a driving fast tempo, accents doubling up toward the final phrase"},
}

# Dance camera grammar: orbit establishes the full body, low tracking
# carries the traveling steps, the accent push-in lands the beauty
# close-up exactly on the downbeat.
DANCE_MOVES = {
    "Hook": "slow orbit around the dancer, already moving on frame one",
    "Turn": "low tracking shot gliding beside the traveling steps",
    "Payoff": "push-in to beauty close-up landing exactly on the musical accent",
}

DANCE_MECHANICS = ("Dance mechanics: turns pivot on the ball of the supporting "
                   "foot, weight always travels over the standing leg, every "
                   "arm line completes to the fingertips, hair and fabric "
                   "lag the body by half a beat.")

# Element-style mechanics guardrails (named elements, never imperative
# sentences): complete limbs, five fingers, feet never reversed, no
# floating — the failure modes dance generation actually produces.
DANCE_GUARDRAILS = ("complete limbs with correct anatomy, feet pointing along "
                    "the leg line, hands with five natural fingers, no extra "
                    "limbs, no fused or missing fingers, no reversed feet, "
                    "no floating above the floor")


_DANCE_STYLE_CUES = [
    ("kpop", ("k-pop", "kpop", "韩舞", "女团")),
    ("latin", ("latin", "salsa", "rumba", "拉丁", "伦巴", "恰恰")),
    ("classical", ("classical chinese", "water sleeve", "guqin", "hanfu",
                   "古典舞", "水袖", "古琴", "汉服")),
    ("ballet", ("ballet", "芭蕾")),
]


def detect_dance_style(idea: str) -> str | None:
    """Style cue detection from the idea text (explicit style wins;
    continuations inherit before this is consulted)."""
    low = (idea or "").lower()
    for style_id, cues in _DANCE_STYLE_CUES:
        if any(cue in low for cue in cues):
            return style_id
    return None


def resolve_dance(dance_style: str | None = None, tempo: str | None = None,
                  cont: dict | None = None) -> dict:
    """Resolve the dance identity for a segment. A continuation
    inherits the previous segment's style, tempo and bar count
    verbatim, like the character lock; a fresh segment takes the
    requested style (default ballet-modern, the elegant default) and
    its default tempo."""
    cont_dance = (cont or {}).get("dance") or {}
    style_id = cont_dance.get("style") or (
        dance_style if dance_style in DANCE_STYLES else "ballet")
    style = DANCE_STYLES[style_id]
    tempo_id = cont_dance.get("tempo") or (
        tempo if tempo in DANCE_TEMPOS else style["default_tempo"])
    return {
        "style": style_id,
        "style_label": style["label_en"],
        "style_label_zh": style["label_zh"],
        "tempo": tempo_id,
        "tempo_feel": DANCE_TEMPOS[tempo_id]["feel"],
        "music": style["music"],
        "costume": style["costume"],
        "phrases": list(style["phrases"]),
        "bar_offset": int((cont or {}).get("dance_bars", 0)),
        "bars": 3,
    }


def dance_lines(dance: dict) -> list[str]:
    """The dance identity lines written into prompts."""
    return [
        f"Dance: {dance['style_label']} — {dance['tempo_feel']}. "
        "Choreography is counted in bars of eight; every cut lands on a "
        "musical accent.",
        f"Costume in motion: {dance['costume']}.",
        DANCE_MECHANICS,
    ]


def validate_dance(board: dict) -> list[str]:
    """The dance grammar contract: every shot carries a choreography
    phrase, bars advance one per shot, every cut lands exactly on its
    musical accent, and the peak shot's camera arrives with the
    downbeat."""
    problems: list[str] = []
    if board.get("genre") != "dance" and not board.get("dance"):
        return problems
    shots = board.get("shots", [])
    for i, s in enumerate(shots):
        choreo = s.get("choreography") or {}
        if not choreo.get("phrase"):
            problems.append(f"shot {i + 1}: dance shot carries no choreography phrase")
        acc = (s.get("cut_point") or {}).get("musical_accent")
        if not acc:
            problems.append(f"shot {i + 1}: dance cut carries no musical "
                            "accent — dance cuts land on accents")
        elif abs(acc.get("time_s", -1) - s.get("end", -2)) > 0.05:
            problems.append(f"shot {i + 1}: cut misses the musical accent "
                            f"(accent at {acc.get('time_s')}s, shot ends at "
                            f"{s.get('end')}s)")
        if i:
            prev_choreo = shots[i - 1].get("choreography") or {}
            if choreo.get("bar") is not None and prev_choreo.get("bar") is not None \
                    and choreo["bar"] != prev_choreo["bar"] + 1:
                problems.append(f"seam {i}->{i + 1}: choreography bars do not "
                                f"advance by one ({prev_choreo['bar']} -> "
                                f"{choreo['bar']})")
    if shots:
        peak = max(shots, key=lambda s: s.get("energy", 0))
        if "accent" not in (peak.get("camera_move") or "").lower():
            problems.append("dance peak shot camera does not land on the "
                            "accent — the beauty close-up push-in must arrive "
                            "with the downbeat")
    return problems


# ---------------------------------------------------------------------------
# asset_refs consistency (v1.5, generalized v1.9). Every asset a shot
# names — in its prompt, its state chain, its cut contract or its
# prop states — must appear in asset_refs. The fixed-mug sample
# shipped shot 2 naming P01 in its cut contract while asset_refs
# omitted it; this validator exists so that bug class is caught
# mechanically, and generation derives asset_refs from the same
# function so the two cannot drift. Since v1.9 the mention rule
# lives in assets.scan_asset_mentions: generic @ID mentions
# (@C01, @PRD01, @KF02 ...) intersected with the board's declared
# registry, with the old character/setting/prop-state heuristics
# kept as the C01/S01/P01 fallback for pre-v1.9 boards.
# ---------------------------------------------------------------------------

def named_asset_ids(shot: dict, declared=None) -> list[str]:
    """Asset ids a shot names, by the shared generation/validation rule.

    ``declared`` is the board's registry ids; with None the legacy
    C01/S01/P01 trio is assumed, so pre-v1.9 callers and boards
    behave exactly as before."""
    return _scan_asset_mentions(shot, declared)


def validate_asset_refs(board: dict) -> list[str]:
    """Asset reference problems as flat strings (the v1.5 format).

    Errors: a shot naming an asset it does not reference, a
    reference to an unregistered id, a prompt mentioning an
    unregistered @ID, a keyframe whose SNAP reference disagrees
    with the shot boundaries. Warnings (prefixed ``warning:``): a
    registered asset no shot references. Structured detail lives in
    assets.validate_refs; this keeps the list[str] shape existing
    callers (validate_storyboard_grammar) consume."""
    problems: list[str] = []
    declared = [a.get("id") for a in board.get("assets", [])
                if isinstance(a, dict) and a.get("id")]
    for i, s in enumerate(board.get("shots", [])):
        refs = s.get("asset_refs") or []
        named = named_asset_ids(s, declared) if declared \
            else named_asset_ids(s)
        for asset_id in named:
            if asset_id not in refs:
                problems.append(
                    f"shot {i + 1}: asset_refs misses {asset_id} — the shot "
                    "names it in its prompt/state but does not reference it")
        for asset_id in refs:
            if declared and asset_id not in declared:
                problems.append(
                    f"shot {i + 1}: asset_refs lists unknown asset {asset_id}")
    if declared:
        for issue in _validate_refs(board)["issues"]:
            kind = issue.get("kind")
            if kind == "unreferenced":
                problems.append(f"warning: {issue['msg']}")
            elif kind in ("keyframe_snapshot", "duplicate_id"):
                problems.append(issue["msg"])
            elif kind == "unknown_ref" and "mentions @" in issue["msg"]:
                problems.append(issue["msg"])
    return problems


def validate_snapshot_chain(board: dict) -> list[str]:
    """The snapshot contract (v1.3): every shot boundary is a named
    snapshot. Shot 1 starts at ``SNAP-00`` (or at an external
    ``<segment>/SNAP-NN`` id when a batch segment continues a
    previous one); shot *n* ends at ``SNAP-{n:02d}`` and shot
    *n+1* starts at that same id — the frame the next generation
    must reproduce before it moves. The tail frame names the final
    snapshot, and every asset reference must resolve to a declared
    asset. Returns violations (empty = the chain is watertight)."""
    problems: list[str] = []
    shots = board.get("shots", [])
    asset_ids = {a.get("id") for a in board.get("assets", [])}
    seen_ends: set[str] = set()
    for i, s in enumerate(shots):
        start_id, end_id = s.get("start_snapshot_id"), s.get("end_snapshot_id")
        if not start_id or not end_id:
            problems.append(f"shot {i + 1}: missing start/end snapshot id")
            continue
        if end_id in seen_ends:
            problems.append(f"shot {i + 1}: end snapshot {end_id} is not unique")
        seen_ends.add(end_id)
        # A continuation segment numbers its snapshots from the previous
        # segment's tail (SNAP-03 -> SNAP-06), declared via
        # continuity.from_snapshot_id; standalone boards start at 0.
        offset = 0
        ext = board.get("continuity", {}).get("from_snapshot_id", "")
        if isinstance(ext, str) and ext.startswith("SNAP-") and ext[5:].isdigit():
            offset = int(ext[5:])
        expected_end = f"SNAP-{offset + i + 1:02d}"
        if end_id != expected_end:
            problems.append(f"shot {i + 1}: end snapshot is {end_id}, expected {expected_end}")
        if i == 0:
            external = board.get("continuity", {}).get("from_snapshot_id")
            if external and start_id != external:
                problems.append(f"shot 1: start snapshot {start_id} does not "
                                f"continue the declared {external}")
            elif not external and start_id != "SNAP-00":
                problems.append(f"shot 1: start snapshot is {start_id}, expected SNAP-00")
        elif start_id != shots[i - 1].get("end_snapshot_id"):
            problems.append(f"shot {i + 1}: starts at {start_id} but shot {i} "
                            f"ended at {shots[i - 1].get('end_snapshot_id')} — "
                            "the snapshot chain is broken")
        for ref in s.get("asset_refs", []):
            if asset_ids and ref not in asset_ids:
                problems.append(f"shot {i + 1}: asset ref {ref} is not declared")
    tail = board.get("tail_frame", {})
    if shots and tail.get("snapshot_id") != shots[-1].get("end_snapshot_id"):
        problems.append("tail frame does not name the final shot's end snapshot")
    return problems


def _key_matches(key: str, low: str) -> bool:
    # ASCII keys match on word boundaries so "ad" does not fire inside "bread";
    # CJK keys match as substrings (no word boundaries in Chinese text).
    if key.isascii():
        return re.search(rf"\b{re.escape(key)}\b", low) is not None
    return key in low


def detect_genre(idea: str) -> tuple[str, dict]:
    """Most key hits wins (ties keep table order): with 32 genres a
    specific pack (beauty: 化妆+妆) must outrank a generic one
    (education: 教程) on a makeup-tutorial idea, while single-hit
    ideas keep the historical first-match behaviour."""
    low = idea.lower()
    best_name, best_g, best_hits = "general", DEFAULT_GENRE, 0
    for name, g in GENRES.items():
        hits = sum(1 for k in g["keys"] if _key_matches(k, low))
        if hits > best_hits:
            best_name, best_g, best_hits = name, g, hits
    return best_name, best_g


def split_subject(idea: str) -> str:
    s = re.sub(r"\s+", " ", idea.strip().strip("。.!！"))
    return s[:120] if s else "an original character in a memorable scene"


def _truncate_words(text: str, limit: int = 60) -> str:
    """Truncate to ``limit`` chars without cutting mid-word.

    Text at or under the limit is returned unchanged. Longer text is
    cut at the last space within the limit and marked with an
    ellipsis; text with no usable space (a single long word, CJK
    prose) is hard-cut at the limit, also with an ellipsis.
    """
    if len(text) <= limit:
        return text
    cut = text[:limit]
    space = cut.rfind(" ")
    if space > 0:
        cut = cut[:space].rstrip()
    return cut + "…"


# ---------------------------------------------------------------------------
# Storyboard grammar v2 (v1.4): professional shot sequencing, parameterised.
#
# Sources (research round 2026-12-06, promptforge-research/film-grammar-round.md):
# film-school canon (Arijon triangle principle & scene matching, Murch Rule of
# Six / blink thesis, StudioBinder continuity rules, HSM CINE/FILM courses)
# plus measured pacing data (Cutting & Candan, Follows/Cinemetrics ASL bands).
# Rules are re-implemented as parameters, not copied text.
#
# What v2 fixes over the v1 planner: equal-length shots (metronome), mechanical
# camera cycling (the turn beat jumping back to a wide), and cut points that
# named no concrete action. v2 plans a tightening size arc, an energy-curve
# duration allocation, a locked axis with opposed eyelines, a motivated cut
# and a typed transition at every seam, and validates the whole board against
# the grammar before returning it. Our own layer stays: the 33-50% action cut
# with shared phase, the verbatim state chain, and the SNAP chain.
# ---------------------------------------------------------------------------

SIZE_BANDS = ["EWS", "WS", "MWS", "MS", "MCU", "CU", "ECU"]  # index = band
SIZE_LABELS = {
    "EWS": "extreme wide shot",
    "WS": "wide shot",
    "MWS": "medium wide shot",
    "MS": "medium shot",
    "MCU": "medium close-up",
    "CU": "close-up",
    "ECU": "extreme close-up",
}
# Lens feel per band (full-frame equivalent) — written into prompts so the
# generator renders the intended scale instead of guessing.
SIZE_LENS = {
    "EWS": "24mm", "WS": "28mm", "MWS": "35mm", "MS": "40mm",
    "MCU": "50mm", "CU": "85mm", "ECU": "100mm macro",
}

# Beat plans by shot count: (beat, size band, energy 0-1, duration weight).
# Shape rules baked in: geography first (wide), sizes tighten as energy
# rises, the beauty close-up sits on the peak beat, an insert is budgeted
# from 5 shots up, a reaction follows the turn, and long boards re-establish
# at the end (the button re-frames the opening geography).
BEAT_PLANS = {
    1: [("Hook", 4, 0.95, 1.0)],
    2: [("Hook", 2, 0.9, 0.9), ("Payoff", 5, 1.0, 1.5)],
    3: [("Hook", 1, 0.9, 0.85), ("Turn", 4, 0.95, 0.9), ("Payoff", 5, 1.0, 1.5)],
    4: [("Hook", 1, 0.9, 0.85), ("Build", 3, 0.7, 1.0),
        ("Turn", 4, 0.95, 0.9), ("Payoff", 5, 1.0, 1.5)],
    5: [("Hook", 1, 0.9, 0.85), ("Build", 3, 0.65, 1.05),
        ("Detail", 5, 0.8, 0.55), ("Turn", 4, 0.95, 0.9),
        ("Payoff", 5, 1.0, 1.5)],
    6: [("Hook", 1, 0.9, 0.85), ("Setup", 2, 0.55, 1.15),
        ("Build", 3, 0.7, 1.0), ("Detail", 5, 0.8, 0.55),
        ("Turn", 4, 0.95, 0.9), ("Payoff", 5, 1.0, 1.5)],
    7: [("Hook", 1, 0.9, 0.85), ("Setup", 3, 0.55, 1.15),
        ("Build", 4, 0.7, 1.0), ("Detail", 6, 0.8, 0.5),
        ("Turn", 5, 0.95, 0.9), ("Reaction", 4, 0.85, 0.7),
        ("Payoff", 5, 1.0, 1.5)],
    8: [("Hook", 1, 0.9, 0.85), ("Setup", 2, 0.55, 1.15),
        ("Build", 3, 0.7, 1.0), ("Detail", 5, 0.8, 0.55),
        ("Escalation", 4, 0.85, 0.85), ("Turn", 5, 0.95, 0.9),
        ("Reaction", 4, 0.85, 0.7), ("Payoff", 5, 1.0, 1.5)],
    9: [("Hook", 1, 0.9, 0.85), ("Setup", 2, 0.55, 1.15),
        ("Build", 3, 0.7, 1.0), ("Detail", 5, 0.8, 0.55),
        ("Escalation", 4, 0.85, 0.85), ("Turn", 5, 0.95, 0.9),
        ("Reaction", 4, 0.85, 0.7), ("Callback", 3, 0.75, 1.0),
        ("Payoff", 5, 1.0, 1.5)],
    10: [("Hook", 1, 0.9, 0.85), ("Setup", 2, 0.55, 1.15),
         ("Build", 3, 0.7, 1.0), ("Detail", 5, 0.8, 0.55),
         ("Escalation", 4, 0.85, 0.85), ("Turn", 5, 0.95, 0.9),
         ("Reaction", 4, 0.85, 0.7), ("Callback", 3, 0.75, 1.0),
         ("Payoff", 5, 1.0, 1.5), ("Button", 2, 0.6, 1.3)],
}

# Camera move per beat role — motivated, never decorative. Each move is
# sealed: one primary move per shot with a written start, end, speed and
# invariant, so the generator cannot improvise a second move mid-shot.
# (Move names are the standard cinematography vocabulary: pan rotates in
# place, truck/dolly translate — they are not interchangeable.)
BEAT_MOVES = {
    "Hook": "slow push-in, already moving on frame one",
    "Setup": "gentle tracking drift that settles",
    "Build": "slow dolly-in",
    "Detail": "locked macro frame, micro drift only",
    "Escalation": "handheld breathing, slight forward pressure",
    "Turn": "quick push-in that stops dead on the turn",
    "Reaction": "locked frame — the face does the moving",
    "Callback": "slow pull-back to the opening framing",
    "Payoff": "very slow push-in, then hold",
    "Button": "locked wide, held",
}

BEAT_MOVE_SPECS = {
    "Hook": {"move": "dolly-in", "start": "already in motion on frame one",
             "end": "one size tighter by the cut", "speed": "slow, constant",
             "invariant": "subject centred on its screen side; no pan"},
    "Setup": {"move": "tracking", "start": "wide, geography readable",
              "end": "settled on the subject's position", "speed": "gentle, decelerating",
              "invariant": "travel direction stays left to right"},
    "Build": {"move": "dolly-in", "start": "medium framing",
              "end": "closer, intent rising", "speed": "slow, constant",
              "invariant": "no angle change during the move"},
    "Detail": {"move": "static", "start": "macro frame locked on the detail",
               "end": "same frame", "speed": "micro drift only",
               "invariant": "the detail never leaves the centre third"},
    "Escalation": {"move": "handheld", "start": "breathing frame",
                   "end": "slight forward pressure at the cut", "speed": "alive, small amplitude",
                   "invariant": "no whip, no roll"},
    "Turn": {"move": "dolly-in", "start": "approaching",
             "end": "stops dead on the turn beat", "speed": "quick, then zero",
             "invariant": "the stop lands on the action's peak"},
    "Reaction": {"move": "static", "start": "locked on the face",
                 "end": "same frame", "speed": "zero — the face does the moving",
                 "invariant": "eyeline stays opposed to the previous shot"},
    "Callback": {"move": "dolly-out", "start": "close on the echo of the hook image",
                 "end": "the opening framing, re-read with new meaning", "speed": "slow",
                 "invariant": "same side of the axis as shot 1"},
    "Payoff": {"move": "dolly-in", "start": "close",
               "end": "beauty framing, then hold", "speed": "very slow, easing to still",
               "invariant": "face holds the centre third; nothing crosses the frame"},
    "Button": {"move": "static", "start": "re-established wide",
               "end": "held final frame", "speed": "zero",
               "invariant": "geography matches the opening shot"},
}

# Rhythm label per beat (the shot's job in the scene's tempo).
BEAT_RHYTHM = {
    "Hook": "strike", "Setup": "settle", "Build": "gather", "Detail": "punctuate",
    "Escalation": "press", "Turn": "snap", "Reaction": "breathe",
    "Callback": "echo", "Payoff": "hold", "Button": "release",
}

# Situation tag per genre: name the scene's dramatic situation first, then
# the beat plan serves it (core combination locked ~80%, variation ~15%,
# one enhancement shot ~5% — the insert).
GENRE_SITUATIONS = {
    "healing": "quiet companionship — two people, one small kindness",
    "comedy": "escalation — a small absurdity snowballs past the point of dignity",
    "epic": "confrontation — a lone figure commits to the decisive action",
    "romance": "approach — two people close a distance that matters",
    "product": "reveal — an object earns its close-up",
    "education": "demonstration — a process becomes visible step by step",
    "travel": "arrival — a traveller meets a place for the first time",
    "horror": "dread — something in the frame is wrong and getting closer",
    "kids": "wonder — a small character discovers the world",
    "tech": "capability — a tool does the thing it promises, visibly",
    "noir": "suspicion — a figure moves through a city that is watching",
    "cyberpunk": "overload — a character navigates a city of signals",
    "documentary": "witness — the camera stays while reality unfolds",
    "food": "craft — hands make something worth tasting",
    "sports": "contest — effort meets resistance at full speed",
    "dance": "one dancer, one piece of music, three phrases — the choreography is the story; every cut lands on an accent and the fabric carries the motion between shots",
    "history": "reckoning — a recorded choice meets its recorded consequence",
    "drama": "reversal — a status quo breaks in front of witnesses",
    "pets": "devotion — a small animal chooses its person, again",
    "asmr": "texture — a sound is made slowly enough to feel",
    "beauty": "transformation — a face or look changes state on camera",
    "wuxia": "honour — a debt or vow comes due at sword-point",
    "fitness": "effort — a body negotiates with its limit",
    "knowledge": "claim — one idea is stated, evidenced, and left standing",
    "mystery": "clue — an object refuses to fit the story told about it",
    "scifi": "scale — a human decision inside an inhuman vastness",
    "home": "remaking — a space becomes the life it was meant to hold",
    "cars": "motion — machine and road agree on a direction",
    "music": "performance — a song takes over the room",
    "nature": "patience — a wild process unfolds at its own speed",
    "workplace": "negotiation — people trade status, credit, and time",
    "gaming": "mastery — a player reads a system faster than it reads them",
    "general": "one clear dramatic situation — a subject, an action, a turn",
}

# Why each cut exists (Murch: a cut must be motivated). One trigger per seam.
BEAT_CUT_REASONS = {
    "Hook": "new_information",
    "Setup": "new_information",
    "Build": "rhythm",
    "Detail": "new_information",
    "Escalation": "action_phase",
    "Turn": "action_phase",
    "Reaction": "reaction",
    "Callback": "thought_completion",
    "Payoff": "thought_completion",
    "Button": "thought_completion",
}

# Azimuth candidates (degrees around the subject, all on the declared side
# of the axis). The planner picks the first that satisfies the 30-degree /
# 2-band rule against the previous shot.
_AZIMUTH_CANDIDATES = [0, -35, 35, -50, 50, -20, 20]

# Concrete seam actions: verb extraction from the idea (EN + ZH), so the
# cut point names a real movement instead of "the hook action".
_ACTION_VERBS = [
    ("ride", "the pedalling motion, wheels turning"),
    ("bicycle", "the pedalling motion, wheels turning"),
    ("cycle", "the pedalling motion, wheels turning"),
    ("骑", "the pedalling motion, wheels turning"),
    ("walk", "the stride, weight rolling heel to toe"),
    ("散步", "the stride, weight rolling heel to toe"),
    ("run", "the stride at full stretch"),
    ("跑", "the stride at full stretch"),
    ("carry", "the carrying sway, balance shifting"),
    ("载", "the carrying sway, balance shifting"),
    ("pour", "the pour, liquid arcing"),
    ("倒", "the pour, liquid arcing"),
    ("open", "the opening swing"),
    ("打开", "the opening swing"),
    ("touch", "the reaching hand, fingers extending"),
    ("碰", "the reaching hand, fingers extending"),
    ("look", "the turning head, gaze sweeping"),
    ("看", "the turning head, gaze sweeping"),
    ("smile", "the smile arriving"),
    ("笑", "the smile arriving"),
    ("wave", "the waving hand"),
    ("挥", "the waving hand"),
    ("dance", "the turn, fabric flaring"),
    ("跳舞", "the turn, fabric flaring"),
    ("剑", "the sword swing, blade arcing"),
    ("sword", "the sword swing, blade arcing"),
    ("punch", "the punch travelling forward"),
    ("拳", "the punch travelling forward"),
    ("cook", "the stirring motion"),
    ("做饭", "the stirring motion"),
    ("drive", "the steering motion, road flowing past"),
    ("开车", "the steering motion, road flowing past"),
    ("swim", "the stroke, arm cutting the water"),
    ("游泳", "the stroke, arm cutting the water"),
    ("fly", "the banking glide"),
    ("飞", "the banking glide"),
]


_BEAT_ACTIONS = {
    "Detail": "the hand closing on the signature prop, fingers settling",
    "Reaction": "the breath catching, eyes shifting as it lands",
    "Payoff": "the defining gesture completing — this one is allowed to finish",
    "Button": "the held stillness after the gesture, fabric settling",
}


def _seam_action(idea: str, beat: str, index: int) -> str:
    if beat in _BEAT_ACTIONS:
        return _BEAT_ACTIONS[beat]
    low = idea.lower()
    for key, action in _ACTION_VERBS:
        if key in low:
            return action
    fallbacks = [
        "the leading gesture, hand and shoulder committing",
        "the weight shift into the next movement",
        "the turn of the head toward the new focus",
        "the reaching motion toward the signature prop",
        "the breath-led rise of the chest and shoulders",
    ]
    return fallbacks[index % len(fallbacks)]


def _pick_azimuth(prev_band: int | None, prev_az: int | None, band: int) -> int:
    if prev_band is None:
        return 0
    legal = [az for az in _AZIMUTH_CANDIDATES
             if abs(band - prev_band) >= 2 or abs(az - prev_az) >= 30]
    if not legal:
        return 35
    # Among legal angles prefer a decisive-but-civilised swing (~45
    # degrees): enough change to read as coverage, not a whip around
    # the subject. Angle variety is what makes independently generated
    # segments feel like coverage instead of one camera left running.
    return max(legal, key=lambda az: (-abs(abs(az - prev_az) - 45), -abs(az)))


def _transition_for(beat: str, index: int, prev_beat: str | None) -> dict:
    """Typed transition into this shot. Segment seams default to a J-cut
    (sound leads picture 0.5s — the audio bed hides the join); reactions
    take an L-cut so the previous beat lands on the listener; the insert
    that answers the hook's prop is a graphic match cut; dissolves are
    reserved for time passage (Callback/Button), never for hiding errors."""
    if index == 0:
        return {"type": "cut_in", "audio_offset_s": 0.0,
                "note": "opens mid-action; no fade-in, frame one already reads"}
    if beat == "Reaction":
        return {"type": "l_cut", "audio_offset_s": 0.5,
                "note": "previous shot's sound continues over the reaction — we watch the beat land"}
    if beat == "Detail" and prev_beat in ("Hook", "Build"):
        return {"type": "match_cut", "audio_offset_s": 0.0,
                "note": "graphic match: the signature prop fills the same screen position it held in the wider shot"}
    if beat in ("Callback", "Button"):
        return {"type": "dissolve", "audio_offset_s": 0.0, "duration_s": 0.8,
                "note": "time has passed — the dissolve says so; never used inside continuous time"}
    return {"type": "j_cut", "audio_offset_s": 0.5,
            "note": "next shot's sound arrives 0.5s before its picture; the unbroken audio bed hides the seam"}


def _allocate_durations(plan: list, total_seconds: float, platform: str) -> list[float]:
    """Energy-curve durations (R2) with repairs: payoff held longest,
    beauty close-up >= 1.5s, hook change within 3s on shorts, and no
    three near-equal shots in a row (R3 anti-metronome)."""
    weights = [p[3] for p in plan]
    total_w = sum(weights)
    durations = [round(total_seconds * w / total_w, 1) for w in weights]
    # Rounding drift lands on the longest shot, never the hook.
    drift = round(total_seconds - sum(durations), 1)
    if drift:
        i = max(range(len(durations)), key=lambda k: durations[k])
        durations[i] = round(durations[i] + drift, 1)
    # Hook: on shorts, something must change within 3s (P4). Cap shot 1 and
    # give the time to the payoff.
    # (With <=3 shots the hook cannot end at 3s without starving the
    # rest; its push-in move supplies the required early change.)
    if platform == "short" and len(durations) >= 4 and durations[0] > 3.0:
        excess = round(durations[0] - 3.0, 1)
        durations[0] = 3.0
        # The payoff is held longest (R2) but a single generated shot
        # drifts past ~6s; cap it and spread the rest over build shots.
        cap = max(4.0, total_seconds * 0.24)
        give = min(excess, max(0.0, round(cap - durations[-1], 1)))
        durations[-1] = round(durations[-1] + give, 1)
        rest = round(excess - give, 1)
        if rest > 0:
            mids = list(range(1, len(durations) - 1)) or [len(durations) - 1]
            share = round(rest / len(mids), 1)
            for k in mids:
                durations[k] = round(durations[k] + share, 1)
            durations[mids[-1]] = round(durations[mids[-1]] + (rest - share * len(mids)), 1)
    # Beauty close-up floor (P3): the peak shot holds >= 1.5s (scaled down
    # only when the whole board is very short).
    floor = min(1.5, total_seconds * 0.18)
    peak = max(range(len(plan)), key=lambda k: plan[k][2])
    if durations[peak] < floor:
        need = round(floor - durations[peak], 1)
        donor = max((k for k in range(len(durations)) if k != peak),
                    key=lambda k: durations[k])
        take = min(need, round(durations[donor] - 0.8, 1))
        if take > 0:
            durations[donor] = round(durations[donor] - take, 1)
            durations[peak] = round(durations[peak] + take, 1)
    # Anti-metronome (R3): break any run of 3 within +/-15% by shifting
    # 20% of the middle shot to its longer neighbour.
    for _ in range(6):
        broke = False
        for i in range(len(durations) - 2):
            a, b, c = durations[i], durations[i + 1], durations[i + 2]
            if max(a, b, c) <= min(a, b, c) * 1.15:
                shift = round(b * 0.2, 1)
                durations[i + 1] = round(b - shift, 1)
                durations[i + 2] = round(c + shift, 1)
                broke = True
                break
        if not broke:
            break
    return durations


def validate_storyboard_grammar(board: dict) -> list[str]:
    """The v2 grammar contract. Returns violations (empty = clean):
    size-band coverage, beauty close-up at the peak, the 30-degree/2-band
    rule, motivated cuts, transition legality, screen-direction lock,
    cut placement inside the movement, and anti-metronome pacing."""
    problems: list[str] = []
    shots = board.get("shots", [])
    if not shots:
        return ["board has no shots"]
    bands = [s.get("size_band") for s in shots]
    if len(shots) >= 3 and len(set(bands)) < 3:
        problems.append(f"only {len(set(bands))} shot-size bands — a scene "
                        "needs at least 3 (wide, medium, close) or it reads flat")
    beauty = [s for s in shots if s.get("is_beauty_closeup")]
    if not beauty:
        problems.append("no beauty close-up — every film owes the audience one "
                        "held close shot of its subject at the peak")
    else:
        peak_energy = max(s.get("energy", 0) for s in shots)
        if beauty[0].get("energy", 0) < peak_energy:
            problems.append("beauty close-up is not on the peak beat")
        floor = min(1.5, board.get("total_seconds", 0) * 0.18)
        if beauty[0].get("seconds", 0) < floor - 0.05:
            problems.append(f"beauty close-up held only {beauty[0].get('seconds')}s "
                            f"(needs >= {floor:.1f}s to read the face)")
    travel = board.get("axis", {}).get("travel_direction")
    for i, s in enumerate(shots):
        if not s.get("cut_reason"):
            problems.append(f"shot {i + 1}: no cut motivation — every cut must "
                            "cite new information, reaction, action phase, "
                            "thought completion, rhythm, or eyeline demand")
        tr = s.get("transition_in", {})
        if tr.get("type") == "dissolve" and s.get("beat") not in ("Callback", "Button"):
            problems.append(f"shot {i + 1}: dissolve inside continuous time — "
                            "dissolves signal elapsed time only")
        if travel and s.get("screen_direction") not in (travel, "neutral (on-axis reset)"):
            problems.append(f"shot {i + 1}: screen direction "
                            f"'{s.get('screen_direction')}' breaks the locked "
                            f"travel direction '{travel}' without a neutral reset")
        cp = s.get("cut_point", {})
        pct = cp.get("progress_pct", 0)
        if not (33 <= pct <= 50):
            problems.append(f"shot {i + 1}: cut at {pct}% of the movement — "
                            "match on action lands at 33-50%, before the velocity peak")
        if i:
            prev = shots[i - 1]
            dband = abs((s.get("size_band") or 0) - (prev.get("size_band") or 0))
            daz = abs((s.get("camera_angle_deg") or 0) - (prev.get("camera_angle_deg") or 0))
            if dband < 2 and daz < 30:
                problems.append(f"seam {i}->{i + 1}: only {daz} degrees and "
                                f"{dband} size band(s) apart — reads as a jump "
                                "cut (needs >=30 degrees or >=2 bands)")
            if dband >= 4 and s.get("transition_in", {}).get("type") not in ("match_cut", "dissolve"):
                problems.append(f"seam {i}->{i + 1}: {dband}-band size jump "
                                "without a match-cut motivation")
    for i in range(len(bands) - 2):
        if bands[i] == bands[i + 1] == bands[i + 2]:
            problems.append(f"shots {i + 1}-{i + 3}: three consecutive "
                            f"{SIZE_BANDS[bands[i]]} shots — vary the size or the scene stalls")
    # Prop state chain, dance grammar and asset_refs consistency
    # (v1.5): the prop opens every shot exactly where the previous
    # shot left it; dance cuts land on accents; every named asset is
    # referenced.
    problems += validate_prop_chain(board)
    problems += validate_dance(board)
    problems += validate_asset_refs(board)
    for i, s in enumerate(shots):
        ov = s.get("cut_point", {}).get("action_overlap_pct")
        if ov is not None and not (60 <= ov <= 80):
            problems.append(f"shot {i + 1}: action overlap {ov}% — shared phase "
                            "between segments must be 60-80%")
    durations = [s.get("seconds", 0) for s in shots]
    for i in range(len(durations) - 2):
        a, b, c = durations[i], durations[i + 1], durations[i + 2]
        if max(a, b, c) <= min(a, b, c) * 1.15:
            problems.append(f"shots {i + 1}-{i + 3}: near-equal durations "
                            f"({a}s/{b}s/{c}s) — metronome pacing")
    return problems



def _first_transition(cont: dict) -> dict:
    """How a continuation segment enters: a J-cut on the resumed action
    (sound leads, the motion carries the eye across the segment seam),
    or a dissolve when time has passed between segments."""
    if cont.get("time_skip"):
        return {"type": "dissolve", "audio_offset_s": 0.0, "duration_s": 0.8,
                "note": "time has passed since the previous segment — the dissolve says so; geography re-established in this shot"}
    return {"type": "j_cut", "audio_offset_s": 0.5,
            "note": "the previous segment's action resumes at its cut point; sound arrives 0.5s before picture so the segment seam hides inside the motion"}


# Deterministic continuation ideas per genre: three next beats that grow
# out of the genre's situation instead of restarting the film.
CONTINUATION_SUGGESTIONS = {
    "healing": ["they stop at a small café and share something warm",
                "the light turns golden as they reach the pier",
                "a small kindness passes between them without words"],
    "comedy": ["the small absurdity escapes into the street",
               "a bystander joins in and makes it worse",
               "the original plan finally works — backwards"],
    "epic": ["the opponent answers with a move of their own",
             "the ground itself becomes part of the fight",
             "a held breath before the decisive exchange"],
    "romance": ["their hands almost touch, then do",
                "they walk the last stretch side by side",
                "one of them says the small true thing"],
    "product": ["hands put the product to its real test",
                "the detail nobody notices until it matters",
                "the finished result in its natural place"],
    "education": ["the step where most people go wrong",
                  "the result appears and gets checked",
                  "the same method applied to a harder case"],
    "travel": ["the place reveals its quiet corner",
               "a local detail changes the plan",
               "the view that makes the trip make sense"],
    "horror": ["the wrong detail moves closer",
               "the safe place stops being safe",
               "silence, then the smallest possible sound"],
    "kids": ["the discovery gets a friend",
             "a tiny problem only small hands can fix",
             "the world turns out bigger and kinder"],
    "tech": ["the tool handles the messy real case",
             "the before/after side by side",
             "the feature nobody expected to need"],
    "noir": ["a figure watches from the far side of the street",
             "the clue points somewhere worse",
             "rain, a doorway, a decision"],
    "cyberpunk": ["the signal resolves into a face",
                  "the city answers back",
                  "one quiet human moment inside the noise"],
    "documentary": ["the work continues into its next hour",
                    "weather changes the terms",
                    "the subject notices the camera, briefly"],
    "food": ["the first taste, judged honestly",
             "the dish meets the table it was made for",
             "the cook's own small reward"],
    "sports": ["the resistance finds its rhythm",
               "the turning point nobody saw coming",
               "the final effort, everything spent"],
    "dance": ["a second phrase at a faster tempo, same costume, wider traveling steps",
              "a close-up verse where hands and face carry the phrase",
              "a final pose held as the music resolves, fabric settling slowly"],
    "history": ["the consequence arrives a generation later",
                "the rival camp answers with a document of its own",
                "the same road, walked by the loser this time"],
    "drama": ["the witness decides whose side the truth is on",
              "the reversal costs the winner something visible",
              "a quiet scene where nobody says the obvious thing"],
    "pets": ["the pet chooses the new person in the room",
             "a small routine becomes a ritual",
             "the house rearranges itself around the animal"],
    "asmr": ["the same texture at a slower tempo",
             "a second material answers the first",
             "the sound fades into room tone and stays there"],
    "beauty": ["the finished look meets daylight",
               "the same technique on a harder case",
               "the product after a full day of wear"],
    "wuxia": ["the spared opponent returns with a warning",
              "the vow is tested by an old friend",
              "the road to the next duel, walked alone"],
    "fitness": ["the same movement with one more rep than last time",
                "form breaks, resets, and holds",
                "the quiet minute after the effort"],
    "knowledge": ["the strongest counter-argument, answered with evidence",
                  "the claim applied to a case the viewer knows",
                  "what would change the conclusion"],
    "mystery": ["the clue fits — and accuses the wrong person",
                "a second object contradicts the first",
                "the room, re-read with the answer known"],
    "scifi": ["the vastness answers with indifference",
              "the small human ritual inside the huge machine",
              "the decision echoes somewhere far away"],
    "home": ["the finished room at a different hour",
             "the corner nobody planned becomes the favourite",
             "the same budget applied to the next room"],
    "cars": ["the road opens and the engine settles",
             "the parked car at dusk, cooling ticks audible",
             "the same route in worse weather"],
    "music": ["the chorus returns with the room singing",
              "the quiet verse after the loud one",
              "the last note, held past comfort"],
    "nature": ["the process completes one full cycle",
               "weather rewrites the scene",
               "the same place, one season later"],
    "workplace": ["the credit lands where it should — or doesn't",
                  "the meeting after the meeting",
                  "the small favour that changes the ledger"],
    "gaming": ["the system adapts to the player's trick",
               "the same fight at a higher difficulty",
               "the quiet moment between attempts"],
    "general": ["the action finds its consequence",
                "a second character changes the stakes",
                "the quiet moment after the effort"],
}


def continuation_suggestions(board: dict) -> list[str]:
    """Three next-line ideas for continuing this board's film."""
    return list(CONTINUATION_SUGGESTIONS.get(board.get("genre", "general"),
                                             CONTINUATION_SUGGESTIONS["general"]))


# Opening-hook library (v1.9): mechanism-first hook formulas per genre.
# Learned from corpus-distilled hook taxonomies in the wild (mechanisms:
# number density, fate verdict, anomalous scene, outcome-first,
# time-place-action, received-wisdom reversal, exclusion reveal,
# mechanism question, three-node arc) and rewritten in our own words.
# A hook is an information order, not a question mark: the first line
# must carry a number, a contrast, or an action inside its first
# ~20 characters, and the film must pay the hook's promise off.
GENRE_HOOKS: dict[str, list[dict]] = {
    "history": [
        {"type": "number_barrage",
         "formula": "[age/year] [event], [age/year] [event], [age/year] [extreme outcome] — all of it inside [N] years.",
         "note": "3-5 nodes max; every number needs a source on screen; skip when birth year is unrecorded."},
        {"type": "fate_verdict",
         "formula": "One life, two acts: [act one] won [gain]; [act two] cost [loss].",
         "note": "Binary contrast is the structure; name lands last."},
        {"type": "anomalous_scene",
         "formula": "[concrete scene with physical detail: distance, headcount, object] — the person doing this is [age].",
         "note": "Scene first, identity second; detail must be checkable."},
        {"type": "outcome_first",
         "formula": "In the year [subject] died, [ordinary state that contradicts the death]. How does a [role] end like that?",
         "note": "State the outcome flatly; the film answers the question with evidence, not fate."},
        {"type": "time_place_action",
         "formula": "[Year], [place]. [Age]-year-old [subject] [decisive action]. The same day, [counterpart] is [opposite action].",
         "note": "Year + place + age + action; the counterpart supplies the contrast."},
        {"type": "received_wisdom_reversal",
         "formula": "The [subject] you know is [popular image]. The record says: [counter-fact].",
         "note": "Reversal needs evidence; never package a guess as a hidden truth."},
        {"type": "exclusion_reveal",
         "formula": "By [stated standard], [familiar answer] does not make the top [N]. First place is [subject] — because [checkable basis].",
         "note": "State the ranking standard out loud; a subjective rank is not a fact."},
        {"type": "mechanism_question",
         "formula": "Everyone knows [familiar phenomenon]. Nobody asks: [mechanism question]? The answer sits in [geography / numbers / institutions].",
         "note": "Check the question's premise before filming it."},
        {"type": "three_node_arc",
         "formula": "[starting identity], by [age 1] [turn 1], by [age 2] [turn 2], ending [final state].",
         "note": "Identity drop matters more than number density here."},
    ],
    "education": [
        {"type": "mechanism_question",
         "formula": "[Familiar result] happens every time. The step nobody explains is [hidden step].",
         "note": "Promise a mechanism, then show it, not just name it."},
        {"type": "received_wisdom_reversal",
         "formula": "Most people do [common step] first. That is exactly where it breaks.",
         "note": "The reversal must be demonstrable on camera."},
        {"type": "number_barrage",
         "formula": "[N] steps, [N] minutes, one mistake that ruins [N] of them.",
         "note": "Numbers are commitments; the tutorial must hit them."},
    ],
    "knowledge": [
        {"type": "received_wisdom_reversal",
         "formula": "[Widely repeated claim]. The evidence points the other way: [counter-fact].",
         "note": "Bring the receipt in the first minute."},
        {"type": "mechanism_question",
         "formula": "Why does [familiar phenomenon] keep happening? The mechanism is [one-line mechanism].",
         "note": "Answer early, then deepen; do not tease for three minutes."},
        {"type": "exclusion_reveal",
         "formula": "Three explanations for [phenomenon]. Two fail on [test]. The third survives.",
         "note": "Name the test before the verdict."},
    ],
    "documentary": [
        {"type": "anomalous_scene",
         "formula": "[Unposed moment with one wrong detail] — hold on it before explaining anything.",
         "note": "Let the scene ask the question."},
        {"type": "time_place_action",
         "formula": "[Place], [time of day]. [Subject] is already [action] when the camera arrives.",
         "note": "Arrival beats introduction."},
    ],
    "drama": [
        {"type": "outcome_first",
         "formula": "[Extreme outcome, stated flatly]. Twelve hours earlier, [ordinary state].",
         "note": "The gap between the two states is the episode."},
        {"type": "fate_verdict",
         "formula": "She kept two things from that marriage: [object] and [debt].",
         "note": "Objects carry verdicts better than adjectives."},
        {"type": "anomalous_scene",
         "formula": "[Public scene] — and [subject] does the one thing nobody in the room expected.",
         "note": "Witnesses make reversals land."},
    ],
    "general": [
        {"type": "anomalous_scene",
         "formula": "Open on the moment that does not fit, then earn the explanation.",
         "note": "First line carries a number, a contrast, or an action."},
        {"type": "mechanism_question",
         "formula": "State the familiar result, then ask how it actually happens.",
         "note": "Pay the promise off inside the film."},
    ],
}


def hook_suggestions(board: dict) -> list[dict]:
    """Opening-hook options for this board's genre (mechanism + formula).

    History/education/knowledge boards get their full library; other
    genres fall back to the general mechanisms. Each option is a dict
    with type, formula and note — pick one, then make the film pay it off.
    """
    return [dict(h) for h in GENRE_HOOKS.get(board.get("genre", "general"),
                                             GENRE_HOOKS["general"])]


def make_continuation(prev_board: dict, idea: str, total_seconds: int = 15,
                      shots: int = 3, platform: str | None = None,
                      time_skip: bool = False,
                      character: str | None = None,
                      reference=None) -> dict:
    """Build the next segment of a film from a previous board.

    Context connection, concretely: the new segment's first shot starts
    from the previous segment's final end_state verbatim, resumes the
    tail frame's cut action at its recorded percentage from a new
    viewpoint, continues the SNAP numbering, and inherits the assets,
    axis, travel direction and genre — so segments stitch into one
    film instead of restarting every ten seconds."""
    prev_shots = prev_board.get("shots") or []
    if not prev_shots:
        raise ValueError("previous board has no shots to continue from")
    tail = prev_board.get("tail_frame") or {}
    last = prev_shots[-1]
    tail_snap = tail.get("snapshot_id") or last.get("end_snapshot_id", "SNAP-00")
    offset = int(tail_snap[5:]) if tail_snap.startswith("SNAP-") and tail_snap[5:].isdigit() else len(prev_shots)
    segment_index = int(prev_board.get("continuity", {}).get("segment_index", 1)) + 1
    # Character lock: the previous board's lock, or its C01 asset
    # label (older boards name the character there), or its title —
    # never empty, so a continuation cannot invent new people.
    prev_c01 = next((a for a in prev_board.get("assets", [])
                     if a.get("id") == "C01"), {})
    character_lock = (prev_board.get("character_lock")
                      or prev_c01.get("label")
                      or prev_board.get("title", ""))
    prev_dance = prev_board.get("dance") or {}
    cont = {
        "genre": prev_board.get("genre"),
        "assets": prev_board.get("assets"),
        "axis": prev_board.get("axis"),
        "start_state": last.get("end_state"),
        "snap_offset": offset,
        "resume_action": tail.get("action") or last.get("cut_point", {}).get("action", ""),
        "resume_pct": tail.get("progress_pct") or last.get("cut_point", {}).get("progress_pct", 40),
        "from_tail_frame": tail.get("description", ""),
        "segment_index": segment_index,
        "time_skip": time_skip,
        # v1.5 parity inheritances: identity, light, prop, movement,
        # choreography — the full seam contract, not just posture.
        "character_lock": character_lock,
        "lights": prev_board.get("lights"),
        "prop_state": (dict(last["end_prop_state"])
                       if last.get("end_prop_state") else None),
        "prop_lock": (dict(prev_board["prop_lock"])
                      if prev_board.get("prop_lock") else None),
        "action_signature": (dict(prev_board["action_signature"])
                             if prev_board.get("action_signature") else None),
        # v2.1: the motion personality crosses the seam too — a
        # film does not change its timing character mid-story.
        "motion_personality": (dict(prev_board["motion_personality"])
                               if prev_board.get("motion_personality")
                               else None),
        "dance": ({"style": prev_dance.get("style"),
                   "tempo": prev_dance.get("tempo")} if prev_dance else None),
        "dance_bars": int(prev_dance.get("bars", 0)) if prev_dance else 0,
        # v1.7: the story state crosses the seam with the body state —
        # segment 2 inherits the spine and closes the Gap seg1 opened.
        "narrative": (dict(prev_board["narrative"])
                      if prev_board.get("narrative") else None),
        "prev_seconds": float(prev_board.get("total_seconds") or 0),
        # v1.9: the reference case crosses the seam with the locks.
        "reference_case": prev_board.get("reference_case"),
    }
    board = make_storyboard(idea, total_seconds=total_seconds, shots=shots,
                            platform=platform or prev_board.get("platform", "short"),
                            _continuation=cont, character=character,
                            reference=reference)
    board["grammar"]["continuation_problems"] = validate_continuation(prev_board, board)
    return board


def validate_continuation(prev_board: dict, board: dict) -> list[str]:
    """The cross-segment contract: state, snapshots, axis and assets
    must carry over the seam unchanged; only the viewpoint and the
    story beat move forward."""
    problems: list[str] = []
    prev_shots = prev_board.get("shots") or []
    shots = board.get("shots") or []
    if not prev_shots or not shots:
        return ["continuation needs shots on both sides of the seam"]
    if shots[0].get("start_state") != prev_shots[-1].get("end_state"):
        problems.append("segment seam: first start_state does not equal the "
                        "previous segment's final end_state — the motion chain breaks between segments")
    tail_snap = (prev_board.get("tail_frame") or {}).get("snapshot_id") or prev_shots[-1].get("end_snapshot_id")
    if shots[0].get("start_snapshot_id") != tail_snap:
        problems.append(f"segment seam: first shot starts at {shots[0].get('start_snapshot_id')}, "
                        f"previous segment ended at {tail_snap}")
    if prev_board.get("axis") and board.get("axis") != prev_board.get("axis"):
        problems.append("segment seam: axis changed between segments — screen direction would flip")
    prev_assets = [a.get("id") for a in prev_board.get("assets", [])]
    assets = [a.get("id") for a in board.get("assets", [])]
    if prev_assets and assets != prev_assets:
        problems.append(f"segment seam: assets changed {prev_assets} -> {assets} — identity locks must carry over")
    # v1.5 seam contract: identity, light, prop, movement and
    # choreography carry over verbatim (fields checked only when the
    # previous board carries them, so pre-v1.5 boards still continue).
    prev_c01 = next((a for a in prev_board.get("assets", [])
                     if a.get("id") == "C01"), {})
    prev_lock = prev_board.get("character_lock") or prev_c01.get("label") or ""
    if prev_lock and board.get("character_lock") != prev_lock:
        problems.append("segment seam: character lock changed — the "
                        "continuation would redesign the character")
    time_skip = bool(board.get("continuity", {}).get("time_skip"))
    prev_lights, lights = prev_board.get("lights"), board.get("lights")
    if prev_lights and lights and not time_skip and lights != prev_lights:
        problems.append("segment seam: light list changed without a "
                        "declared time skip")
    if prev_lights and lights and time_skip \
            and lights.get("key") != prev_lights.get("key"):
        problems.append("segment seam: time skip moved the key light — "
                        "same world must keep its light direction")
    prev_end_prop = prev_shots[-1].get("end_prop_state")
    if prev_end_prop and shots[0].get("start_prop_state") \
            and shots[0]["start_prop_state"] != prev_end_prop:
        problems.append("segment seam: prop state teleports across the "
                        "segment seam — the next segment must open with the "
                        "prop exactly where the previous segment left it")
    prev_prop_lock, prop_lock = prev_board.get("prop_lock"), board.get("prop_lock")
    if prev_prop_lock and prop_lock and (
            prop_lock.get("label") != prev_prop_lock.get("label")
            or bool(prop_lock.get("fixed")) != bool(prev_prop_lock.get("fixed"))):
        problems.append("segment seam: prop lock changed — the "
                        "continuation would swap or unlock the prop")
    if prev_board.get("action_signature") and board.get("action_signature") \
            and board["action_signature"] != prev_board["action_signature"]:
        problems.append("segment seam: action signature changed — the "
                        "character would start moving like someone else")
    prev_dance, dance = prev_board.get("dance"), board.get("dance")
    if prev_dance and dance:
        if dance.get("style") != prev_dance.get("style") \
                or dance.get("tempo") != prev_dance.get("tempo"):
            problems.append("segment seam: dance style/tempo changed — the "
                            "continuation would switch choreography mid-song")
        prev_bar = (prev_shots[-1].get("choreography") or {}).get("bar")
        next_bar = (shots[0].get("choreography") or {}).get("bar")
        if prev_bar and next_bar and next_bar != prev_bar + 1:
            problems.append(f"segment seam: choreography bars break across "
                            f"the seam ({prev_bar} -> {next_bar}) — the count "
                            "must continue")
    problems += validate_snapshot_chain(board)
    problems += validate_state_chain(board)
    return problems


# ------------------------------------------------------------------
# Multi-act discipline (v2.0, six-school study school 5): Muse
# generations cap at ~10s, so anything longer is built as acts.
# The measured rules that make 30-60s pieces cohere: split into
# ≤10s acts (never one long generation), repeat the subject
# paragraph verbatim in every act, chain via the previous act's
# last frame / resume_from_snapshot_id, and carry one strong
# visual symbol (costume/prop) across acts.
# ------------------------------------------------------------------

def _board_subject_paragraph(board: dict) -> str:
    lock = str(board.get("character_lock") or "").strip()
    if lock:
        return lock
    c01 = next((a for a in board.get("assets", [])
                if a.get("id") == "C01"), {})
    return str(c01.get("label") or board.get("title") or "").strip()


def _board_visual_symbol(board: dict) -> str:
    prop = board.get("prop_lock") or {}
    if prop.get("label"):
        return str(prop["label"])
    for asset in board.get("assets", []):
        if asset.get("kind") in ("prop", "costume") and asset.get("label"):
            return str(asset["label"])
    return ""


def split_board_into_acts(board: dict, max_act_seconds: float = 10.0,
                          subject_paragraph: str | None = None,
                          visual_symbol: str | None = None) -> list[dict]:
    """Split a storyboard into ≤``max_act_seconds`` acts.

    Shots are grouped greedily without splitting a shot; a single
    shot longer than the cap becomes its own act flagged
    ``over_cap``. Every act repeats ``subject_paragraph`` verbatim
    (default: the board's character lock) and carries
    ``visual_symbol`` (default: the board's prop/costume lock).
    Acts after the first chain from the previous act's last frame
    via ``resume_from_snapshot_id`` (the previous last shot's
    ``end_snapshot_id``)."""
    shots = board.get("shots") or []
    subject = (subject_paragraph if subject_paragraph is not None
               else _board_subject_paragraph(board))
    symbol = (visual_symbol if visual_symbol is not None
              else _board_visual_symbol(board))
    acts: list[dict] = []
    current: list[dict] = []
    current_seconds = 0.0

    def flush() -> None:
        nonlocal current, current_seconds
        if not current:
            return
        acts.append({
            "act": len(acts) + 1,
            "shots": current,
            "seconds": round(current_seconds, 3),
            "subject_paragraph": subject,
            "visual_symbol": symbol,
            "over_cap": current_seconds > max_act_seconds,
        })
        current, current_seconds = [], 0.0

    for shot in shots:
        secs = float(shot.get("seconds") or shot.get("duration_seconds") or 0)
        if current and current_seconds + secs > max_act_seconds:
            flush()
        current.append(shot)
        current_seconds += secs
    flush()
    for i, act in enumerate(acts):
        if i == 0:
            act["resume_from_snapshot_id"] = None
            act["chain"] = "opening act — establish subject + visual symbol"
        else:
            prev_last = acts[i - 1]["shots"][-1]
            act["resume_from_snapshot_id"] = prev_last.get("end_snapshot_id")
            act["chain"] = ("resume from previous act's last frame "
                            "(resume_from_snapshot_id); repeat the "
                            "subject paragraph verbatim")
    return acts


def _normalize_subject(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()


def validate_act_consistency(acts: list[dict],
                             max_act_seconds: float = 10.0) -> list[str]:
    """The act contract: every act ≤ cap, subject paragraph
    byte-stable across acts (normalized whitespace/case), one
    visual symbol carried through, chain ids present after act 1."""
    problems: list[str] = []
    if not acts:
        return ["act plan is empty"]
    subjects = {_normalize_subject(a.get("subject_paragraph"))
                for a in acts}
    subjects.discard("")
    if len(subjects) > 1:
        problems.append(
            "subject paragraph drifts between acts — repeat it "
            "verbatim in every act or the character redesigns "
            "itself per act")
    if not subjects:
        problems.append(
            "no subject paragraph on the acts — every act must "
            "restate who the subject is, verbatim")
    symbols = {str(a.get("visual_symbol") or "").strip() for a in acts}
    symbols.discard("")
    if not symbols:
        problems.append(
            "no visual symbol carried across acts — give the "
            "subject one strong costume/prop symbol to hold "
            "continuity (Muse face-lock across segments is weak)")
    elif len(symbols) > 1:
        problems.append(
            f"visual symbol changes between acts {sorted(symbols)} "
            f"— one symbol must carry the whole piece")
    for act in acts:
        secs = float(act.get("seconds") or 0)
        if secs > max_act_seconds:
            problems.append(
                f"act {act.get('act', '?')} runs {secs:g}s, over "
                f"the {max_act_seconds:g}s single-generation cap "
                f"— split it")
        if act.get("act", 1) > 1 and not act.get("resume_from_snapshot_id"):
            problems.append(
                f"act {act.get('act', '?')} has no "
                f"resume_from_snapshot_id — chain it from the "
                f"previous act's last frame")
    return problems


def plan_acts(total_seconds: float, subject_paragraph: str,
              visual_symbol: str,
              max_act_seconds: float = 10.0) -> dict:
    """Text-level act plan for a piece of ``total_seconds``:
    act count, per-act seconds, the verbatim subject paragraph
    and visual symbol each act must carry. For boards, prefer
    :func:`split_board_into_acts`."""
    import math
    count = max(1, math.ceil(total_seconds / max_act_seconds))
    per = round(total_seconds / count, 3)
    acts = [{
        "act": i + 1,
        "seconds": per,
        "subject_paragraph": subject_paragraph,
        "visual_symbol": visual_symbol,
        "resume_from_snapshot_id": None if i == 0 else f"act-{i}-last-frame",
    } for i in range(count)]
    return {"total_seconds": total_seconds, "acts": acts,
            "problems": validate_act_consistency(acts, max_act_seconds)}


def validate_ref_filenames(board: dict) -> list[str]:
    """Preflight: every reference filename on the board must be
    ASCII — non-ASCII names trigger an upstream HTTP 400 on Muse
    reference upload. Scans board assets and shot asset_refs for
    filename-like values."""
    from .cinematic import ascii_ref_name

    problems: list[str] = []
    names: list[str] = []

    def collect(value) -> None:
        if isinstance(value, str) and re.search(
                r"\.(?:png|jpe?g|webp|gif|mp4|mov|wav|mp3)$",
                value, re.I):
            names.append(value)
        elif isinstance(value, dict):
            for key in ("filename", "file", "path", "ref_file",
                        "image", "src"):
                if isinstance(value.get(key), str):
                    collect(value[key])
        elif isinstance(value, (list, tuple)):
            for item in value:
                collect(item)

    collect(board.get("assets"))
    for shot in board.get("shots") or []:
        collect(shot.get("asset_refs"))
        collect(shot.get("reference_images"))
    for name in names:
        base = name.replace("\\", "/").rsplit("/", 1)[-1]
        if any(ord(ch) > 127 for ch in base):
            problems.append(
                f"reference filename {base!r} contains non-ASCII "
                f"characters — Muse upload rejects it (HTTP "
                f"400); rename to {ascii_ref_name(base)!r}")
    return problems


def make_storyboard(idea: str, total_seconds: int = 25, shots: int = 5, platform: str = "short",
                    _continuation: dict | None = None,
                    character: str | None = None,
                    prop: str | None = None, prop_fixed: bool = False,
                    force_sequence: str = "ground",
                    force_sequence_text: str = "",
                    dance_style: str | None = None,
                    tempo: str | None = None,
                    genre: str | None = None,
                    narrative_segment: str = "full",
                    assets: list[dict] | None = None,
                    reference=None) -> dict:
    # ``assets`` (v1.9): user pre-registered registry entries
    # (assets.register_asset shape). An entry whose id matches a
    # default (C01/S01/P01) enriches it field by field; a new id —
    # or an entry without one, auto-numbered by type — joins the
    # registry. The default trio is always generated: the prompt
    # machinery (identity/prop/light locks) names it in every shot.
    # A continuation ignores ``assets`` and inherits the previous
    # segment's registry verbatim.
    if not (5 <= total_seconds <= 600):
        raise ValueError("total_seconds must be between 5 and 600")
    if not (1 <= shots <= 10):
        raise ValueError("shots must be between 1 and 10")
    if platform not in PLATFORMS:
        raise ValueError(f"platform must be one of {sorted(PLATFORMS)}")
    cont = _continuation or {}
    if cont.get("genre") in GENRES:
        genre_name = cont["genre"]
        g = GENRES[genre_name]
    elif genre in GENRES:
        genre_name = genre
        g = GENRES[genre_name]
    else:
        genre_name, g = detect_genre(idea)
    snap_offset = int(cont.get("snap_offset", 0))
    subject = split_subject(idea)
    short_subject = _truncate_words(subject, 60)
    plat = PLATFORMS[platform]
    plan = BEAT_PLANS[shots]
    durations = _allocate_durations(plan, float(total_seconds), platform)
    # Narrative beat layer (v1.7): built backwards — final_image and
    # turn first, beats derived — then carried per shot and in the
    # SNAP state chain. A continuation inherits the film's narrative
    # and plays segment 2 (turn + payoff + final_image).
    from .narrative import build_narrative as _build_narrative
    _starts, _cursor = [], 0.0
    for _d in durations:
        _starts.append(round(_cursor, 1))
        _cursor += _d
    narrative, _narr_fields = _build_narrative(
        idea, genre_name, subject, _seam_action(idea, plan[0][0], 0),
        [p[0] for p in plan], _starts, durations, float(total_seconds),
        segment=("seg2" if cont else narrative_segment),
        inherited=(dict(cont["narrative"]) if cont.get("narrative") else None),
        prev_seconds=float(cont.get("prev_seconds") or 0.0))
    # Single-shot spec (v2.6): a one-shot board carries the
    # second-by-second shot spec, and its narrative spine is
    # rewritten from template fill ("wants one clear change to
    # happen on screen") to the honest intent of the shot: the
    # camera move itself is the event. Multi-shot boards keep
    # the v1.7 spine untouched.
    single_spec = None
    if shots == 1 and not cont:
        from .shotspec import shot_spec as _shot_spec
        single_spec = _shot_spec(idea, float(total_seconds))
        _segs = single_spec["segments"]
        narrative["story_sentence"] = (
            f"{single_spec['subject']} in one unbroken "
            f"{single_spec['trajectory_label']} shot; the "
            "camera travels, returns, and the last frame "
            "re-reads the first.")
        narrative["want"] = single_spec["intent"]
        narrative["need"] = (
            "underneath, the viewer must read one continuous "
            "camera gesture — closeness, detail, then the "
            "face — with no cut to hide behind")
        narrative["opening_image"] = (
            f"{single_spec['subject']} — {_segs[0]['content']}")
        narrative["final_image"] = (
            f"{single_spec['subject']} — {_segs[-1]['content']}")
        if isinstance(narrative.get("hook"), dict):
            narrative["hook"]["open_loop"] = (
                f"will the {single_spec['trajectory_label']} "
                "move complete — and what does the final frame "
                "reveal that the first one hid?")
    # Asset registry (v1.1 numbering, v1.9 registry fields): one
    # character, one scene, one signature prop per board, numbered
    # once and referenced by every shot, so a multi-segment project
    # talks about the same assets in every file. C01 is the same id
    # the character sheet locks (character.py, token @C01). Entries
    # carry the v1.9 fields (reference/lock_text/first_shot/shots/
    # canonical); shots/first_shot are backfilled from the finished
    # shots below. A continuation inherits the registry verbatim —
    # identity fields and registry-time shot records alike.
    _user_lock_ids: set[str] = set()
    if cont.get("assets"):
        registry = copy.deepcopy(cont["assets"])
    else:
        registry = [
            {"id": "C01", "type": "character", "label": subject,
             "reference": {"path": "", "scope": "identity"},
             "lock_text": "", "first_shot": None, "shots": [],
             "canonical": False},
            {"id": "S01", "type": "scene",
             "label": f"{genre_name} setting — {g['style']}",
             "reference": {"path": "", "scope": "scene"},
             "lock_text": g["style"], "first_shot": None, "shots": [],
             "canonical": False},
            {"id": "P01", "type": "prop",
             "label": f"signature prop introduced in the hook beat, tied to: {short_subject}",
             "reference": {"path": "", "scope": "prop"},
             "lock_text": "", "first_shot": None, "shots": [],
             "canonical": False},
        ]
        for raw in assets or []:
            if not isinstance(raw, dict):
                raise ValueError("assets entries must be dicts in "
                                 "register_asset shape")
            entry = copy.deepcopy(raw)
            existing = _resolve_asset(registry, entry.get("id")) \
                if entry.get("id") else None
            if existing is not None:
                for key, value in entry.items():
                    if key != "id":
                        existing[key] = value
                if entry.get("lock_text"):
                    _user_lock_ids.add(existing["id"])
            else:
                _register_asset(
                    registry, entry.get("type", ""),
                    entry.get("label", ""),
                    **{k: v for k, v in entry.items()
                       if k not in ("type", "label")})
                if entry.get("lock_text"):
                    _user_lock_ids.add(registry[-1]["id"])
        for entry in registry:
            entry.setdefault("reference", {"path": "", "scope": ""})
            if isinstance(entry["reference"], str):
                entry["reference"] = {"path": entry["reference"],
                                      "scope": ""}
            entry.setdefault("lock_text", "")
            entry.setdefault("first_shot", None)
            entry.setdefault("shots", [])
            entry.setdefault("canonical", False)
    declared_ids = [e["id"] for e in registry
                    if isinstance(e, dict) and e.get("id")]
    # Axis declaration (grammar v2): the scene's geography contract. Every
    # shot inherits it, so independently generated segments cannot flip
    # left/right — the most common AI stitch failure.
    axis = cont.get("axis") or {
        "camera_side": "one side of the action axis for the whole scene (180-degree rule)",
        "screen_positions": {"C01": "frame-left, moving toward frame-right"},
        "travel_direction": "left to right",
        "eyeline_rule": "C01 looks frame-right toward where the action leads; any answering subject looks frame-left (opposed glances)",
        "note": "a shot may only break this with a neutral on-axis reset (frontal close-up or detail insert)",
    }
    # Character lock (v1.5 parity with the Studio continuation fix):
    # concrete identity carried verbatim across segments. Segment 1
    # locks the filled character, or the idea itself (it names the
    # character); continuations inherit that lock word for word, so
    # an empty character field can no longer invent new people in
    # segment 2.
    character_lock = (character or "").strip() or cont.get("character_lock") or subject
    # Light list: the genre rig's lights, written into every shot.
    # A continuation shoots in the previous segment's light verbatim;
    # a declared time skip may move the setting, but the key
    # direction and fill stay — same world, later hour.
    from .shotcard import GENRE_RIGS as _RIGS
    _rig = _RIGS.get(genre_name, _RIGS["epic"])
    _fill = "no other fill light; anything not listed here does not light the scene"
    lights = {"setting": _rig["setting"], "key": _rig["key"],
              "points": list(_rig["points"]), "fill": _fill}
    # Indoor lighting guard (v2.6, single-shot path only): an
    # indoor idea must not inherit an exterior rig — the v2.5
    # board for a hotel-room selfie shipped "open exterior at
    # dusk" because the general genre falls back to the epic
    # rig. Indoor single shots get a window-daylight rig;
    # multi-shot boards keep the genre rig verbatim.
    if shots == 1 and not cont.get("lights"):
        from .shotspec import is_indoor as _is_indoor
        _exteriorish = any(
            cue in lights["setting"]
            for cue in ("exterior", "street", "alley",
                        "horizon", "golden-hour"))
        if _exteriorish and _is_indoor(idea):
            lights = {
                "setting": "daylit interior beside a large "
                           "window, pale walls, lived-in room "
                           "depth behind",
                "key": "soft daylight through the window from "
                       "frame-left, bright and slightly warm, "
                       "falling off into the room",
                "points": ["the window itself, near-white at "
                           "its brightest",
                           "a soft bounce off the pale wall"],
                "fill": _fill}
    if cont.get("lights"):
        prev_lights = cont["lights"]
        if not cont.get("time_skip"):
            lights = {"setting": prev_lights.get("setting", lights["setting"]),
                      "key": prev_lights.get("key", lights["key"]),
                      "points": list(prev_lights.get("points") or []),
                      "fill": prev_lights.get("fill", _fill)}
        else:
            lights = {"setting": _rig["setting"] + " — the same world as the previous segment, time has passed",
                      "key": prev_lights.get("key", lights["key"]),
                      "points": list(prev_lights.get("points") or []),
                      "fill": prev_lights.get("fill", _fill)}
    # Reference case (v1.9 casebook): technique fills the slots the
    # genre rig would otherwise own. Priority: an explicit
    # ``reference`` wins; a continuation inherits the previous
    # board's case. Continuation lights are more specific than any
    # case technique (the same world, verbatim), so technique
    # lighting only replaces a fresh genre-rig key.
    from .casebook import coerce_reference as _coerce_ref
    from .casebook import technique_lines as _technique_lines
    if reference is not None:
        ref_case = _coerce_ref(reference)
    elif cont.get("reference_case"):
        _rc = cont["reference_case"]
        ref_case = _coerce_ref(_rc.get("id") if isinstance(_rc, dict)
                               else _rc)
    else:
        ref_case = None
    ref_lines = _technique_lines(ref_case) if ref_case else {}
    ref_id = ref_case["id"] if ref_case else ""
    if ref_lines.get("lighting") and not cont.get("lights"):
        lights["key"] = ref_lines["lighting"]
    # Dance identity: style + tempo + bar count, inherited verbatim
    # by continuations.
    dance = resolve_dance(dance_style or detect_dance_style(idea), tempo, cont) \
        if genre_name == "dance" else None
    # Action signature: how this character moves, pinned next to the
    # face lock. Force sequence overridable per character; a fresh
    # dance segment moves with the dance signature (hips-led, arms
    # lagging) unless an explicit force choice overrides it; a
    # continuation inherits the previous signature verbatim.
    from .character import (make_action_signature, resolve_force_sequence,
                            signature_with_force, signature_to_text)
    if cont.get("action_signature"):
        signature = dict(cont["action_signature"])
    elif dance:
        signature = make_action_signature(DANCE_STYLES[dance["style"]]["signature"])
        if force_sequence == "custom" and force_sequence_text.strip():
            signature["force_sequence"] = force_sequence_text.strip()
        elif force_sequence not in ("ground", "", None):
            signature["force_sequence"] = resolve_force_sequence(force_sequence)
    else:
        signature = signature_with_force(force_sequence, force_sequence_text)
    # Motion design (v2.1): the genre's default personality gives
    # every shot quantified timing — signature easing, duration
    # band, overshoot budget — carried in the prompt text next to
    # the action signature. A continuation inherits the previous
    # segment's personality verbatim, like the signature.
    from .motion import (motion_prompt_text as _motion_prompt_text,
                         personality as _personality,
                         personality_for_genre as _personality_for_genre,
                         shot_motion_spec as _shot_motion_spec)
    _cont_personality = (cont.get("motion_personality") or {}).get("name")
    motion_personality = _personality(
        _cont_personality or _personality_for_genre(genre_name))
    # Prop lock: one signature prop with a structured state chain. A
    # continuation inherits the previous segment's prop lock and its
    # final prop state verbatim, exactly like the character lock.
    cont_prop_lock = cont.get("prop_lock") or {}
    prop_label = cont_prop_lock.get("label") or (prop or "").strip() or "the signature prop"
    prop_is_fixed = bool(cont_prop_lock.get("fixed")) if cont_prop_lock else bool(prop_fixed)
    prop_states = prop_arc([p[0] for p in plan], fixed=prop_is_fixed,
                           cont_state=cont.get("prop_state"))
    if not cont.get("assets"):
        # Registry lock texts mirror the locks the prompts carry, so
        # the registry alone can rebuild them; a user-supplied
        # lock_text wins over the derived one.
        _c01 = _resolve_asset(registry, "C01")
        if _c01 is not None and "C01" not in _user_lock_ids:
            _c01["lock_text"] = character_lock
        _p01 = _resolve_asset(registry, "P01")
        if _p01 is not None:
            if prop_label != "the signature prop":
                _p01["label"] = prop_label
            if "P01" not in _user_lock_ids:
                _p01["lock_text"] = prop_label
    # Persistent extra assets with a lock text join every shot
    # prompt as an @ID lock line, so generation references them
    # exactly like the trio; keyframes/references stay registry
    # inputs and are named per shot, not locked into all of them.
    _extra_locks = [e for e in registry
                    if e.get("id") not in ("C01", "S01", "P01")
                    and e.get("type") in ("character", "scene", "prop",
                                          "product")
                    and e.get("lock_text")]
    from .cinematic import _BEAUTY_GENRES as _BEAUTY
    reference_frame = None
    if cont:
        reference_frame = (
            "Reference frame: generate this segment image-to-video, using "
            f"the previous segment's final frame (SNAP-{snap_offset:02d}) "
            "as the input image; match its faces, outfits, light direction "
            "and colour exactly — the action extends from that frame, the "
            "scene continuous and unrestarted")
    peak_index = max(range(len(plan)), key=lambda k: plan[k][2])
    out: list[Shot] = []
    cursor = 0.0
    prev_end_state: dict = {}
    prev_band: int | None = None
    prev_az: int | None = None
    prev_beat: str | None = None
    flavor_idx = 0
    for i, (beat, band, energy, _w) in enumerate(plan):
        note = dict(BEATS).get(beat, "")
        size = SIZE_BANDS[band]
        az = _pick_azimuth(prev_band, prev_az, band)
        move = BEAT_MOVES[beat]
        if dance and beat in DANCE_MOVES:
            move = DANCE_MOVES[beat]
        camera = f"{SIZE_LABELS[size]} ({SIZE_LENS[size]}), {move}"
        _has_flavour = False
        if not dance and beat in ("Hook", "Turn", "Escalation") and g.get("camera"):
            camera += f"; genre signature: {g['camera'][flavor_idx % len(g['camera'])]}"
            flavor_idx += 1
            _has_flavour = True
        # v1.9: reference camera technique fills shots that carry no
        # more specific camera value (genre flavour and dance moves
        # are per-shot contracts and win); every shot records the
        # technique in move_spec either way.
        move_spec = dict(BEAT_MOVE_SPECS[beat])
        if ref_lines.get("camera"):
            move_spec["reference_technique"] = ref_lines["camera"]
            if not _has_flavour and not dance:
                camera += f"; reference technique: {ref_lines['camera']}"
        seconds = durations[i]
        end = round(total_seconds if i == shots - 1 else cursor + seconds, 1)
        seconds = round(end - cursor, 1)
        # Action cut point (v1.1 principle, v2 parameters): cut inside the
        # movement at 33-50%, 1-2 frames before the velocity peak, with
        # 2-4 frames of shared phase — both segments contain the FULL
        # action so the junction can be chosen frame-exactly. The action
        # is concrete (extracted from the idea), never "the hook action".
        action = _seam_action(idea, beat, i)
        pct = (40, 35, 45)[i % 3]
        if i < shots - 1:
            next_band = plan[i + 1][1]
            next_az = _pick_azimuth(band, az, next_band)
            next_view = (f"{SIZE_LABELS[SIZE_BANDS[next_band]]} from {next_az:+d} degrees — "
                         "the answering viewpoint, same side of the axis")
            resume = f"{action} resumes at {pct}% from the new viewpoint and completes there"
        else:
            next_view = "the opening viewpoint of the next segment — a different angle on the same action"
            resume = f"the next segment opens mid-action and completes {action} from its opening viewpoint"
        # Size-jump semantics: 1 band = default flow, 2 = burst of
        # energy, 3 = impact, reverse (wider) = settle/release.
        if i < shots - 1:
            jump = plan[i + 1][1] - band
            jump_kind = ("impact" if jump >= 3 else "burst" if jump == 2
                         else "settle" if jump < 0 else "default")
        else:
            jump_kind = "segment_bridge"
        cut_point = {
            "action": action,
            "progress_pct": pct,
            "cut_before_velocity_peak_frames": 2,
            "overlap_frames": 3,
            "action_overlap_pct": 70,
            "overlap_rule": "both segments contain the full action (60-80% shared phase); the cut takes the shared phase, no frame repeated or skipped",
            "size_jump": jump_kind,
            # The cut contract carries the chained prop state (v1.5):
            # the state this shot hands to the next, bit-identical to
            # end_prop_state.
            "prop_state": dict(prop_states[i]["end"]),
            "next_viewpoint": next_view,
            "resume_point": resume,
        }
        if dance:
            # Dance cuts land on musical accents: the accent time is
            # the shot's end time, so the cut and the downbeat are
            # one event.
            cut_point["musical_accent"] = {
                "bar": dance["bar_offset"] + i + 1, "count": 8, "time_s": end,
                "description": ("the phrase resolves on the downbeat and the cut lands with it"
                                if i < shots - 1 else
                                "final accent — the held line lands on the downbeat and carries into the next segment"),
            }
        end_state = _end_state(beat, i, pct)
        if i == 0 and cont.get("start_state"):
            start_state = dict(cont["start_state"])
        else:
            start_state = _opening_state() if i == 0 else dict(prev_end_state)
        # SNAP chain carries the narrative state (v1.7): the value
        # charge, want progress and open loop travel with posture and
        # motion, so the next shot (or segment) inherits the story
        # state bit-identically, exactly like the body state.
        _nf = _narr_fields[i]
        if "value_charge" not in start_state:
            start_state["value_charge"] = _nf["value_before"]
            start_state["want_progress"] = (
                _narr_fields[i - 1]["want_progress"] if i else 0.0)
            start_state["open_loop"] = (
                (narrative.get("hook") or {}).get("open_loop", "")
                if i == 0 else _narr_fields[i - 1]["open_question"])
        end_state["value_charge"] = _nf["value_after"]
        end_state["want_progress"] = _nf["want_progress"]
        end_state["open_loop"] = _nf["open_question"]
        is_beauty = i == peak_index
        is_insert = beat == "Detail"
        is_reaction = beat == "Reaction"
        # Screen direction: locked to the axis travel direction; the
        # beauty close-up is frontal (a legal neutral reset, G8) so the
        # face can hold the frame without breaking geography.
        if is_beauty:
            screen_direction = "neutral (on-axis reset)"
            eyeline = "gaze lifts to just off lens, frame-right — the face holds the frame"
        elif is_insert:
            screen_direction = "neutral (on-axis reset)"
            eyeline = "no face in frame — the detail carries the story beat"
        elif is_reaction:
            screen_direction = axis["travel_direction"]
            eyeline = "looks frame-left, back toward what just happened (opposed glance)"
        else:
            screen_direction = axis["travel_direction"]
            eyeline = "looks frame-right, toward where the action leads; eyes lead the body"
        # The prompt carries the seam contract: outgoing shots must not
        # complete the action; incoming shots open with it in progress.
        seam_clause = ""
        if i == 0 and cont.get("resume_action"):
            seam_clause += (f" Opens mid-action: {cont['resume_action']} resumes at "
                            f"{cont.get('resume_pct', 40)}% from this viewpoint and completes here — "
                            "same posture, same momentum, same breath as the previous segment's final frame.")
        elif i > 0:
            seam_clause += f" Opens with {action} already in progress — no restart, no neutral pose."
        if i < shots - 1:
            seam_clause += f" The shot ends mid-action: {action} continues past the cut, unfinished."
        visual_prompt = (
            f"{subject}, beat: {beat.lower()}, {g['style']}, {camera}, "
            f"camera at {az:+d} degrees on the declared side of the axis, "
            f"travels {axis['travel_direction']}, {eyeline}, "
            f"consistent character design, fine surface detail.{seam_clause}"
        )
        # Identity + movement + prop + light locks (v1.5): the prompt
        # carries the same contracts the validators check, so a shot
        # generated from this text alone still knows who is in it,
        # how they move, where the prop is and where the light is.
        if cont:
            visual_prompt += (
                f" @C01 identity lock — the same character as the previous "
                f"segment's final frame ({character_lock}): identical face, "
                "hair, outfit and age in every shot, the character design "
                "fixed and unchanged"
                + (", with clean smooth clear skin, even skin tone and a "
                   "natural healthy glow, well-groomed and photogenic"
                   if genre_name in _BEAUTY else "") + ".")
        elif character:
            visual_prompt += f" @C01 identity lock — {character_lock}."
        visual_prompt += f" Action signature: {signature_to_text(signature)}."
        motion_spec = _shot_motion_spec(motion_personality["name"], beat)
        visual_prompt += " " + _motion_prompt_text(motion_spec)
        visual_prompt += " " + prop_lock_line(prop_label, prop_is_fixed,
                                              prop_states, i)
        for _extra in _extra_locks:
            visual_prompt += (f" @{_extra['id']} lock — "
                              f"{_extra['lock_text']}.")
        visual_prompt += (
            f" Light list: Setting: {lights['setting']}. "
            f"Key light: {lights['key']}. "
            f"Point sources: {'; '.join(lights['points'])}. "
            f"Fill: {lights['fill']}.")
        if ref_lines.get("composition"):
            visual_prompt += (f" Composition anchor (reference {ref_id}): "
                              f"{ref_lines['composition']}.")
        if ref_lines.get("motion"):
            visual_prompt += (f" Motion technique (reference {ref_id}): "
                              f"{ref_lines['motion']}.")
        if ref_lines.get("guardrails"):
            visual_prompt += (f" Reference guardrails ({ref_id}): "
                              f"{ref_lines['guardrails']}.")
        choreography = None
        if dance:
            bar = dance["bar_offset"] + i + 1
            phrase = dance["phrases"][i % len(dance["phrases"])]
            choreography = {"style": dance["style"], "tempo": dance["tempo"],
                            "bar": bar, "counts": "1-8", "phrase": phrase,
                            "accent_time_s": end}
            visual_prompt += " " + " ".join(dance_lines(dance))
            visual_prompt += (
                f" Choreography (bar {bar}, counts 1-8): {phrase}; "
                + ("the cut lands on the musical accent at the bar line."
                   if i < shots - 1 else
                   "the final accent holds the line into the end state."))
        if reference_frame:
            visual_prompt += " " + reference_frame + "."
        shot_obj = Shot(
                index=i + 1,
                beat=beat,
                seconds=seconds,
                start=cursor,
                end=end,
                visual_prompt=visual_prompt,
                negative_prompt=(NEGATIVE + ", " + ", ".join(
                    x.strip() for x in
                    (ref_case or {}).get("technique", {}).get("negative", [])
                    if x.strip()) if ref_case else NEGATIVE),
                camera=camera,
                voiceover_en=f"[{beat}] Narration for: {short_subject}",
                note=note,
                asset_refs=[],  # derived below from named_asset_ids
                start_state=start_state,
                end_state=end_state,
                cut_point=cut_point,
                start_snapshot_id=f"SNAP-{snap_offset + i:02d}",
                end_snapshot_id=f"SNAP-{snap_offset + i + 1:02d}",
                shot_size=size,
                size_band=band,
                camera_angle_deg=az,
                camera_move=move,
                screen_direction=screen_direction,
                eyeline=eyeline,
                cut_reason="rhythm" if dance else BEAT_CUT_REASONS[beat],
                transition_in=_first_transition(cont) if i == 0 and cont else _transition_for(beat, i, prev_beat),
                energy=energy,
                verb_task=(cont["resume_action"] if i == 0 and cont.get("resume_action") else action),
                rhythm=(dance["tempo_feel"] + "; accent on count 8") if dance else BEAT_RHYTHM[beat],
                move_spec=move_spec,
                is_beauty_closeup=is_beauty,
                is_insert=is_insert,
                is_reaction=is_reaction,
                start_prop_state=dict(prop_states[i]["start"]),
                end_prop_state=dict(prop_states[i]["end"]),
                prop_action=prop_states[i]["action"],
                choreography=choreography,
                motion_design=motion_spec,
                beat_role=_nf["beat_role"],
                value_name=_nf["value_name"],
                value_before=_nf["value_before"],
                value_after=_nf["value_after"],
                causal_link=_nf["causal_link"],
                info_gap=_nf["info_gap"],
                open_question=_nf["open_question"],
                setup_ref=_nf["setup_ref"],
                payoff_ref=_nf["payoff_ref"],
                micro_reward=_nf["micro_reward"],
                micro_reward_times=list(_nf["micro_reward_times"]),
                obstacle_intro=_nf["obstacle_intro"],
                want_progress=_nf["want_progress"],
            )
        # asset_refs derives from the same rule the validator uses,
        # so generation and validation cannot drift (v1.5); the
        # declared set is this board's registry (v1.9).
        shot_obj.asset_refs = named_asset_ids(asdict(shot_obj),
                                              declared_ids)
        out.append(shot_obj)
        prev_end_state = end_state
        prev_band, prev_az, prev_beat = band, az, beat
        cursor = end
    if not cont.get("assets"):
        # Backfill each registry entry's shot record from the
        # finished shots (v1.9). Continuations skip this: their
        # registry is inherited verbatim, shot record included.
        for entry in registry:
            referencing = [s.index for s in out
                           if entry.get("id") in s.asset_refs]
            entry["shots"] = referencing
            entry["first_shot"] = referencing[0] if referencing else None
    last_cut = out[-1].cut_point
    tail_frame = {
        "after_shot": shots,
        "snapshot_id": out[-1].end_snapshot_id,
        "action": last_cut["action"],
        "progress_pct": last_cut["progress_pct"],
        "next_viewpoint": last_cut["next_viewpoint"],
        "resume_point": last_cut["resume_point"],
        "description": (
            f"Tail frame (action cut point): the final frame of shot {shots} cuts "
            f"{last_cut['action']} at {last_cut['progress_pct']}% — {subject} mid-action in the "
            f"{genre_name} setting ({g['style']}); pose frozen mid-movement, light steady. "
            f"Next segment: open from {last_cut['next_viewpoint']}; {last_cut['resume_point']}. "
            "Extend from this frame, do not restart the scene."
        ),
        "narrative": {
            "value_charge": _narr_fields[-1]["value_after"],
            "want_progress": _narr_fields[-1]["want_progress"],
            "open_loop": _narr_fields[-1]["open_question"],
            "turn_done": bool(narrative.get("turn_done")),
            "segment": narrative.get("segment", "full"),
        },
    }
    board = {
        "title": short_subject,
        "genre": genre_name,
        "situation": GENRE_SITUATIONS.get(genre_name, f"{genre_name} scene — one clear dramatic situation, served by the beat plan"),
        "platform": platform,
        "total_seconds": total_seconds,
        "aspect_ratio": plat["aspect_ratio"],
        "platform_note": plat["note"],
        "music_direction": (f"{dance['music']} — {dance['tempo_feel']}"
                            if dance else g["music"]),
        "consistency_lock": "Lock @C01 (character), @S01 (scene) and @P01 (prop) in shot 1 and reuse the same asset ids verbatim in every later prompt."
        + ((" Also registered: " + ", ".join(
            f"@{e['id']} ({e.get('type', 'asset')})" for e in registry
            if e.get("id") not in ("C01", "S01", "P01"))
            + " — reference them by id wherever they appear.")
           if any(e.get("id") not in ("C01", "S01", "P01")
                  for e in registry) else ""),
        "assets": registry,
        "character_lock": character_lock,
        "lights": lights,
        "action_signature": signature,
        "motion_personality": {
            "name": motion_personality["name"],
            "easing": motion_personality["easing"],
            "duration_ms": list(motion_personality["duration_ms"]),
            "overshoot_pct": list(motion_personality["overshoot_pct"]),
        },
        "prop_lock": {"prop": "P01", "label": prop_label, "fixed": prop_is_fixed},
        "axis": axis,
        "spare_insert": {
            "description": f"1.5s detail of @P01 in @C01's hands, same light as the master — render only if a seam fails QC; an insert legally absorbs a mismatch",
            "seconds": 1.5,
            "use": "seam insurance (grammar T7): place between two shots that refuse to match",
        },
        "tail_frame": tail_frame,
        "narrative": narrative,
        "hook_options": [dict(h) for h in GENRE_HOOKS.get(
            genre_name, GENRE_HOOKS["general"])],
        "shots": [asdict(s) for s in out],
    }
    if ref_case:
        board["reference_case"] = {"id": ref_case["id"],
                                   "title": ref_case["title"]}
    if dance:
        board["dance"] = {
            "style": dance["style"], "style_label": dance["style_label"],
            "tempo": dance["tempo"], "tempo_feel": dance["tempo_feel"],
            "music": dance["music"],
            "bars": dance["bar_offset"] + shots,
        }
    if cont:
        inherited = [f"asset registry inherited in full "
                     f"({', '.join(declared_ids)}) — ids, labels, "
                     "references and lock texts verbatim",
                     "axis + travel direction",
                     "end state of the previous segment (verbatim)",
                     "genre + style",
                     "character lock @C01 (verbatim)",
                     "light list (verbatim, key direction kept across time skips)",
                     "prop lock @P01 + prop state chain (verbatim)",
                     "action signature (verbatim)",
                     "reference frame: previous segment's final frame as image input"]
        if dance:
            inherited.append("dance style + tempo + bar count (verbatim; "
                             "bars continue, accents keep landing on cuts)")
        board["continuity"] = {
            "continued_from_tail_frame": True,
            "from_tail_frame": cont.get("from_tail_frame", ""),
            "from_snapshot_id": f"SNAP-{snap_offset:02d}",
            "segment_index": int(cont.get("segment_index", 2)),
            "resume_action": cont.get("resume_action", ""),
            "resume_pct": cont.get("resume_pct", 40),
            "time_skip": bool(cont.get("time_skip", False)),
            "inherited": inherited,
        }
    board["grammar"] = {
        "version": "storyboard-grammar v2",
        "problems": validate_storyboard_grammar(board),
    }
    # Single-shot spec (v2.6): attach the second-by-second
    # spec and replace the generic negative with the
    # element-derived one (generic items kept at the tail).
    if single_spec is not None:
        board["shot_spec"] = single_spec
        board["shots"][0]["negative_prompt"] = "; ".join(
            single_spec["negatives"])
    # Stage traceability (v1.9): every board says which stage made
    # it and which director review round it is on.
    from .meta import stamp as _stamp
    _stamp(board, stage="storyboard", source="make_storyboard")
    return board


def to_markdown(board: dict) -> str:
    lines = [
        f"# Storyboard: {board['title']}",
        "",
        f"- Genre: **{board['genre']}** | Platform: **{board['platform']}** ({board['aspect_ratio']}) | Total: **{board['total_seconds']}s**",
        f"- Platform note: {board['platform_note']}",
        f"- Music: {board['music_direction']}",
        f"- Consistency lock: {board['consistency_lock']}",
    ]
    if board.get("continuity", {}).get("from_tail_frame"):
        lines.append(f"- Continued from previous tail frame: {board['continuity']['from_tail_frame']}")
    if board.get("situation"):
        lines.append(f"- Situation: {board['situation']}")
    if board.get("hook_options"):
        lines += ["", "## Opening hooks (pick one; the film must pay it off)", ""]
        lines += [f"- **{h['type']}**: {h['formula']} ({h['note']})"
                  for h in board["hook_options"]]
    if board.get("axis"):
        ax = board["axis"]
        lines += ["", "## Grammar (storyboard-grammar v2)", "",
                  f"- Axis: {ax['camera_side']}; travel {ax['travel_direction']}; "
                  f"{'; '.join(f'{k} {v}' for k, v in ax['screen_positions'].items())}",
                  f"- Eyelines: {ax['eyeline_rule']}",
                  f"- Validation: {'clean — no grammar violations' if not board.get('grammar', {}).get('problems') else '; '.join(board['grammar']['problems'])}"]
        if board.get("spare_insert"):
            lines.append(f"- Spare insert (seam insurance): {board['spare_insert']['description']}")
    lines += ["", "## Assets", ""]
    lines += [f"- {a['id']} ({a['type']}): {a['label']}" for a in board.get("assets", [])]
    if board.get("character_lock"):
        lines.append(f"- Character lock @C01: {board['character_lock']}")
    if board.get("prop_lock"):
        pl = board["prop_lock"]
        lines.append(f"- Prop lock @P01: {pl['label']}"
                     f"{' (fixed — never moves)' if pl.get('fixed') else ''}")
    if board.get("lights"):
        li = board["lights"]
        lines.append(f"- Light list: {li['setting']}; key: {li['key']}; "
                     f"points: {'; '.join(li['points'])}")
    if board.get("dance"):
        dn = board["dance"]
        lines.append(f"- Dance: {dn['style_label']} · {dn['tempo_feel']} · "
                     f"{dn['bars']} bars of eight, cuts on accents")
    if board.get("narrative"):
        nv = board["narrative"]
        from .narrative import narrative_check as _ncheck
        _rep = _ncheck(board)
        lines += ["", "## Narrative (v1.7 beat layer)", "",
                  f"- Story: {nv.get('story_sentence', '')}",
                  f"- Shape: {nv.get('shape', '')} | segment: {nv.get('segment', 'full')} | "
                  f"value: {nv.get('value_name', '')} | narrative score: "
                  f"{_rep['score']}/100 ({_rep['verdict']})"
                  + (" — BLOCKED" if _rep.get("blocked") else ""),
                  ]
        if board.get("shot_spec"):
            # Single-shot (v2.6): no Want/Need spine fill —
            # one honest intent line instead.
            lines.append(
                f"- Shot intent: "
                f"{board['shot_spec'].get('intent', '')}")
        else:
            lines += [f"- Want: {nv.get('want', '')}",
                      f"- Need: {nv.get('need', '')}"]
            if nv.get("shape") == "kishotenketsu":
                lines.append(f"- Reframe: {nv.get('reframe', '')}")
            else:
                lines.append(f"- Obstacle: {nv.get('obstacle', '')}")
            lines += [f"- Stakes: {nv.get('stakes', '')}",
                      f"- Turn: {nv.get('turn', '')}"]
        lines += [f"- Opening image: {nv.get('opening_image', '')}",
                  f"- Final image: {nv.get('final_image', '')}"]
        _hook = nv.get("hook") or {}
        if _hook:
            lines.append(f"- Hook: {_hook.get('type', '')}; open loop: "
                         f"{_hook.get('open_loop', '')} (closes at shot "
                         f"{_hook.get('close_beat', '?')})")
        for _f in _rep.get("findings", []):
            lines.append(f"- [{_f['rule']} · {_f['severity']}] {_f['message']}")
    lines += [
        "",
        "| # | Beat | Time | Camera |",
        "|---|------|------|--------|",
    ]
    for s in board["shots"]:
        lines.append(f"| {s['index']} | {s['beat']} | {s['start']}–{s['end']}s | {s['camera']} |")
    lines.append("")
    for s in board["shots"]:
        lines += [
            f"## Shot {s['index']} — {s['beat']} ({s['seconds']}s)",
            f"- Camera: {s['camera']}",
            (f"- Grammar: {s.get('shot_size', '')} at {s.get('camera_angle_deg', 0):+d} degrees; "
             f"verb task: {s.get('verb_task', '')}; rhythm: {s.get('rhythm', '')}; "
             f"cut reason: {s.get('cut_reason', '')}; "
             f"transition in: {s.get('transition_in', {}).get('type', 'hard_cut')}"
             f"{' (beauty close-up)' if s.get('is_beauty_closeup') else ''}"
             f"{' (insert)' if s.get('is_insert') else ''}"
             f"{' (reaction)' if s.get('is_reaction') else ''}"),
            f"- Snapshots: {s.get('start_snapshot_id', '?')} -> {s.get('end_snapshot_id', '?')}",
            (f"- Narrative: role={s.get('beat_role', '')}; "
             f"{s.get('value_name', '')} {s.get('value_before', '')}->"
             f"{s.get('value_after', '')}; link={s.get('causal_link', '')}; "
             f"gap={s.get('info_gap', '')}"
             + (f"; setup={s['setup_ref']}" if s.get("setup_ref") else "")
             + (f"; payoff={s['payoff_ref']}" if s.get("payoff_ref") else "")
             + (f"; reward: {s['micro_reward']}" if s.get("micro_reward") else ""))
            if s.get("beat_role") else "- Narrative: (none)",
            f"- Assets: {', '.join(s.get('asset_refs', []))}",
            f"- Prompt: `{s['visual_prompt']}`",
            f"- Negative: `{s['negative_prompt']}`",
            f"- Restrictions: {'; '.join(s.get('restrictions', []))}",
            f"- Voiceover (EN): {s['voiceover_en']}",
            f"- Note: {s['note']}",
            f"- Start state: {state_to_text(s['start_state'])}" if isinstance(s.get('start_state'), dict) else f"- Start state: {s.get('start_state', '')}",
            f"- End state: {state_to_text(s['end_state'])}" if isinstance(s.get('end_state'), dict) else f"- End state: {s.get('end_state', '')}",
        ]
        if s.get("cut_point"):
            cp = s["cut_point"]
            lines.append(f"- Cut point: {cp['action']} — cut at {cp['progress_pct']}% of the movement "
                         f"(33-50% window, {cp.get('action_overlap_pct', 70)}% shared phase); "
                         f"next viewpoint: {cp['next_viewpoint']}; resume: {cp['resume_point']}")
            if cp.get("musical_accent"):
                acc = cp["musical_accent"]
                lines.append(f"- Musical accent: bar {acc['bar']} count {acc['count']} "
                             f"at {acc['time_s']}s — {acc['description']}")
        if s.get("start_prop_state") and s.get("end_prop_state"):
            sp, ep = s["start_prop_state"], s["end_prop_state"]
            lines.append(f"- Prop @P01: opens {sp['position']} (holder: {sp['holder']}); "
                         f"action: {s.get('prop_action', '')}; "
                         f"closes {ep['position']} (holder: {ep['holder']})")
        if s.get("choreography"):
            ch = s["choreography"]
            lines.append(f"- Choreography: bar {ch['bar']} counts {ch['counts']} — {ch['phrase']}")
        lines.append("")
    if board.get("shot_spec"):
        from .shotspec import format_shot_spec as _fmt_spec
        lines += ["## Shot spec (v2.6 single-shot)", "",
                  "```", _fmt_spec(board["shot_spec"]), "```", ""]
    if board.get("tail_frame"):
        tf = board["tail_frame"]
        lines += ["## Tail frame (action cut point)", ""]
        if tf.get("action"):
            lines += [f"- Snapshot: {tf.get('snapshot_id', '?')}",
                      f"- Action: {tf['action']}",
                      f"- Cut at: {tf['progress_pct']}%",
                      f"- Next viewpoint: {tf['next_viewpoint']}",
                      f"- Resume: {tf['resume_point']}", ""]
        lines += [tf["description"], ""]
    return "\n".join(lines)
