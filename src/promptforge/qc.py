"""Post-generation frame QC — check generated clips against the plan.

A storyboard is a contract: every shot starts on a named snapshot
(``SNAP-NN``), ends on the next one, cuts its action at a stated
progress, and keeps the @C01 identity lock. This module turns that
contract into a per-shot frame checklist a human (or a vision
agent) fills in after generation, then scores the filled-in
observations into a pass / reshoot verdict.

Two steps, both offline and deterministic:

1. ``build_qc_checklist(board)`` — one check per contract clause:
   first frame vs start snapshot + start state, last frame vs end
   snapshot + end state + cut point, identity assets present,
   snapshot continuity with the previous shot, guardrails (no
   readable text, hands, aspect), and the voiceover line.
2. ``evaluate_qc(board, observations)`` — observations are a JSON
   object ``{"shots": {"1": {"first_frame": "pass", ...}}}`` (or a
   list of ``{"shot": 1, "checks": {...}}``). Values are
   ``pass`` / ``fail`` / ``na``; unknown shot or check ids are
   rejected, unfilled checks count as ``unchecked`` (never silently
   passed). Any ``fail`` puts the shot on the reshoot list.

The checklist is generated from the board itself, so it cannot
drift from the plan it verifies. Structural problems (broken
state/snapshot chains) are reported before any frame is judged.
"""
from __future__ import annotations

import re

from .core import state_to_text, validate_snapshot_chain, validate_state_chain

CHECK_KINDS = ("first_frame", "last_frame", "identity", "continuity",
               "guardrails", "voiceover", "safe_area", "upscale_plan",
               "process_contact", "fake_tells")

# Four-level review verdict (v1.3; structure after the review
# contract in masonmosen/muse-video-prompt-skill's integration notes,
# MIT, wording our own): guardrails/voiceover failures are fixable in
# post (blur the text, re-record the line, fix subtitle timing);
# identity/frame/continuity failures need the segment regenerated;
# a structurally broken plan is rejected before frames are judged.
# safe_area (subject straying into a declared typography zone) and
# upscale_plan (delivery resolution above the generated source) are
# post-fixable too: reframe/down-shift with backdrop extension, and
# an upscale pass before interpolation (v2.2, Karloeb0 15-repo round:
# milk-wave safe-area lesson + Real-ESRGAN station).
POST_FIXABLE = ("guardrails", "voiceover", "safe_area", "upscale_plan")
# process_contact / fake_tells (v2.4 realism layer): a prop that
# never touches its surface, a result that appears in one touch, a
# hard colour-patch edge or a split-panel opening cannot be graded
# away — the segment regenerates with the process staging fixed.
REGENERATE_CHECKS = ("first_frame", "last_frame", "identity", "continuity",
                     "process_contact", "fake_tells")

# What frame inspection can never verify. Printed on every QC run so
# "no problems found" is never claimed for things nobody checked —
# these stay on the human's final-verification list.
UNVERIFIABLE = [
    "audio quality, loudness and music balance (listen, don't look)",
    "lip-sync accuracy on dialogue shots",
    "motion smoothness between frames (judder, sudden speed changes)",
    "subtle morphing inside fast motion that stills cannot show",
]


_SAFE_AREA_KEYWORDS = ("typography", "title-safe", "title safe",
                       "text overlay", "safe area", "safe-area",
                       "安全区", "排版区", "字幕区")


def _declared_safe_area(board: dict, shot: dict) -> str:
    """The typography safe-area a shot must respect, or '' if none.

    Declared explicitly (shot/board ``safe_area``) or implied by the
    shot's prompt/restrictions mentioning a typography zone. The
    milk-wave production proved generators cannot hold a safe area
    by prompt alone (spray crossed the 26% line in 152/240 frames),
    so the contract is checked on frames and fixed in post.
    """
    for src in (shot.get("safe_area"), board.get("safe_area")):
        if isinstance(src, dict) and src:
            return "; ".join(f"{k}: {v}" for k, v in src.items())
        if isinstance(src, str) and src.strip():
            return src.strip()
    hay = " ".join([str(shot.get("visual_prompt", "")),
                    " ".join(shot.get("restrictions", []) or [])]).lower()
    if any(k in hay for k in _SAFE_AREA_KEYWORDS):
        return "declared in prompt (typography zone)"
    return ""


