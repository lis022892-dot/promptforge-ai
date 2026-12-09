"""Six-school routing for Muse-class video generation (v2.0).

An empirical study of 205 viral Muse prompts plus 8 real MP4s
(LiEvancool, X Article 《拆完 205 条 Muse 爆款｜6 大视频流派》,
2026-12; source library apimodels/muse-video-prompts, CC-BY-4.0)
found that prompt craft splits into six schools with wildly
different prompt lengths, reference-image dependence and
monetization paths — and that borrowing one school's prompt shape
for another school's job is the top cause of failed generations.

This module encodes that study as data PromptForge can act on:

- ``SCHOOLS`` — the six schools: our genre members, measured
  prompt-length band, reference dependence, monetization, red lines.
- ``GENRE_SCHOOL`` / ``GENRE_BUDGETS`` — per-genre school and
  prompt-length budget (in length units, see
  :func:`prompt_length_units`), stamped onto ``core.GENRES``.
- ``route_genre(goal, monetization)`` — goal-first routing:
  起号练手 / 带货 / 分成 / 接单 / 连载 → ranked school + genre
  recommendations with rationale.

All numbers are the study's measurements of a public prompt
library, not vendor documentation; treat them as practitioner
evidence (the Muse ceiling itself — 720p, 24fps, ~10s per
segment, no audio input — is encoded in ``dialects``).
"""
from __future__ import annotations

import re

# ------------------------------------------------------------------
# The six schools. Length bands are in length units (see
# prompt_length_units): the study measured Chinese prompts in 字
# (characters); one Latin word counts as ~2 units so English
# prompts land on the same scale.
# ------------------------------------------------------------------

