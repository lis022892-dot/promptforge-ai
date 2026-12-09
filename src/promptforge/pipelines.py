"""Pipeline presets — production flows as declarative data.

Method note (v1.8): treating a pipeline as a declarative manifest —
ordered stages, each declaring the artifacts it consumes and
produces, the backends it may use, whether it checkpoints, whether
it gates on a human, what reviewers look at and what "done" means —
follows the pipeline-manifest method of OpenMontage (AGPL-3.0;
method studied, no code copied). The five presets, the JSON format
and the validator here are PromptForge's own, written around our
tools (storyboard/narrative layer, budget guard, asset ledger,
segment checkpoints, ClipForge for cutting).

A preset is a plan, not an executor: it tells an agent (or a human)
what stages exist, what each stage must produce, and where the
gates are. ``validate_pipeline`` checks the plan itself — artifact
chain continuity, backend names against the registry, budget and
gate sanity — so a broken plan fails before any money moves.
"""
from __future__ import annotations

import json
from pathlib import Path

from .backends import BACKENDS
from .budget import BudgetGuard

_DATA_DIR = Path(__file__).parent / "data" / "pipelines"

REQUIRED_STAGE_FIELDS = ("name", "purpose", "inputs", "outputs",
                         "checkpoint", "human_gate",
                         "review_focus", "success_criteria")

# Director review discipline (v1.9): a stage may declare
# ``director_gate: true`` — a named director must approve its output
# before the pipeline proceeds — and ``max_review_rounds`` (default
# 2, hard cap 2: a third revise round is a process failure, not a
# review outcome; see meta.bump_review / checkpoint.review).
DEFAULT_MAX_REVIEW_ROUNDS = 2
MAX_REVIEW_ROUNDS_CAP = 2


def stage_director_gate(stage: dict) -> bool:
    return bool(stage.get("director_gate")) if isinstance(stage, dict) \
        else False


def stage_max_review_rounds(stage: dict) -> int:
    """The stage's director review budget (default 2). Assumes the
    stage passed validate_pipeline; invalid values fall back to the
    default rather than raising here."""
    rounds = stage.get("max_review_rounds") if isinstance(stage, dict) \
        else None
    if isinstance(rounds, int) and not isinstance(rounds, bool) \
            and 1 <= rounds <= MAX_REVIEW_ROUNDS_CAP:
        return rounds
    return DEFAULT_MAX_REVIEW_ROUNDS


def list_pipelines() -> list[str]:
    return sorted(p.stem for p in _DATA_DIR.glob("*.json"))