def _res_height(res: object) -> int:
    if isinstance(res, dict):
        return int(res.get("height", 0) or 0)
    if isinstance(res, str) and "x" in res.lower():
        try:
            return int(res.lower().split("x")[1].strip())
        except (ValueError, IndexError):
            return 0
    return 0


def _upscale_expectation(board: dict, shot: dict) -> tuple[str, str] | None:
    """(source, delivery) when delivery resolution exceeds the source."""
    delivery = shot.get("delivery_resolution") or board.get("delivery_resolution")
    source = shot.get("source_resolution") or board.get("source_resolution")
    if not delivery or not source:
        return None
    if _res_height(delivery) > _res_height(source) > 0:
        return (str(source), str(delivery))
    return None


def build_qc_checklist(board: dict) -> dict:
    shots = board.get("shots", [])
    if not shots:
        raise ValueError("board has no shots")
    asset_labels = {a.get("id"): a.get("label", "") for a in board.get("assets", [])}
    checks: list[dict] = []
    for i, s in enumerate(shots):
        n = s.get("index", i + 1)
        refs = s.get("asset_refs", [])
        ref_text = ", ".join(f"@{r}" + (f" ({asset_labels[r]})" if asset_labels.get(r) else "")
                             for r in refs) or "no locked assets"
        cp = s.get("cut_point", {})
        checks.append({
            "shot": n, "check": "first_frame",
            "snapshot_id": s.get("start_snapshot_id"),
            "instruction": (f"Compare the clip's FIRST frame with snapshot "
                            f"{s.get('start_snapshot_id')}: it must already be "
                            f"mid-action, not a frozen neutral pose. Frame 1 "
                            f"is also the thumbnail every feed shows, so judge "
                            f"it frozen, at thumbnail size: the subject must "
                            f"be unmistakable, the hook already visible (big "
                            f"type, a strong image, or an open conflict), "
                            f"and the frame readable without motion — if it "
                            f"needs movement to make sense, or reads as "
                            f"generic AI gloss, it fails as a thumbnail even "
                            f"when the snapshot matches."),
            "expect": state_to_text(s["start_state"]) if isinstance(s.get("start_state"), dict) else "",
        })
        checks.append({
            "shot": n, "check": "last_frame",
            "snapshot_id": s.get("end_snapshot_id"),
            "instruction": (f"Compare the clip's LAST frame with snapshot "
                            f"{s.get('end_snapshot_id')}: the action "
                            f"({cp.get('action', 'the beat action')}) must be cut at "
                            f"{cp.get('progress_pct', 50)}% — unfinished, momentum "
                            "carrying into the next shot."),
            "expect": state_to_text(s["end_state"]) if isinstance(s.get("end_state"), dict) else "",
        })
        checks.append({
            "shot": n, "check": "identity",
            "snapshot_id": s.get("end_snapshot_id"),
            "instruction": (f"Locked assets present and unchanged: {ref_text}. "
                            "Same face/outfit/palette as the lock; no duplicates, "
                            "no feature averaging."),
            "expect": board.get("consistency_lock", ""),
        })
        if i:
            prev = shots[i - 1]
            checks.append({
                "shot": n, "check": "continuity",
                "snapshot_id": s.get("start_snapshot_id"),
                "instruction": (f"Play shot {prev.get('index', i)}'s last second into "
                                f"this shot's first second: {s.get('start_snapshot_id')} "
                                f"must equal shot {prev.get('index', i)}'s "
                                f"{prev.get('end_snapshot_id')} — same posture, motion "
                                "direction/speed, gaze and breath; only the viewpoint "
                                f"changes ({cp.get('next_viewpoint', 'new viewpoint')})."),
                "expect": (f"resume: {prev.get('cut_point', {}).get('resume_point', '')}"),
            })
        checks.append({
            "shot": n, "check": "guardrails",
            "snapshot_id": s.get("end_snapshot_id"),
            "instruction": ("No readable text or logos anywhere (signs/screens stay "
                            "blurred colour shapes); hands have five fingers and no "
                            f"extra limbs; frame is {board.get('aspect_ratio', 'as planned')}; "
                            "no watermark, no flicker."),
            "expect": ("; ".join(s["restrictions"]) if s.get("restrictions")
                       else s.get("negative_prompt", "")),
        })
        checks.append({
            "shot": n, "check": "voiceover",
            "snapshot_id": None,
            "instruction": ("The spoken/narrated line matches the planned voiceover "
                            "and fits the shot's seconds without rushing."),
            "expect": s.get("voiceover_en", ""),
        })
        safe_zone = _declared_safe_area(board, s)
        if safe_zone:
            checks.append({
                "shot": n, "check": "safe_area",
                "snapshot_id": s.get("end_snapshot_id"),
                "instruction": (f"Typography safe area ({safe_zone}): subject, "
                                "action and spray/particles must stay out of the "
                                "zone in first, mid and last frames. Generators "
                                "do not hold safe areas reliably — a fail is "
                                "fixed in post (reframe/down-shift + backdrop "
                                "extension), not by regenerating blindly."),
                "expect": safe_zone,
            })
        checks.append({
            "shot": n, "check": "process_contact",
            "snapshot_id": None,
            "instruction": ("Real-process contact: extract dense frames "
                            "(>=4 fps) across the action. Every action prop "
                            "must visibly touch its surface — a real contact "
                            "frame exists, the surface state changes after "
                            "contact, and the result builds over repetitions "
                            "instead of appearing complete in one touch. "
                            "Hands must not fidget with the tool; two-sided "
                            "tasks are completed on both sides."),
            "expect": "contact frames + gradual state change",
        })
        checks.append({
            "shot": n, "check": "fake_tells",
            "snapshot_id": None,
            "instruction": ("Fake-tell screen: colour/finish edges feather "
                            "out with no hard patch border and sheen "
                            "continues across the worked area; the set is "
                            "lived-in, not catalogue-perfect; no light "
                            "source beyond the shot's light list; opening "
                            "frame is one single continuous frame (no split "
                            "panels or duplicated figures); the subject's "
                            "two sides are not mirror-identical; contact "
                            "compresses the surface briefly and motion "
                            "settles with breath."),
            "expect": "no hard edges / no extra lights / single frame",
        })
        upscale = _upscale_expectation(board, s)
        if upscale:
            checks.append({
                "shot": n, "check": "upscale_plan",
                "snapshot_id": None,
                "instruction": (f"Delivery {upscale[1]} exceeds generated source "
                                f"{upscale[0]}: run an upscale/restore pass "
                                "(Real-ESRGAN class) BEFORE any frame "
                                "interpolation, then re-check frame-to-frame "
                                "flicker — per-frame upscaling can shimmer."),
                "expect": f"{upscale[0]} -> {upscale[1]}",
            })
    # Frame-extraction commands (text only — PromptForge never runs
    # external tools): first frame, last frame, and the ±1s seam
    # frames around each boundary, per shot clip.
    extraction = []
    for i, s in enumerate(shots):
        n = s.get("index", i + 1)
        secs = float(s.get("seconds", 0) or 0)
        last_at = max(0.0, round(secs - 0.05, 2))
        extraction.append({
            "shot": n,
            "first_frame": f"ffmpeg -y -i shot{n}.mp4 -frames:v 1 shot{n}-first.png",
            "last_frame": (f"ffmpeg -y -ss {last_at} -i shot{n}.mp4 "
                           f"-frames:v 1 shot{n}-last.png"),
            "seam_frames": (f"ffmpeg -y -ss {last_at} -i shot{n}.mp4 "
                            f"-vf fps=2 -frames:v 2 shot{n}-seam-%d.png"),
            # Three midpoint frames ((i+0.5)/3 through the shot):
            # endpoint frames catch seam faults, midpoints catch
            # mid-shot drift that endpoints hide.
            "mid_frames": (f"ffmpeg -y -i shot{n}.mp4 "
                           f"-vf \"fps={3.0 / secs:.3f}\" -frames:v 3 "
                           f"shot{n}-mid-%d.png") if secs else "",
        })
    # v2.5 spec-level warnings (not QC kinds — the 18-item count
    # is unchanged): prop physics body types, spec completeness
    # (anti-placeholder coverage), readings same-source. Physics
    # errors join the structural problems.
    from .realism import lint_prop_physics

    physics = lint_prop_physics(board)
    physics_errors = [f["message"] for f in physics
                      if f["level"] == "error"]
    spec_warnings = ([f for f in physics if f["level"] != "error"]
                     + lint_spec_completeness(board)
                     + lint_readings(board))
    return {
        "format": "promptforge.qc/1",
        "title": board.get("title", ""),
        "structural_problems": (validate_state_chain(board)
                                + validate_snapshot_chain(board)
                                + physics_errors),
        "spec_warnings": spec_warnings,
        "frame_extraction": extraction,
        "checks": checks,
    }