SCHOOLS: dict[str, dict] = {
    "pov_lifestyle": {
        "name": "活人感生活与男友 POV",
        "name_en": "lived-in lifestyle / boyfriend POV",
        "genres": ["healing", "romance", "travel", "food", "pets",
                   "home", "workplace", "comedy"],
        "budget": (400, 600),
        "median_measured": 401,
        "ref_dependence": "low-medium (37.3% of samples need refs)",
        "share_of_library": "32.7% (67/205)",
        "monetization": (
            "抖音/小红书素颜、穿搭、居家好物种草号；日本 AI 博主"
            "验证过的「前端生活短视频引流、后端会员订阅」路径；"
            "改造成稳定接单号（避开擦边限流）"),
        "redlines": [
            "10 秒内锁死 2-3 个自然动作；4-5 个强互动桥段会让"
            "模型在约 6.8s 自行切镜并漂出陌生脸（MV033 实测）",
            "活人感来自手机直拍毛边（暖黄灯、未整理的桌面），"
            "不是美颜堆字",
        ],
        "mechanism": "短词（约 500 字）+ 手机直拍质感；权重给生活细节，不给静态特写描写",
    },
    "dance_beatcut": {
        "name": "卡点变装与热舞",
        "name_en": "beat-cut outfit change / dance",
        "genres": ["dance", "music", "sports", "fitness"],
        "budget": (700, 1200),
        "median_measured": 1845,
        "ref_dependence": "high (72.0%; multi-shot beat-cut 96.8%)",
        "share_of_library": "24.4% (50/205)",
        "monetization": (
            "服饰换装带货、高完播颜值起号转商单、卖剪映/AI "
            "模板引流"),
        "redlines": [
            "缺原图的多镜词禁止裸跑：先出三视图 + 脸部特写双图锁定",
            "参考图文件名严禁中文（触发上游 HTTP 400）",
            "删手提小包、避大拐角镜；旋转短裙写明同色安全裤",
            "强动词档：删毛孔/睫毛描写，权重全给肢体与转场",
        ],
        "mechanism": "精准卡秒 + 双图锁定（全身三视图锁衣、特写锁脸）；字数压 700-1200",
    },
    "faceless_sensory": {
        "name": "不露脸奇观与感官",
        "name_en": "faceless spectacle / sensory",
        "genres": ["asmr", "nature", "documentary", "history",
                   "kids", "education", "knowledge"],
        "budget": (600, 1200),
        "median_measured": None,
        "ref_dependence": "lowest (10.4%) — ~90% text-only",
        "share_of_library": "23.4% (48/205)",
        "monetization": (
            "YouTube Shorts / 抖音中视频分成；K12 启蒙与助眠"
            "解压矩阵；古诗词/历史连载吃长尾"),
        "redlines": [
            "声音层必须当主角写：Muse 强制带音频，不写具体"
            "环境拟音会被廉价伴奏毁掉整条助眠片",
            "长内容按每句/每段拆 10 秒一段再拼接，禁止一条"
            "50 秒生成词",
        ],
        "mechanism": "声音层当主角写；无真人脸绕开肖像权与变脸焦虑；文字 600-1200",
    },
    "fashion_portrait": {
        "name": "时尚人像与复古情绪",
        "name_en": "fashion portrait / retro mood",
        "genres": ["beauty"],
        "budget": (1800, 2400),
        "median_measured": 2124,
        "ref_dependence": "medium",
        "share_of_library": "11.7% (24/205)",
        "monetization": (
            "纯颜值号易陷「点赞多变现难」；必须绑定垂直消费"
            "场景：妆容评测、胶片滤镜教程、面料近拍、美妆/"
            "摄影种草与视觉样片单"),
        "redlines": [
            "真实感 = 约 200 字反美化清单（毛孔/微卡粉/浅痘坑/"
            "碎发）+ 一瞬闪光高光，不是「4K 电影级」废词",
            "47 字一句话直出靠抽卡撞默认审美，无法做成风格"
            "统一的连载账号",
        ],
        "mechanism": "字数全花在皮肤微瑕疵与真实光学反应；砍掉 4K/30fps 无效词",
    },
    "multi_act_drama": {
        "name": "多段剧情与短剧",
        "name_en": "multi-act drama / short series",
        "genres": ["drama", "epic", "wuxia", "scifi", "cyberpunk",
                   "mystery", "horror", "noir"],
        "budget": (2400, 3800),
        "median_measured": 3758,
        "ref_dependence": "medium-high (62.5% of samples exceed 10s)",
        "share_of_library": "7.8% (16/205)",
        "monetization": (
            "B 端创意样片、奇幻/悬疑漫剧分账、历史故事连载"),
        "redlines": [
            "按 10 秒切 3-6 幕，绝不硬塞单次生成",
            "主角外貌/服饰/道具段落每幕一字不改复用；末帧或 "
            "resume_from_snapshot_id 链式接续；强视觉符号稳连续感",
            "Muse 跨段锁脸弱：严格同脸近景对戏换 Seedance 类"
            "强角色参考模型",
            "中文长对白易飘台湾腔：内地剧情无声出片 + 后期"
            "配音对口型",
        ],
        "mechanism": "分幕接续四纪律：10s 切幕、主体段落逐字复用、末帧链、视觉符号",
    },
    "ugc_commerce": {
        "name": "AI UGC 电商带货口播",
        "name_en": "AI UGC commerce talking-head",
        "genres": ["product", "tech", "cars", "gaming"],
        "budget": (300, 600),
        "median_measured": None,
        "ref_dependence": "first-frame mother image (neutral expression)",
        "share_of_library": "0/205 in the viral library (the money school is invisible there)",
        "monetization": (
            "欧美独立站 / TikTok Shop / Meta 信息流投流；真人"
            "UGC 单条 $50-200，AI 生成一天测 5-10 套钩子"),
        "redlines": [
            "提示词写英文：中文词出影棚模特脸，英文词出普通"
            "素人脸（欧美受众）",
            "首帧中性放松表情：首帧皱眉 → 动态演成哭",
            "A-roll/B-roll 混剪，每段台词 7-9 秒；产品静置"
            "桌面，复杂动作拆 4 秒无口播 B-roll",
            "中文带货同样无声口播姿态 + 后期配音口型同步",
        ],
        "mechanism": "A/B-roll 混剪；每段 7-9s；钩子批量测、演示复用",
    },
}

