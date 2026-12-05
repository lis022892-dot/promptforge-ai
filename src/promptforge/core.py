"""Storyboard generation — deterministic, offline, zero dependencies.

Turns a one-line idea into a shot-by-shot storyboard for AI video tools:
visual prompt, negative prompt, camera, duration and an English voiceover
line for every shot. No network, no API key, no model download.

v0.2: 10 bilingual genres, platform presets, up to 10 beats.
v0.9: five more storyboard genres (noir, cyberpunk, documentary, food,
sports), matching the cinematic pack list.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict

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
        "style": "cinematic contrast, dramatic rim light, low angle",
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
        "keys": ["food", "cooking", "recipe", "美食", "做菜", "食谱"],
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
}
DEFAULT_GENRE = {
    "style": "cinematic, clean composition, consistent characters",
    "camera": ["establishing wide shot", "medium shot", "close-up"],
    "music": "fitting background music, balanced mix",
}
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


def _key_matches(key: str, low: str) -> bool:
    # ASCII keys match on word boundaries so "ad" does not fire inside "bread";
    # CJK keys match as substrings (no word boundaries in Chinese text).
    if key.isascii():
        return re.search(rf"\b{re.escape(key)}\b", low) is not None
    return key in low


def detect_genre(idea: str) -> tuple[str, dict]:
    low = idea.lower()
    for name, g in GENRES.items():
        if any(_key_matches(k, low) for k in g["keys"]):
            return name, g
    return "general", DEFAULT_GENRE


def split_subject(idea: str) -> str:
    s = re.sub(r"\s+", " ", idea.strip().strip("。.!！"))
    return s[:120] if s else "an original character in a memorable scene"


def make_storyboard(idea: str, total_seconds: int = 25, shots: int = 5, platform: str = "short") -> dict:
    if not (5 <= total_seconds <= 600):
        raise ValueError("total_seconds must be between 5 and 600")
    if not (1 <= shots <= 10):
        raise ValueError("shots must be between 1 and 10")
    if platform not in PLATFORMS:
        raise ValueError(f"platform must be one of {sorted(PLATFORMS)}")
    genre_name, g = detect_genre(idea)
    subject = split_subject(idea)
    plat = PLATFORMS[platform]
    per = round(total_seconds / shots, 1)
    out: list[Shot] = []
    cursor = 0.0
    for i in range(shots):
        beat, note = BEATS[i % len(BEATS)]
        camera = g["camera"][i % len(g["camera"])]
        end = round(total_seconds if i == shots - 1 else cursor + per, 1)
        out.append(
            Shot(
                index=i + 1,
                beat=beat,
                seconds=round(end - cursor, 1),
                start=cursor,
                end=end,
                visual_prompt=f"{subject}, beat: {beat.lower()}, {g['style']}, {camera}, consistent character design, high detail",
                negative_prompt=NEGATIVE,
                camera=camera,
                voiceover_en=f"[{beat}] Narration for: {subject[:60]}",
                note=note,
            )
        )
        cursor = end
    return {
        "title": subject[:60],
        "genre": genre_name,
        "platform": platform,
        "total_seconds": total_seconds,
        "aspect_ratio": plat["aspect_ratio"],
        "platform_note": plat["note"],
        "music_direction": g["music"],
        "consistency_lock": "Lock character, outfit, palette and lighting in shot 1 and reuse them verbatim in every later prompt.",
        "shots": [asdict(s) for s in out],
    }


def to_markdown(board: dict) -> str:
    lines = [
        f"# Storyboard: {board['title']}",
        "",
        f"- Genre: **{board['genre']}** | Platform: **{board['platform']}** ({board['aspect_ratio']}) | Total: **{board['total_seconds']}s**",
        f"- Platform note: {board['platform_note']}",
        f"- Music: {board['music_direction']}",
        f"- Consistency lock: {board['consistency_lock']}",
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
            f"- Prompt: `{s['visual_prompt']}`",
            f"- Negative: `{s['negative_prompt']}`",
            f"- Voiceover (EN): {s['voiceover_en']}",
            f"- Note: {s['note']}",
            "",
        ]
    return "\n".join(lines)