def _normalise_observations(raw: object, valid_shots: set[int]) -> dict[int, dict[str, dict]]:
    obs: dict[int, dict[str, dict]] = {}
    if isinstance(raw, dict) and isinstance(raw.get("shots"), dict):
        items = [(int(k), v) for k, v in raw["shots"].items()]
    elif isinstance(raw, list):
        items = [(int(e["shot"]), e.get("checks", {})) for e in raw
                 if isinstance(e, dict) and "shot" in e]
    elif isinstance(raw, dict):
        items = [(int(k), v) for k, v in raw.items() if str(k).isdigit()]
    else:
        raise ValueError("observations must be {\"shots\": {\"1\": {...}}} or a list")
    for shot_no, per_check in items:
        if shot_no not in valid_shots:
            raise ValueError(f"observations name unknown shot {shot_no}")
        if not isinstance(per_check, dict):
            raise ValueError(f"shot {shot_no}: checks must be an object")
        cleaned: dict[str, dict] = {}
        for name, value in per_check.items():
            if name not in CHECK_KINDS:
                raise ValueError(f"shot {shot_no}: unknown check {name!r} "
                                 f"(expected one of {', '.join(CHECK_KINDS)})")
            # A value may be "fail" or {"verdict": "fail", "note":
            # "what the frame actually shows"} — observation and
            # expectation stay separate fields, never blended.
            note = ""
            if isinstance(value, dict):
                note = str(value.get("note", "")).strip()
                value = value.get("verdict", "")
            verdict = str(value).strip().lower()
            if verdict not in ("pass", "fail", "na"):
                raise ValueError(f"shot {shot_no} check {name}: verdict must be "
                                 f"pass/fail/na, got {value!r}")
            cleaned[name] = {"verdict": verdict, "note": note}
        obs[shot_no] = cleaned
    return obs