GENRE_SCHOOL: dict[str, str] = {}
for _school_id, _school in SCHOOLS.items():
    for _genre in _school["genres"]:
        GENRE_SCHOOL[_genre] = _school_id

# Per-genre budget = its school's band, with two measured
# refinements: kids/education explainers run a touch longer than
# pure sensory, and tech reviews sit between UGC and mid bands.
GENRE_BUDGETS: dict[str, tuple[int, int]] = {
    genre: SCHOOLS[school]["budget"]
    for genre, school in GENRE_SCHOOL.items()
}
GENRE_BUDGETS.update({
    "kids": (500, 1000),
    "education": (700, 1400),
    "knowledge": (700, 1400),
    "tech": (500, 1000),
    "gaming": (500, 1000),
    "cars": (500, 1000),
})

_CJK_RE = re.compile(r"[一-鿿]")
_LATIN_WORD_RE = re.compile(r"[A-Za-z0-9']+")


def prompt_length_units(text: str) -> int:
    """Prompt length on the study's 字 scale: each CJK character
    counts 1, each Latin word counts 2 (rough 字 equivalence, so
    English and Chinese prompts share one budget scale)."""
    return len(_CJK_RE.findall(text)) + 2 * len(_LATIN_WORD_RE.findall(text))


def genre_budget(genre: str) -> tuple[int, int] | None:
    return GENRE_BUDGETS.get(genre)


def school_of(genre: str) -> dict | None:
    school_id = GENRE_SCHOOL.get(genre)
    if school_id is None:
        return None
    return {"id": school_id, **SCHOOLS[school_id]}


# ------------------------------------------------------------------
# Goal routing. Goals come from the study's routing table: 练手
# 起号 → schools 1/3 (lowest ref burden, lowest draw frustration);
# 带货 → school 6; 分成 → school 3; 接单 → 6/4/5 by client type;
# 连载 → 5/3.
# ------------------------------------------------------------------

GOALS: dict[str, dict] = {
    "起号练手": {
        "aliases": ["起号", "练手", "涨粉", "starter", "growth", "practice"],
        "routes": [
            ("pov_lifestyle", "参考图负担最低、抽卡挫败感最低，短词即出片"),
            ("faceless_sensory", "近九成纯文字直出，无肖像权与变脸风险"),
            ("dance_beatcut", "停滑率最高，但双图锁定门槛高，第二阶段再上"),
        ],
    },
    "带货": {
        "aliases": ["卖货", "电商", "commerce", "selling", "ads", "ugc"],
        "routes": [
            ("ugc_commerce", "离钱最近：一条演示配多套钩子批量测，省下真人 UGC 成本"),
            ("dance_beatcut", "服饰换装带货与高完播商单"),
            ("pov_lifestyle", "居家好物/穿搭种草，活人感转化"),
        ],
    },
    "分成": {
        "aliases": ["流量分成", "播放分成", "revenue share", "monetization", "adsense"],
        "routes": [
            ("faceless_sensory", "YouTube Shorts / 抖音中视频分成最稳，矩阵可复制"),
            ("multi_act_drama", "漫剧分账与历史连载长尾"),
            ("pov_lifestyle", "生活流引流 + 会员订阅后端"),
        ],
    },
    "接单": {
        "aliases": ["商单", "客户", "freelance", "client work", "orders"],
        "routes": [
            ("ugc_commerce", "品牌方 UGC 素材单：批量钩子测款是硬需求"),
            ("fashion_portrait", "美妆/摄影种草与视觉样片单（绑定垂直场景）"),
            ("multi_act_drama", "B 端创意样片"),
        ],
    },
    "连载": {
        "aliases": ["系列", "短剧", "series", "serial", "episodes"],
        "routes": [
            ("multi_act_drama", "分幕接续四纪律专为 30-60s 连贯剧情与连载设计"),
            ("faceless_sensory", "古诗词/历史/启蒙连载，纯文字可日更"),
            ("pov_lifestyle", "生活流人设连载（同一张脸的日常）"),
        ],
    },
}