def load_pipeline(name_or_path: str) -> dict:
    """Load a preset by name, or a pipeline JSON file by path."""
    path = Path(name_or_path)
    if not path.exists():
        path = _DATA_DIR / f"{name_or_path}.json"
    if not path.exists():
        raise ValueError(
            f"unknown pipeline {name_or_path!r}; known: {list_pipelines()}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_pipeline(pipeline: dict) -> dict:
    """Validate a pipeline definition; returns problems, never raises
    on shape issues (a bad plan is data to report, not a crash)."""
    problems: list[dict] = []

    def err(msg: str) -> None:
        problems.append({"level": "error", "msg": msg})

    def warn(msg: str) -> None:
        problems.append({"level": "warning", "msg": msg})

    if not isinstance(pipeline, dict):
        return {"ok": False, "problems": [
            {"level": "error", "msg": "pipeline must be a JSON object"}]}
    for field in ("name", "version", "description", "stages"):
        if not pipeline.get(field):
            err(f"missing required field {field!r}")
    budget = pipeline.get("budget_default_usd")
    if budget is not None and (not isinstance(budget, (int, float))
                               or budget < 0):
        err("budget_default_usd must be a number >= 0")
    stages = pipeline.get("stages")
    if not isinstance(stages, list) or not stages:
        err("stages must be a non-empty list")
        return {"ok": False, "problems": problems}

    external = set(pipeline.get("external_inputs") or [])
    available = set(external)
    seen_names: set[str] = set()
    produced_by: dict[str, str] = {}
    for idx, stage in enumerate(stages):
        where = f"stage {idx + 1}"
        if not isinstance(stage, dict):
            err(f"{where}: stage must be an object")
            continue
        name = stage.get("name", "")
        where = f"stage {name!r}" if name else where
        for field in REQUIRED_STAGE_FIELDS:
            if field not in stage:
                err(f"{where}: missing field {field!r}")
        if name in seen_names:
            err(f"{where}: duplicate stage name")
        seen_names.add(name)
        for artifact in stage.get("inputs") or []:
            if artifact not in available:
                err(f"{where}: input {artifact!r} is not produced by an "
                    f"earlier stage and is not an external input")
        for artifact in stage.get("outputs") or []:
            if artifact in produced_by:
                warn(f"{where}: output {artifact!r} also produced by "
                     f"{produced_by[artifact]!r} (later stage overwrites)")
            produced_by[artifact] = name
            available.add(artifact)
        for backend in stage.get("backends") or []:
            if backend not in BACKENDS:
                err(f"{where}: unknown backend {backend!r} "
                    f"(not in the backend registry)")
        retries = stage.get("max_retries")
        if retries is not None and (not isinstance(retries, int)
                                    or retries < 1):
            err(f"{where}: max_retries must be an integer >= 1")
        director_gate = stage.get("director_gate", False)
        if not isinstance(director_gate, bool):
            err(f"{where}: director_gate must be true or false")
            director_gate = False
        rounds = stage.get("max_review_rounds")
        if rounds is not None and (
                not isinstance(rounds, int) or isinstance(rounds, bool)
                or not 1 <= rounds <= MAX_REVIEW_ROUNDS_CAP):
            err(f"{where}: max_review_rounds must be an integer "
                f"1-{MAX_REVIEW_ROUNDS_CAP} (got {rounds!r}) — a "
                f"director gets at most {MAX_REVIEW_ROUNDS_CAP} "
                f"revise rounds; round 3 means the brief, not the "
                f"work, needs fixing")
        if director_gate and not stage.get("review_focus"):
            err(f"{where}: director_gate is true but review_focus "
                f"is missing or empty — a director gate must say "
                f"what the director reviews")
        if stage.get("checkpoint") is not True:
            warn(f"{where}: checkpoint is not true — a failure here "
                 f"restarts the pipeline instead of resuming")
        if not stage.get("success_criteria"):
            warn(f"{where}: no success_criteria — the stage has no "
                 f"definition of done")
    if not any(s.get("human_gate") for s in stages if isinstance(s, dict)):
        warn("no stage gates on a human — fully unattended pipelines "
             "should be a deliberate choice")
    return {"ok": not any(p["level"] == "error" for p in problems),
            "problems": problems,
            "stages": len(stages),
            "artifacts": sorted(produced_by)}


def stage_order(pipeline: dict) -> list[str]:
    return [s["name"] for s in pipeline.get("stages", [])]


def format_pipeline(pipeline: dict) -> str:
    lines = [f"{pipeline.get('name')} v{pipeline.get('version')} — "
             f"{pipeline.get('category', '')}",
             pipeline.get("description", ""),
             f"default budget: ${pipeline.get('budget_default_usd', 0):.2f}"]
    for i, stage in enumerate(pipeline.get("stages", []), 1):
        gates = []
        if stage.get("checkpoint"):
            gates.append("checkpoint")
        if stage.get("human_gate"):
            gates.append("human gate")
        if stage.get("director_gate"):
            gates.append(
                f"director gate (≤{stage_max_review_rounds(stage)} "
                f"review rounds)")
        lines.append(f"\n{i}. {stage['name']} ({', '.join(gates) or 'no gates'}"
                     f"; max retries {stage.get('max_retries', '-')})")
        lines.append(f"   {stage.get('purpose', '')}")
        lines.append(f"   in: {', '.join(stage.get('inputs') or []) or '-'}"
                     f"  ->  out: {', '.join(stage.get('outputs') or [])}")
        if stage.get("backends"):
            lines.append(f"   backends: {', '.join(stage['backends'])}")
        for focus in stage.get("review_focus") or []:
            lines.append(f"   review: {focus}")
        for crit in stage.get("success_criteria") or []:
            lines.append(f"   done when: {crit}")
    return "\n".join(lines)


def format_validation(report: dict) -> str:
    lines = [f"pipeline validation: {'OK' if report['ok'] else 'FAILED'} "
             f"({report.get('stages', 0)} stages)"]
    for p in report["problems"]:
        lines.append(f"  [{p['level']}] {p['msg']}")
    if not report["problems"]:
        lines.append("  (no problems)")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# UGC matrix (v1.10): hook x demo sales-video matrix.
#
# Method (TikTok UGC matrix practice): a sales video splits into a
# hook (first ~3s) and a demo (product in use). The demo is made
# ONCE and shared; hooks are batch-varied. ONE face pairs with ONE
# hook, strictly 1:1 — reuse a face across hooks and the weekly
# data can no longer attribute performance to face vs hook. The
# demo narration is cloned from each hook's opening voice so every
# finished video sounds like one person. Finished videos land in
# the platform inbox/drafts for a human final check; nothing
# auto-posts. Practitioner reference (self-reported): ~$0.75 per
# finished video on a credits platform.
#
# Three gates, in order: 定妆 (portrait lock — faces visually
# checked before any video spend) -> 试样 (sample — voice QC +
# listen test on a sample before batching) -> 铺量 (scale-out —
# batch assembly only after both earlier gates pass). No scaling
# before a visual check at each gate.
# ---------------------------------------------------------------------------

HOOK_FORMULA = {
    "claim": "an unbelievable claim the viewer wants to see proven",
    "bridge": "a 'watch this' bridge that hands off to the demo",
    "reveal_rule": "the product name is revealed only in the demo, "
                   "never in the hook",
    "numbers_rule": "every number in a hook must be true and "
                    "achievable by us",
    "max_words": 25,
    "seconds": 3,
}

UGC_GATES = [
    {"gate": "定妆", "stage": "character_lock",
     "rule": "faces visually checked and portrait-locked before "
             "any video spend"},
    {"gate": "试样", "stage": "hook_generation",
     "rule": "sample hook clips pass voice QC + human listen test "
             "before the batch runs"},
    {"gate": "铺量", "stage": "assembly",
     "rule": "scale-out only after 定妆 and 试样 gates pass; "
             "per-video cost estimated via the budget guard "
             "before generation"},
    {"gate": "发布终检", "stage": "publish_inbox",
     "rule": "videos land in the platform inbox/drafts; a human "
             "does the final visual check and sets caption/music/"
             "visibility on the phone; AI-content label on"},
]

# Muse UGC school rules (v2.0, six-school study school 6 —
# measured on a real 33.8s Muse UGC ad): prompts in English
# produce ordinary Western faces while Chinese prompts produce
# over-polished model faces; the mother/first frame must be a
# neutral relaxed expression (a frowning first frame animates
# into crying); A-roll/B-roll split with 7-9s lines; product
# static on the table, complex handling in silent ~4s B-roll.
UGC_SCHOOL_RULES = {
    "prompt_language_western": "en",
    "first_frame_expression": "neutral",
    "line_seconds_min": 7.0,
    "line_seconds_max": 9.0,
    "broll_silent_seconds": 4.0,
    "product_handling": "static_on_table",
    "chinese_dialogue": "silent generation + post dubbing/lip-sync "
                        "(native long Mandarin drifts in accent)",
}

_NEUTRAL_EXPRESSIONS = {"neutral", "relaxed", "calm", "中性", "放松",
                        "平静", "neutral relaxed"}
_CJK_RE = __import__("re").compile(r"[一-鿿]")


def _has_cjk(text: str) -> bool:
    return bool(_CJK_RE.search(str(text or "")))


def validate_ugc_face(face: dict) -> list[str]:
    """School-6 face rules: neutral first frame; English prompt
    language for Western faces (Chinese prompts over-polish)."""
    problems: list[str] = []
    if not isinstance(face, dict):
        return ["face must be an object"]
    expr = str(face.get("first_frame_expression")
               or face.get("expression") or "neutral").strip().lower()
    if expr not in _NEUTRAL_EXPRESSIONS:
        problems.append(
            f"first_frame_expression is {expr!r} — the mother/"
            f"first frame must be neutral and relaxed; a "
            f"frowning first frame animates into crying "
            f"(emotion must grow inside the video)")
    audience = str(face.get("audience") or face.get("face_origin")
                   or "western").strip().lower()
    lang = str(face.get("prompt_language") or "").strip().lower()
    if audience in ("western", "en", "english", "欧美") and lang \
            and lang not in ("en", "english"):
        problems.append(
            f"prompt_language is {lang!r} for a Western face — "
            f"write UGC prompts in English; Chinese prompts "
            f"produce over-polished model faces, English "
            f"prompts produce ordinary people")
    prompt_text = str(face.get("prompt") or face.get("face_prompt") or "")
    if audience in ("western", "en", "english", "欧美") \
            and prompt_text and _has_cjk(prompt_text):
        problems.append(
            "face prompt contains Chinese for a Western face — "
            "rewrite it in English (ordinary-person realism "
            "comes from English prompts on Muse)")
    return problems


def validate_ugc_demo(demo: dict) -> list[str]:
    """School-6 demo rules: A/B-roll split, 7-9s line cap,
    product static on the table (complex handling → silent
    ~4s B-roll), Chinese long dialogue → silent + dub."""
    problems: list[str] = []
    if not isinstance(demo, dict):
        return ["demo must be an object"]
    handling = str(demo.get("product_handling")
                   or "static_on_table").strip().lower()
    complex_action = bool(demo.get("complex_action")
                          or demo.get("handling_action"))
    has_broll = bool(demo.get("b_roll") or demo.get("broll"))
    if handling in ("handheld", "handheld_waving", "waving",
                    "held_and_shaken", "手持晃动"):
        if not has_broll:
            problems.append(
                "product_handling is handheld/waving with no "
                "B-roll cover — packaging text garbles when the "
                "product moves while talking; keep the product "
                "static on the table and move complex handling "
                "to a silent ~4s B-roll")
    if complex_action and not has_broll:
        problems.append(
            "demo declares a complex handling action but no "
            "B-roll — split pouring/applying into a silent "
            "~4s B-roll over the A-roll narration")
    for i, line in enumerate(demo.get("lines") or [], start=1):
        if not isinstance(line, dict):
            continue
        secs = line.get("seconds") or line.get("duration_seconds")
        if secs is not None and float(secs) > UGC_SCHOOL_RULES["line_seconds_max"]:
            problems.append(
                f"demo line {i} runs {float(secs):g}s — A-roll "
                f"lines cap at 7-9s each (measured cut points "
                f"on the reference UGC ad); split the line")
    narration = str(demo.get("narration") or "")
    dialogue_mode = str(demo.get("dialogue_mode") or "").strip().lower()
    if _has_cjk(narration) and len(narration) > 60 \
            and dialogue_mode not in ("silent_dub", "dub", "silent"):
        problems.append(
            "long Chinese narration with native dialogue — "
            "Muse long Mandarin drifts in accent; generate "
            "silent talking posture and dub/lip-sync in post "
            "(dialogue_mode: silent_dub)")
    return problems


def split_demo_lines(narration: str,
                     max_seconds: float = 9.0,
                     words_per_second: float = 2.5) -> list[dict]:
    """Split demo narration into A-roll lines of ≤9s (sentence
    boundaries first, word-count fallback)."""
    text = str(narration or "").strip()
    if not text:
        return []
    import re as _re
    sentences = [s.strip() for s in _re.split(r"(?<=[.!?。！？])\s+", text)
                 if s.strip()]
    lines: list[dict] = []
    for sentence in sentences or [text]:
        words = sentence.split()
        if _has_cjk(sentence):
            est = max(1.0, len(_CJK_RE.findall(sentence)) / 4.0)
        else:
            est = max(1.0, len(words) / words_per_second)
        if est <= max_seconds:
            lines.append({"text": sentence, "seconds": round(est, 2),
                          "roll": "a_roll"})
            continue
        # split long sentences by words/chars into ≤9s chunks
        if _has_cjk(sentence):
            chunk = int(max_seconds * 4)
            for i in range(0, len(sentence), chunk):
                part = sentence[i:i + chunk]
                lines.append({"text": part,
                              "seconds": round(len(_CJK_RE.findall(part)) / 4.0, 2),
                              "roll": "a_roll"})
        else:
            chunk = int(max_seconds * words_per_second)
            for i in range(0, len(words), chunk):
                part = " ".join(words[i:i + chunk])
                lines.append({"text": part,
                              "seconds": round(len(part.split()) / words_per_second, 2),
                              "roll": "a_roll"})
    return lines


def validate_hook(hook: dict) -> list[str]:
    """Check one hook against HOOK_FORMULA; returns problem strings
    (empty list = clean). Hook shape: {"text", "claim", "bridge",
    "product_name"?, "numbers": [{"value", "achievable": bool}]}."""
    problems: list[str] = []
    if not isinstance(hook, dict):
        return ["hook must be an object"]
    text = str(hook.get("text") or "")
    if not text.strip():
        problems.append("hook text is missing")
    if not str(hook.get("claim") or "").strip():
        problems.append("missing claim: a hook opens with an "
                        "unbelievable claim")
    if not str(hook.get("bridge") or "").strip():
        problems.append("missing bridge: a hook needs a 'watch this' "
                        "bridge into the demo")
    product = str(hook.get("product_name") or "").strip()
    if product and product.lower() in text.lower():
        problems.append(
            f"product name {product!r} appears in the hook text — "
            f"the reveal belongs to the demo")
    for number in hook.get("numbers") or []:
        if isinstance(number, dict) and number.get("achievable") is False:
            problems.append(
                f"number {number.get('value')!r} is not achievable — "
                f"hook numbers must be true and achievable by us")
    words = len(text.split())
    if words > HOOK_FORMULA["max_words"]:
        problems.append(
            f"hook text is {words} words — over the "
            f"{HOOK_FORMULA['max_words']}-word cap for "
            f"~{HOOK_FORMULA['seconds']}s of speech")
    return problems


def _ugc_id(entry: dict, *keys: str, fallback: str) -> str:
    for key in keys:
        value = entry.get(key) if isinstance(entry, dict) else None
        if value:
            return str(value)
    return fallback


def build_ugc_matrix(demo: dict, hooks: list[dict],
                     faces: list[dict], *,
                     backend: str = "kling",
                     image_backend: str = "generic-image",
                     tts_backend: str = "cloud-tts",
                     hook_seconds: float = 4.0,
                     demo_seconds: float = 15.0,
                     budget_total_usd: float = 15.0) -> dict:
    """Build a UGC hook x demo matrix: faces[i] pairs with hooks[i],
    strictly 1:1 (the attribution rule). Raises ValueError on a
    length mismatch, duplicate face/hook ids, or any hook that
    fails validate_hook. The demo is shared; each video's demo
    narration is voiced from its own face's hook voice."""
    if len(faces) != len(hooks):
        raise ValueError(
            f"1 face = 1 hook: got {len(faces)} faces and "
            f"{len(hooks)} hooks — counts must match exactly or "
            f"performance cannot be attributed to face vs hook")
    if not hooks:
        raise ValueError("a UGC matrix needs at least one face/hook pair")
    face_ids = [_ugc_id(f, "face_id", "id", fallback=f"face-{i + 1}")
                for i, f in enumerate(faces)]
    hook_ids = [_ugc_id(h, "hook_id", "id", fallback=f"hook-{i + 1}")
                for i, h in enumerate(hooks)]
    if len(set(face_ids)) != len(face_ids):
        raise ValueError(f"duplicate face ids {face_ids} — one face "
                         f"pairs with exactly one hook")
    if len(set(hook_ids)) != len(hook_ids):
        raise ValueError(f"duplicate hook ids {hook_ids} — one hook "
                         f"pairs with exactly one face")
    hook_problems: list[str] = []
    for hook_id, hook in zip(hook_ids, hooks):
        for problem in validate_hook(hook):
            hook_problems.append(f"hook {hook_id!r}: {problem}")
    # School-6 rules (v2.0): neutral first frames, English prompts
    # for Western faces, A/B-roll demo discipline.
    for face_id, face in zip(face_ids, faces):
        for problem in validate_ugc_face(face):
            hook_problems.append(f"face {face_id!r}: {problem}")
    for problem in validate_ugc_demo(demo or {}):
        hook_problems.append(f"demo: {problem}")
    # English hook text for Western faces: a Chinese hook line
    # paired with a Western face breaks the ordinary-person rule.
    for (face_id, face), (hook_id, hook) in zip(
            zip(face_ids, faces), zip(hook_ids, hooks)):
        audience = str(face.get("audience") or face.get("face_origin")
                       or "western").strip().lower()
        if audience in ("western", "en", "english", "欧美") \
                and _has_cjk(str(hook.get("text") or "")):
            hook_problems.append(
                f"hook {hook_id!r}: hook text is Chinese for "
                f"Western face {face_id!r} — write UGC hooks "
                f"in English (ordinary-person realism)")
    if hook_problems:
        raise ValueError("hook validation failed: "
                         + "; ".join(hook_problems))

    n = len(hooks)
    demo = dict(demo or {})
    narration_text = str(demo.get("narration") or "")
    # ~2.5 words/second of speech when no narration text is supplied.
    narration_words = len(narration_text.split()) or \
        max(1, round(demo_seconds * 2.5))
    demo_lines = demo.get("lines") or split_demo_lines(narration_text)
    product_handling = str(demo.get("product_handling")
                           or "static_on_table")
    b_roll = demo.get("b_roll") or (
        {"seconds": UGC_SCHOOL_RULES["broll_silent_seconds"],
         "silent": True,
         "role": "product close-up / handling cover"}
        if demo.get("complex_action") else
        {"seconds": UGC_SCHOOL_RULES["broll_silent_seconds"],
         "silent": True,
         "role": "product close-up insert"})

    videos = []
    for i, (face, hook, face_id, hook_id) in enumerate(
            zip(faces, hooks, face_ids, hook_ids)):
        voice_ref = (face.get("voice_ref") or face.get("voice")
                     or f"hook-voice:{face_id}")
        lock_ref = (face.get("portrait_lock") or face.get("lock")
                    or f"portrait-lock:{face_id}")
        videos.append({
            "index": i + 1,
            "face_id": face_id,
            "hook_id": hook_id,
            "hook_text": str(hook.get("text") or ""),
            "board": {"shots": [
                {"index": 1, "kind": "hook",
                 "role": "talking-head hook",
                 "face_id": face_id, "hook_id": hook_id,
                 "character_lock": lock_ref,
                 "first_frame_expression": "neutral",
                 "prompt_language": "en",
                 "dialogue": str(hook.get("text") or ""),
                 "seconds": hook_seconds,
                 "duration_seconds": hook_seconds,
                 "backend": backend},
                {"index": 2, "kind": "demo",
                 "role": "shared product demo",
                 "shared": True,
                 "demo_ref": _ugc_id(demo, "demo_id", "id", "name",
                                     fallback="shared-demo"),
                 "narration": narration_text,
                 "narration_voice_ref": voice_ref,
                 "a_roll": {"lines": demo_lines,
                            "line_seconds_max":
                                UGC_SCHOOL_RULES["line_seconds_max"]},
                 "b_roll": dict(b_roll),
                 "product_handling": product_handling,
                 "seconds": demo_seconds,
                 "duration_seconds": demo_seconds,
                 "backend": tts_backend,
                 "edit_backend": "ffmpeg-local"},
            ]},
        })

    items = [{"backend": image_backend,
              "operation": "face portrait locks (定妆)",
              "count": n}]
    for video in videos:
        items.append({"backend": backend,
                      "operation": f"hook clip {video['hook_id']} "
                                   f"({video['face_id']})",
                      "seconds": hook_seconds})
        items.append({"backend": tts_backend,
                      "operation": f"demo narration variant "
                                   f"({video['face_id']})",
                      "count": narration_words, "attempts": 1.0})
    items.append({"backend": "ffmpeg-local",
                  "operation": "shared demo segment (made once, "
                               "amortized over all videos)",
                  "seconds": demo_seconds, "attempts": 1.0})
    cost = BudgetGuard(budget_total_usd).estimate_plan(items)
    per_video = round(cost["total_usd"] / n, 4) if n else 0.0

    return {
        "format": "promptforge.ugc-matrix/1",
        "demo": demo,
        "school_rules": dict(UGC_SCHOOL_RULES),
        "videos": videos,
        "cost": cost,
        "per_video_usd": per_video,
        "attribution": {
            "pairs": dict(zip(face_ids, hook_ids)),
            "rule": "1 face = 1 hook, strictly 1:1 — weekly data "
                    "attributes performance to the face x hook pair",
        },
        "gates": [dict(g) for g in UGC_GATES],
        "publish": {"mode": "inbox", "human_final_check": True,
                    "ai_label": True},
        "cost_notes": [
            "the demo segment is made once; its cost is amortized "
            "across all videos in per_video_usd",
            "portrait-lock image cost is charged once per face and "
            "amortized the same way",
            "practitioner reference (self-reported): ~$0.75 per "
            "finished video on a credits platform",
        ],
    }


def ugc_matrix_to_markdown(matrix: dict) -> str:
    """Render a UGC matrix as a review table: one row per video,
    the hook formula reminder, and the gate list."""
    videos = matrix.get("videos") or []
    per_video = float(matrix.get("per_video_usd") or 0.0)
    cost = matrix.get("cost") or {}
    lines = [
        "# UGC matrix — hook x demo",
        "",
        f"Hook formula: {HOOK_FORMULA['claim']} -> "
        f"{HOOK_FORMULA['bridge']} -> product revealed only in "
        f"the demo. {HOOK_FORMULA['numbers_rule']}.",
        "",
        "| # | face | hook | hook text | per-video cost |",
        "|---|------|------|-----------|----------------|",
    ]
    for video in videos:
        text = str(video.get("hook_text") or "").replace("|", "\\|")
        lines.append(
            f"| {video.get('index')} | {video.get('face_id')} | "
            f"{video.get('hook_id')} | {text} | ${per_video:.4f} |")
    lines += [
        "",
        f"Total estimate: ${float(cost.get('total_usd') or 0.0):.2f} "
        f"for {len(videos)} videos "
        f"(${per_video:.4f} per video; the shared demo is made "
        f"once and amortized).",
        "",
        "Attribution: 1 face = 1 hook, strictly 1:1 — weekly data "
        "attributes performance to the face x hook pair.",
        "",
        "## Gates (no scaling before a visual check at each gate)",
        "",
    ]
    for gate in matrix.get("gates") or []:
        lines.append(f"- **{gate.get('gate')}** "
                     f"({gate.get('stage')}): {gate.get('rule')}")
    publish = matrix.get("publish") or {}
    lines += [
        "",
        f"Publish: mode={publish.get('mode')}, human final check="
        f"{publish.get('human_final_check')}, AI-content label="
        f"{publish.get('ai_label')} — videos land in the platform "
        f"inbox/drafts and a human posts them.",
    ]
    return "\n".join(lines)