def evaluate_qc(board: dict, observations: object) -> dict:
    checklist = build_qc_checklist(board)
    valid_shots = {s.get("index", i + 1) for i, s in enumerate(board["shots"])}
    obs = _normalise_observations(observations, valid_shots)
    results: list[dict] = []
    regenerate: list[int] = []
    post_fix: list[int] = []
    counts = {"pass": 0, "fail": 0, "na": 0, "unchecked": 0}
    for check in checklist["checks"]:
        entry = obs.get(check["shot"], {}).get(check["check"])
        verdict = entry["verdict"] if entry else "unchecked"
        counts[verdict] += 1
        results.append({**check, "verdict": verdict,
                        "note": entry["note"] if entry else ""})
        if verdict == "fail":
            target = post_fix if check["check"] in POST_FIXABLE else regenerate
            if check["shot"] not in target:
                target.append(check["shot"])
    judged = counts["pass"] + counts["fail"]
    if checklist["structural_problems"]:
        verdict = "reject"
    elif regenerate:
        verdict = "regenerate_segment"
    elif counts["unchecked"]:
        verdict = "incomplete"
    elif post_fix:
        verdict = "post_fix"
    else:
        verdict = "ready"
    return {
        **checklist,
        "checks": results,
        "summary": {
            **counts,
            "pass_rate": round(counts["pass"] / judged, 3) if judged else None,
            "reshoot_shots": sorted(regenerate),
            "regenerate_shots": sorted(regenerate),
            "post_fix_shots": sorted(post_fix),
            "verdict": verdict,
        },
    }