def _resolve_goal(goal: str) -> str | None:
    goal = (goal or "").strip()
    if goal in GOALS:
        return goal
    low = goal.lower()
    for name, spec in GOALS.items():
        if low == name.lower() or low in [a.lower() for a in spec["aliases"]]:
            return name
    for name, spec in GOALS.items():
        if name in goal or any(a in goal for a in spec["aliases"]):
            return name
    return None


def route_genre(goal: str, monetization: str | None = None) -> dict:
    """Recommend schools + genres for a creator goal.

    ``goal``: 起号练手 / 带货 / 分成 / 接单 / 连载 (aliases and
    English accepted). ``monetization`` optionally names the money
    path (e.g. "分成", "带货", "会员订阅") and re-ranks routes
    whose school monetization mentions it. Returns ranked
    recommendations with rationale, budget band, reference needs
    and red lines per school. Unknown goals return the full goal
    list instead of guessing.
    """
    resolved = _resolve_goal(goal)
    if resolved is None:
        return {
            "ok": False,
            "goal": goal,
            "known_goals": sorted(GOALS),
            "message": ("unknown goal — pick one of: "
                        + ", ".join(sorted(GOALS))),
            "recommendations": [],
        }
    routes = list(GOALS[resolved]["routes"])
    if monetization:
        money = monetization.strip()
        routes.sort(key=lambda r: 0 if money in SCHOOLS[r[0]]["monetization"]
                    else 1)
    recommendations = []
    for rank, (school_id, rationale) in enumerate(routes, start=1):
        school = SCHOOLS[school_id]
        recommendations.append({
            "rank": rank,
            "school": school_id,
            "school_name": school["name"],
            "school_name_en": school["name_en"],
            "genres": list(school["genres"]),
            "rationale": rationale,
            "prompt_budget_units": list(school["budget"]),
            "ref_dependence": school["ref_dependence"],
            "monetization": school["monetization"],
            "mechanism": school["mechanism"],
            "redlines": list(school["redlines"]),
        })
    return {
        "ok": True,
        "goal": resolved,
        "monetization": monetization,
        "recommendations": recommendations,
        "ceiling_reminder": (
            "Muse native ceiling: 720p, 24fps, ~10s per segment, "
            "no audio input — specs written beyond it are ignored "
            "(see dialects.muse)"),
        "source": ("LiEvancool 6-school study of 205 viral Muse "
                   "prompts + 8 MP4s (practitioner measurements)"),
    }


def route_to_markdown(result: dict) -> str:
    if not result.get("ok"):
        return (f"# Genre routing\n\n{result.get('message', '')}\n")
    lines = [f"# Genre routing — goal: {result['goal']}", ""]
    if result.get("monetization"):
        lines.append(f"Monetization filter: {result['monetization']}")
        lines.append("")
    for rec in result["recommendations"]:
        lines += [
            f"## {rec['rank']}. {rec['school_name']} ({rec['school']})",
            "",
            f"- Genres: {', '.join(rec['genres'])}",
            f"- Why: {rec['rationale']}",
            f"- Prompt budget: {rec['prompt_budget_units'][0]}–"
            f"{rec['prompt_budget_units'][1]} length units",
            f"- Reference dependence: {rec['ref_dependence']}",
            f"- Mechanism: {rec['mechanism']}",
            f"- Monetization: {rec['monetization']}",
            "- Red lines:",
        ]
        lines += [f"  - {r}" for r in rec["redlines"]]
        lines.append("")
    lines.append(f"> {result['ceiling_reminder']}")
    lines.append(f"> Source: {result['source']}")
    return "\n".join(lines)