def format_qc(report: dict) -> str:
    lines = [f"# Frame QC: {report['title']}", ""]
    if report["structural_problems"]:
        lines.append("## Structural problems (fix the plan before judging frames)")
        lines += [f"- {p}" for p in report["structural_problems"]]
        lines.append("")
    if report.get("frame_extraction"):
        lines.append("## Extract the frames first")
        lines.append("Run these per generated clip (rename shotN.mp4 to your files), "
                     "then judge the checks below against the PNGs:")
        for ex in report["frame_extraction"]:
            lines.append(f"- Shot {ex['shot']}: `{ex['first_frame']}` · `{ex['last_frame']}`")
        lines.append("")
    current = None
    for c in report["checks"]:
        if c["shot"] != current:
            current = c["shot"]
            lines.append(f"## Shot {current}")
        mark = {"pass": "[x]", "fail": "[!]", "na": "[-]"}.get(c.get("verdict", ""), "[ ]")
        snap = f" ({c['snapshot_id']})" if c.get("snapshot_id") else ""
        lines.append(f"- {mark} **{c['check']}**{snap}: {c['instruction']}")
        if c.get("expect"):
            lines.append(f"  - expect: {c['expect']}")
        if c.get("note"):
            lines.append(f"  - observed: {c['note']}")
    summary = report.get("summary")
    if summary:
        lines += ["", "## Verdict", "",
                  f"- pass {summary['pass']} · fail {summary['fail']} · "
                  f"na {summary['na']} · unchecked {summary['unchecked']}",
                  f"- pass rate (judged): {summary['pass_rate']}",
                  f"- regenerate shots: {summary['regenerate_shots'] or 'none'}",
                  f"- post-fix shots: {summary['post_fix_shots'] or 'none'}",
                  f"- verdict: **{summary['verdict']}**"]
    else:
        lines += ["", "Fill each check with pass / fail / na, then re-run with "
                      "--observations to score it."]
    lines += ["", "## Not verified by frame QC — human final check",
              "Frame stills cannot judge these; do not claim the clip is clean "
              "until a person has checked them:"]
    lines += [f"- {u}" for u in UNVERIFIABLE]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Spec-level warnings (v2.5): completeness and readings honesty.
# These are lint warnings, never new QC kinds — the 18-item count
# is unchanged. The coverage rule adapts anatomy's stand-in audit
# (wheresryan22/anatomy, MIT): a stand-in covering under 60% of
# the drawing fails; a spec whose real fields cover under 60%
# of the required set is a placeholder, not a spec. The readings
# rule adapts the same source's single-fact-source discipline:
# a number on screen and the state that drives it must agree.
# ---------------------------------------------------------------------------

SHOT_SPEC_FIELDS = ("visual_prompt", "camera_move", "start_state",
                    "end_state", "cut_point", "motion_design",
                    "start_prop_state", "end_prop_state")
SPEC_COVERAGE_FLOOR = 0.6
_PLACEHOLDER_RE = re.compile(
    r"^\s*(tbd|todo|placeholder|lorem|xxx+|待定|占位|待补|"
    r"same as (above|before)|as before)\s*\.?\s*$", re.I)


def _field_covered(shot: dict, field: str) -> bool:
    value = shot.get(field)
    if field == "camera_move":
        value = value or shot.get("move") or (
            shot.get("move_spec") or {}).get("move")
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip()) and not _PLACEHOLDER_RE.match(value)
    if isinstance(value, dict):
        if not value:
            return False
        return any(not (isinstance(v, str)
                        and _PLACEHOLDER_RE.match(v))
                   for v in value.values())
    return True


def spec_completeness(board: dict) -> dict:
    """Per-shot spec coverage: real (non-placeholder) fields
    over the required set. Returns {shots: [{shot, coverage,
    missing}], coverage: film-level mean}."""
    rows = []
    for i, s in enumerate(board.get("shots", [])):
        if not isinstance(s, dict):
            continue
        missing = [f for f in SHOT_SPEC_FIELDS
                   if not _field_covered(s, f)]
        coverage = 1 - len(missing) / len(SHOT_SPEC_FIELDS)
        rows.append({"shot": s.get("index", i + 1),
                     "coverage": round(coverage, 3),
                     "missing": missing})
    mean = (sum(r["coverage"] for r in rows) / len(rows)
            if rows else 0.0)
    return {"shots": rows, "coverage": round(mean, 3),
            "floor": SPEC_COVERAGE_FLOOR}


def lint_spec_completeness(board: dict) -> list[dict]:
    """Anti-placeholder lint: any shot under 60% real-field
    coverage warns (the stand-in rule)."""
    findings: list[dict] = []
    for row in spec_completeness(board)["shots"]:
        if row["coverage"] < SPEC_COVERAGE_FLOOR:
            findings.append({
                "level": "warning", "rule": "qc.spec-coverage",
                "message": (
                    f"shot {row['shot']}: spec coverage "
                    f"{row['coverage']:.0%} is under the 60% "
                    f"floor — missing/placeholder fields: "
                    f"{', '.join(row['missing'])}; a stand-in "
                    "under 60% is a placeholder, not a spec"),
                "fix": ("fill the missing fields with real "
                        "content (prompt, move, states, cut "
                        "point, motion design, prop states)")})
    return findings


_READING_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(%|°|mm|cm|m|kg|s|fps|x)?")


def lint_readings(board: dict) -> list[dict]:
    """Readings same-source lint: numbers the prompt states
    must match the state that drives them. Checks (a) a shot's
    declared ``readings`` {label: value} against numbers next
    to the label in the visual prompt, and (b) 'cut at N%' in
    the prompt against cut_point.progress_pct."""
    findings: list[dict] = []
    for i, s in enumerate(board.get("shots", [])):
        if not isinstance(s, dict):
            continue
        n = s.get("index", i + 1)
        prompt = str(s.get("visual_prompt", ""))
        readings = s.get("readings")
        if isinstance(readings, dict):
            for label, value in readings.items():
                if not isinstance(value, (int, float)):
                    continue
                m = re.search(
                    re.escape(str(label)) +
                    r"[^0-9]{0,24}?(\d+(?:\.\d+)?)", prompt, re.I)
                if m and abs(float(m.group(1)) - float(value)) > 1e-9:
                    findings.append({
                        "level": "warning",
                        "rule": "qc.reading-mismatch",
                        "message": (
                            f"shot {n}: prompt reads {label}="
                            f"{m.group(1)} but the declared "
                            f"reading is {value:g} — screen "
                            "numbers and state must share one "
                            "source"),
                        "fix": ("make the prompt number and the "
                                "state value the same number, "
                                "from the same field")})
        pct = (s.get("cut_point") or {}).get("progress_pct")
        if isinstance(pct, (int, float)):
            m = re.search(r"cut at\s*(\d+(?:\.\d+)?)\s*%", prompt, re.I)
            if m and abs(float(m.group(1)) - float(pct)) > 1e-9:
                findings.append({
                    "level": "warning",
                    "rule": "qc.reading-mismatch",
                    "message": (
                        f"shot {n}: prompt says cut at "
                        f"{m.group(1)}% but cut_point declares "
                        f"{pct:g}% — one cut, one number"),
                    "fix": "align the prompt's cut percentage "
                           "with cut_point.progress_pct"})
    return findings


def review_sampling_plan(board: dict, max_frames: int = 24,
                         fps: float = 24) -> dict:
    """Frame-sampling plan for semantic (vision) review of a render.

    Our numeric QC (frame-diff, cadence, loudness) catches *that*
    something changed; it cannot judge *what* the frame shows —
    wrong face, melted prop, misread gesture. Semantic review needs
    eyes on frames. This plan picks which frames to extract for a
    vision pass (human or model): every shot contributes its first
    frame, its cut-point frame (33-50% into the movement, where
    match-on-action seams live) and its last frame, deduplicated
    and capped, with extra weight on the beauty close-up. The plan
    is pure data — extraction stays with the timeline station /
    ffmpeg, and verdicts feed back through evaluate_qc
    observations, so semantic review plugs into the existing QC
    contract instead of forking it.

    Cost note: a vision pass over ~24 frames is one contact-sheet
    read; full-video understanding models cost per minute of video
    and still misread gesture direction and voice gender (observed
    in practitioner reports), so frames + targeted questions beat
    "watch the whole video" for seam/identity checks. Highlight
    detection (which seconds to clip) is the one job where
    whole-video understanding earns its cost — see the study note.

    Two picks are mandatory per shot (v2.3, okapi 18-repo round):
    the exact t=0 first frame, because frame 1 is the thumbnail
    every feed shows — an AI-gloss first frame earns no click —
    and a mid-shot still, because viewers pause: a frozen frame
    mid-action is where melted hands, morphing props and
    machine-made texture show (the pause-frame audit).
    """
    shots = board.get("shots", [])
    picks: list[dict] = []
    seen: set[float] = set()
    frame_s = 1.0 / fps if fps > 0 else 1 / 24

    def add(t: float, shot_idx, why: str, mandatory: bool = False) -> None:
        t = round(float(t), 3)
        if t in seen:
            return
        seen.add(t)
        picks.append({"time_s": t, "shot": shot_idx, "why": why,
                      "mandatory": mandatory})

    for pos, s in enumerate(shots):
        start = float(s.get("start", 0.0))
        end = float(s.get("end", start + float(s.get("seconds", 0.0))))
        idx = s.get("index")
        add(start, idx,
            "first frame at t=0 — the thumbnail （首帧缩略图）: subject "
            "unmistakable, hook visible, readable frozen; identity "
            "and framing vs prompt", mandatory=True)
        pct = float((s.get("cut_point") or {}).get("progress_pct", 40)) / 100.0
        add(start + (end - start) * pct, idx,
            "cut-point frame — action phase and seam overlap")
        mid_why = ("mid-shot still — pause-frame audit （暂停帧人作感）: "
                   "frozen mid-action, hands/props/texture must still "
                   "look human-made, no melt or morph")
        if s.get("is_beauty_closeup"):
            mid_why += ("; beauty close-up mid-hold — face quality "
                        "at the peak")
        add(start + (end - start) * 0.5, idx, mid_why)
        add(max(start, end - 0.05), idx, "last frame — end state vs next shot start")
        # v2.5 reversal-frame sampling (anatomy audit discipline,
        # MIT): the frames one frame either side of the cut are
        # where seam state breaks hide — sample cut-1f and
        # cut+1f at every boundary, mandatory under the cap.
        if pos + 1 < len(shots):
            add(max(start, end - frame_s), idx,
                "cut-1f — last frame before the cut: end state "
                "must already match the next shot's opening "
                "state (reversal-frame audit)", mandatory=True)
            add(end + frame_s, shots[pos + 1].get("index"),
                "cut+1f — first frame after the cut: resumed "
                "state, no pose/prop/gaze jump across the seam "
                "(reversal-frame audit)", mandatory=True)
    picks.sort(key=lambda p: p["time_s"])
    if max_frames > 0 and len(picks) > max_frames:
        mandatory = [p for p in picks if p["mandatory"]]
        optional = [p for p in picks if not p["mandatory"]]
        capped = (mandatory + optional)[:max_frames]
        capped.sort(key=lambda p: p["time_s"])
    else:
        capped = picks
    return {
        "frames": capped,
        "fps": fps,
        "total_candidates": len(picks),
        "capped": len(capped) < len(picks),
        "questions": [
            "does the face match the identity lock in every sampled frame?",
            "does each cut-point frame show the action mid-phase (not finished, not unstarted)?",
            "does each last frame match the next shot's first frame state (prop, pose, gaze)?",
            "any melted hands, extra people, readable text or logos?",
            "as a thumbnail, does the t=0 frame name its subject and hook at small size?",
            "paused on each mid-shot still, does the frame still look human-made (hands, props, texture)?",
            "across each cut-1f/cut+1f pair, do pose, prop, gaze and momentum continue without a jump?",
        ],
        "feed_back": "record answers as evaluate_qc observations per shot",
    }


def case_card(board: dict, report: dict, date: str = "") -> str:
    """A dated experiment case card from a QC report.

    Case cards are how one generation's failures become permanent
    assets: prompt points, what the frames actually showed
    (observations, kept separate from expectations), the verdict,
    and a lessons slot whose entries feed back into restrictions
    and lint. Negative cases are kept, not deleted — a corrected
    card is worth more than a clean one. Structure after the case
    library of masonmosen/muse-video-prompt-skill (MIT).
    """
    summary = report.get("summary", {})
    lines = [f"# Case: {board.get('title', 'untitled')}",
             f"- Date: {date or 'YYYY-MM-DD'}",
             f"- Verdict: **{summary.get('verdict', 'incomplete')}** "
             f"(pass {summary.get('pass', 0)} · fail {summary.get('fail', 0)} · "
             f"unchecked {summary.get('unchecked', 0)})",
             f"- Regenerate shots: {summary.get('regenerate_shots') or 'none'} · "
             f"post-fix shots: {summary.get('post_fix_shots') or 'none'}",
             "", "## Prompt points"]
    for s in board.get("shots", []):
        lines.append(f"- Shot {s.get('index')}: {s.get('visual_prompt', '')}")
    lines += ["", "## Deviations (observed vs expected)"]
    fails = [c for c in report.get("checks", []) if c.get("verdict") == "fail"]
    if fails:
        for c in fails:
            lines.append(f"- Shot {c['shot']} {c['check']}: observed "
                         f"\"{c.get('note') or '(no note recorded)'}\" — "
                         f"expected \"{c.get('expect', '')}\"")
    else:
        lines.append("- none recorded")
    lines += ["", "## Lessons (feed back into restrictions / lint)",
              "- ", "",
              "## Not verified — human final check"]
    lines += [f"- {u}" for u in UNVERIFIABLE]
    return "\n".join(lines) + "\n"
