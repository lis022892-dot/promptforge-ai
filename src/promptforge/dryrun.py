"""Compilation dry run — every validator, one verdict, before money moves.

Method note (v1.9): running a fixed battery of checks over a
compiled storyboard/prompt pack and refusing to proceed while any
error-level finding stands follows the compilation-validation
method of LuoJiangYong/muse-video-skill (MIT; method studied, code
written from scratch here). PromptForge already owned the
individual validators — dialect limits, the 18-item lint, the
continuity contracts, the N1-N5 narrative gate, the asset ledger —
but they reported in different shapes and mostly warned. The dry
run orchestrates them into one findings list with one release
semantics: **any error-level finding blocks generation**
(``ok`` is False); warnings are reported but do not block.

Rule groups:

- ``dialect.*``    model limits (dialects.validate_board /
                   validate_prompt_text) — error level: a prompt the
                   model will reject or truncate must not ship.
- ``lint.*``       per-shot 18-item lint; ``strict_lint`` (default)
                   makes <18 an error, otherwise a warning. The
                   missing items are always named.
- ``static.*``     static-word ban (cinematic's static-description
                   regex plus auto's temporalize rewrite table,
                   detection only — the dry run never rewrites).
- ``continuity.*`` core's state/prop/snapshot/asset/dance/grammar
                   contracts.
- ``narrative.*``  narrative_check N1-N5; a blocked verdict is an
                   error.
- ``required.*``   board/shot fields a generation cannot proceed
                   without.
- ``assets.*``     the license ledger, when one is supplied.
- ``subtitle.*``   orphan subtitle mounts, when the board carries
                   a ``subtitles`` list.
- ``motion.*``     the motion-catalog match table, when one is
                   supplied: template exists, one look across the
                   film, required fields carried, every shot
                   covered (motion.validate_motion_match).

Everything is local and deterministic: no network, no API key, and
no mutation — inputs are read, never modified.
"""
from __future__ import annotations

import re

from .assets import validate_assets
from .cinematic import _STATIC_DESC_RE, lint_prompt
from .core import (validate_asset_refs, validate_dance,
                   validate_prop_chain, validate_snapshot_chain,
                   validate_state_chain, validate_storyboard_grammar)
from .dialects import TARGETS, validate_board, validate_prompt_text
from .narrative import narrative_check

LINT_MAX = 18

_REQUIRED_BOARD_FIELDS = ("genre", "platform", "total_seconds", "shots")
_REQUIRED_SHOT_FIELDS = ("visual_prompt", "camera", "start_state",
                         "end_state", "cut_point")

_SHOT_IN_MSG = re.compile(r"\bshot (\d+)\b", re.I)


def _finding(level: str, rule: str, msg: str, *, shot: int | None = None,
             fix: str = "") -> dict:
    return {"level": level, "rule": rule, "shot": shot,
            "msg": msg, "fix": fix}


def _shot_number(shot: dict, position: int) -> int:
    idx = shot.get("index") if isinstance(shot, dict) else None
    return idx if isinstance(idx, int) and not isinstance(idx, bool) \
        else position


def _prompt_text(entry: object) -> str | None:
    """Normalize one prompts entry (str, or dict carrying the text)."""
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict):
        for key in ("text", "prompt", "visual_prompt"):
            value = entry.get(key)
            if isinstance(value, str):
                return value
    return None


def _static_patterns() -> list[tuple[re.Pattern, str]]:
    """Static-word ban patterns with their temporalize fix.

    cinematic's ``_STATIC_DESC_RE`` is the ban list; auto's
    ``_STATIC_REWRITES`` (the temporalize table) supplies the
    replacement wording quoted as the fix. auto is imported lazily:
    it pulls the whole generation stack, and the dry run must stay
    importable from anywhere without a cycle.
    """
    patterns: list[tuple[re.Pattern, str]] = [
        (_STATIC_DESC_RE,
         "give the subject living motion — breath, weight shift, "
         "cloth/hair secondary motion — instead of a frozen pose"),
    ]
    try:
        from .auto import _STATIC_REWRITES
    except Exception:  # pragma: no cover - auto always ships with us
        return patterns
    for pat, replacement in _STATIC_REWRITES:
        patterns.append(
            (pat, f"temporalize it, e.g. {replacement!r}"))
    return patterns


def _check_required(board: dict, findings: list[dict]) -> list[dict]:
    """required.* — fields generation cannot proceed without.
    Returns the shot list (possibly empty) for later groups."""
    for field in _REQUIRED_BOARD_FIELDS:
        value = board.get(field)
        if field == "shots":
            if not isinstance(value, list) or not value:
                findings.append(_finding(
                    "error", "required.board_field",
                    "board field 'shots' is missing or empty — "
                    "there is nothing to generate",
                    fix="add at least one shot to board['shots']"))
            continue
        if field == "total_seconds":
            if not isinstance(value, (int, float)) \
                    or isinstance(value, bool) or value <= 0:
                findings.append(_finding(
                    "error", "required.board_field",
                    f"board field 'total_seconds' must be a number "
                    f"> 0, got {value!r}",
                    fix="set total_seconds to the planned runtime"))
            continue
        if not isinstance(value, str) or not value.strip():
            findings.append(_finding(
                "error", "required.board_field",
                f"board field {field!r} is missing or empty",
                fix=f"set board[{field!r}] before compiling"))
    shots = board.get("shots")
    if not isinstance(shots, list):
        return []
    for pos, shot in enumerate(shots, 1):
        if not isinstance(shot, dict):
            findings.append(_finding(
                "error", "required.shot_field",
                f"shot {pos} is not an object", shot=pos,
                fix="make every entry of board['shots'] a dict"))
            continue
        num = _shot_number(shot, pos)
        for field in _REQUIRED_SHOT_FIELDS:
            value = shot.get(field)
            empty = value is None or value == "" or value == {} \
                or value == []
            if empty:
                findings.append(_finding(
                    "error", "required.shot_field",
                    f"shot {num}: required field {field!r} is "
                    f"missing or empty", shot=num,
                    fix=f"fill shot[{field!r}] — generation reads it "
                        f"verbatim"))
    return [s for s in shots if isinstance(s, dict)]


def _check_dialect(board: dict | None, prompt_texts: list[str],
                   target: str, findings: list[dict]) -> None:
    if target == "none":
        return
    if target not in TARGETS:
        findings.append(_finding(
            "error", "dialect.unknown_target",
            f"unknown model target {target!r}; "
            f"expected one of {TARGETS}",
            fix="pass a known target, or 'none' to skip dialect "
                "checks"))
        return
    if board is not None:
        for msg in validate_board(board, target):
            m = _SHOT_IN_MSG.search(msg)
            findings.append(_finding(
                "error", "dialect.board", msg,
                shot=int(m.group(1)) if m else None,
                fix="bring the board inside the model's documented "
                    "limits, then re-run the dry run"))
    for pos, text in enumerate(prompt_texts, 1):
        for msg in validate_prompt_text(text, target):
            findings.append(_finding(
                "error", "dialect.prompt", msg, shot=pos,
                fix="bring the prompt inside the model's documented "
                    "limits, then re-run the dry run"))


def _check_lint_and_static(texts: list[tuple[int, str]], *,
                           strict_lint: bool,
                           findings: list[dict]) -> int | None:
    """lint.* + static.* over (shot number, prompt text) pairs.
    Returns the minimum lint score, or None when nothing was linted."""
    patterns = _static_patterns()
    lint_min: int | None = None
    for num, text in texts:
        report = lint_prompt(text)
        score = report["score"]
        lint_min = score if lint_min is None else min(lint_min, score)
        if score < LINT_MAX:
            findings.append(_finding(
                "error" if strict_lint else "warning", "lint.score",
                f"shot {num}: lint {score}/{LINT_MAX} — missing: "
                f"{'; '.join(report['missing'])}",
                shot=num,
                fix="add the missing checklist items to the prompt "
                    "(run the lint fix loop or rewrite by hand)"))
        seen: set[str] = set()
        for pat, fix in patterns:
            for m in pat.finditer(text):
                word = m.group(0)
                # A negated mention instructs motion, not stillness:
                # "there is no still frame" must not trip the ban.
                # (A match that itself starts with "no", e.g. "no
                # movement", is a static instruction and still flags.)
                if not word.lower().startswith("no "):
                    prefix = text[max(0, m.start() - 24):m.start()].lower()
                    if re.search(r"\b(no|not|never)\s+(a\s+|an\s+|the\s+)?$",
                                 prefix):
                        continue
                key = word.lower()
                if key in seen:
                    continue
                seen.add(key)
                findings.append(_finding(
                    "error", "static.word",
                    f"shot {num}: static wording {word!r} — static "
                    f"descriptions freeze the subject into a dead "
                    f"frame", shot=num, fix=fix))
    return lint_min


_CONTINUITY_CHECKS = (
    ("continuity.state_chain", validate_state_chain,
     "make each shot's start_state equal the previous shot's "
     "end_state verbatim"),
    ("continuity.prop_chain", validate_prop_chain,
     "change prop state only through an on-screen prop action "
     "inside a shot, never across a cut"),
    ("continuity.snapshot_chain", validate_snapshot_chain,
     "chain SNAP ids shot to shot (shot n ends SNAP-n, shot n+1 "
     "starts there) and name the tail frame"),
    ("continuity.asset_refs", validate_asset_refs,
     "reference every asset the shot names, and only declared "
     "assets"),
    ("continuity.dance", validate_dance,
     "give every dance shot a phrase and land each cut on its "
     "musical accent"),
    ("continuity.grammar", validate_storyboard_grammar,
     "fix the grammar contract (size bands, beauty close-up at "
     "the peak, 30-degree rule, cut placement, pacing)"),
)


def _check_continuity(board: dict, findings: list[dict]) -> None:
    seen: set[str] = set()
    for rule, check, fix in _CONTINUITY_CHECKS:
        for msg in check(board):
            if msg in seen:
                # storyboard_grammar re-runs prop/dance/asset_refs;
                # one finding per distinct violation is enough.
                continue
            seen.add(msg)
            m = _SHOT_IN_MSG.search(msg)
            findings.append(_finding(
                "error", rule, msg,
                shot=int(m.group(1)) if m else None, fix=fix))


def _check_narrative(board: dict, findings: list[dict]) -> object:
    report = narrative_check(board)
    for item in report.get("findings", []):
        level = "error" if item.get("severity") == "error" else "warning"
        findings.append(_finding(
            level, f"narrative.{item.get('rule', 'N?')}",
            item.get("message", ""),
            shot=item.get("shot") if isinstance(item.get("shot"), int)
            else None,
            fix="repair the story spine / beat roles, then re-run "
                "narrative-check"))
    if report.get("blocked") and not any(
            f["level"] == "error" and f["rule"].startswith("narrative.")
            for f in findings):
        findings.append(_finding(
            "error", "narrative.blocked",
            "narrative_check blocked this board — the story does "
            "not hold together yet",
            fix="fix the narrative findings above, then re-run"))
    return report.get("score")


def _check_assets(ledger: dict, findings: list[dict]) -> None:
    report = validate_assets(ledger)
    for issue in report.get("issues", []):
        asset = issue.get("asset") or ""
        msg = f"asset {asset}: {issue['msg']}" if asset else issue["msg"]
        findings.append(_finding(
            "error" if issue.get("level") == "error" else "warning",
            "assets.ledger", msg,
            fix="complete the ledger entry (provider, license, "
                "original_url) before publishing"))


def _check_subtitles(board: dict, shots: list[dict],
                     findings: list[dict]) -> None:
    """subtitle.* — every subtitle must mount on a real shot/panel.
    Boards without a subtitles field skip the group entirely."""
    if "subtitles" not in board:
        return
    subtitles = board.get("subtitles")
    if not isinstance(subtitles, list):
        findings.append(_finding(
            "error", "subtitle.shape",
            f"board['subtitles'] must be a list, got "
            f"{type(subtitles).__name__}",
            fix="make subtitles a list of {panel_id|shot, text} "
                "entries"))
        return
    panel_ids: set[str] = set()
    shot_numbers: set[int] = set()
    for pos, shot in enumerate(shots, 1):
        num = _shot_number(shot, pos)
        shot_numbers.add(num)
        panel_ids.add(str(num))
        panel_ids.add(f"shot-{num}")
        panel = shot.get("panel_id")
        if panel:
            panel_ids.add(str(panel))
    for pos, sub in enumerate(subtitles, 1):
        if not isinstance(sub, dict):
            findings.append(_finding(
                "error", "subtitle.orphan",
                f"subtitle {pos} is not an object and cannot be "
                f"mounted",
                fix="make it a dict with panel_id or shot, plus "
                    "text"))
            continue
        panel = sub.get("panel_id")
        shot_ref = sub.get("shot")
        mounted = (panel is not None and str(panel) in panel_ids) or \
            (isinstance(shot_ref, int)
             and not isinstance(shot_ref, bool)
             and shot_ref in shot_numbers)
        if not mounted:
            findings.append(_finding(
                "error", "subtitle.orphan",
                f"subtitle {pos} mounts on panel_id={panel!r} "
                f"shot={shot_ref!r}, which no shot provides — "
                f"orphan subtitle",
                shot=shot_ref if isinstance(shot_ref, int) else None,
                fix="point panel_id/shot at an existing shot, or "
                    "drop the subtitle"))
        if not str(sub.get("text", "")).strip():
            findings.append(_finding(
                "warning", "subtitle.empty",
                f"subtitle {pos} carries no text",
                fix="fill the subtitle text or drop the entry"))


def _check_motion(board: dict | None, table: object,
                  findings: list[dict]) -> None:
    """motion.* — the catalog match table must be internally
    consistent and cover the board. Imported lazily: motion pulls
    the catalog data, and the dry run stays importable without it
    until a table is actually supplied."""
    from .motion import validate_motion_match
    findings.extend(validate_motion_match(table, board))


def dry_run(board: dict | None = None, prompts: list | None = None,
            target: str = "none", *, strict_lint: bool = True,
            ledger: dict | None = None,
            motion: dict | None = None) -> dict:
    """Run the full pre-generation check battery.

    ``board`` is a storyboard dict (core.make_storyboard shape);
    ``prompts`` is the compiled prompt list (strings, or dicts with
    a text/prompt/visual_prompt field) aligned to shots. When only a
    board is given, its shots' visual_prompts are linted. ``target``
    is a model dialect name (``"none"`` skips dialect checks).
    ``ledger`` is an optional asset-license ledger dict.
    ``motion`` is an optional motion-catalog match table
    (motion.match_motion output); when supplied, the ``motion.*``
    group re-validates it against the board.

    Returns ``{ok, findings, scores, summary}``; ``ok`` is False
    while any error-level finding stands. Inputs are never mutated.
    """
    findings: list[dict] = []
    shots: list[dict] = []
    if board is not None and not isinstance(board, dict):
        findings.append(_finding(
            "error", "required.input",
            f"board must be a dict, got {type(board).__name__}",
            fix="pass a storyboard dict"))
        board = None
    if board is None and not prompts:
        findings.append(_finding(
            "error", "required.input",
            "nothing to check — pass a board, prompts, or both",
            fix="call dry_run(board=...) or dry_run(prompts=[...])"))

    prompt_texts: list[str] = []
    if prompts:
        for pos, entry in enumerate(prompts, 1):
            text = _prompt_text(entry)
            if text is None:
                findings.append(_finding(
                    "error", "required.input",
                    f"prompts[{pos - 1}] carries no prompt text",
                    shot=pos,
                    fix="pass prompt strings, or dicts with a "
                        "text/prompt/visual_prompt field"))
            else:
                prompt_texts.append(text)

    if board is not None:
        shots = _check_required(board, findings)

    _check_dialect(board, prompt_texts, target, findings)

    if prompt_texts:
        texts = [(i + 1, t) for i, t in enumerate(prompt_texts)]
    else:
        texts = [(_shot_number(s, i + 1), s.get("visual_prompt") or "")
                 for i, s in enumerate(shots)
                 if isinstance(s.get("visual_prompt"), str)
                 and s.get("visual_prompt")]
    lint_min = _check_lint_and_static(
        texts, strict_lint=strict_lint, findings=findings)

    narrative_score: object = None
    if board is not None:
        _check_continuity(board, findings)
        narrative_score = _check_narrative(board, findings)
        _check_subtitles(board, shots, findings)
    if ledger is not None:
        _check_assets(ledger, findings)
    if motion is not None:
        _check_motion(board, motion, findings)

    errors = sum(1 for f in findings if f["level"] == "error")
    warnings = sum(1 for f in findings if f["level"] == "warning")
    return {
        "ok": errors == 0,
        "findings": findings,
        "scores": {"lint_min": lint_min, "narrative": narrative_score},
        "summary": {
            "errors": errors,
            "warnings": warnings,
            "target": target,
            "strict_lint": strict_lint,
            "shots_checked": len(shots),
            "prompts_checked": len(texts),
        },
    }


def format_dry_run(report: dict) -> str:
    """Human-readable dry-run verdict: ✗ errors, ⚠ warnings, one
    summary line. Exit-code wiring belongs to the CLI; this is the
    text a human reads before deciding to spend generation money."""
    summary = report.get("summary", {})
    scores = report.get("scores", {})
    lint_min = scores.get("lint_min")
    narrative = scores.get("narrative")
    lines = [
        f"dry run: {'PASS' if report.get('ok') else 'FAIL'} — "
        f"{summary.get('errors', 0)} error(s), "
        f"{summary.get('warnings', 0)} warning(s) "
        f"(target={summary.get('target', 'none')}, "
        f"lint_min={lint_min if lint_min is not None else '-'}/"
        f"{LINT_MAX}, "
        f"narrative={narrative if narrative is not None else '-'})"
    ]
    for f in report.get("findings", []):
        mark = "✗" if f["level"] == "error" else "⚠"
        where = f" shot {f['shot']}" if f.get("shot") is not None else ""
        line = f"  {mark} [{f['rule']}]{where}: {f['msg']}"
        if f.get("fix"):
            line += f"  (fix: {f['fix']})"
        lines.append(line)
    if not report.get("findings"):
        lines.append("  ✓ no findings — clear to generate")
    elif report.get("ok"):
        lines.append("  ✓ no errors — warnings only, clear to "
                     "generate")
    else:
        lines.append("  ✗ blocked — fix the errors above before "
                     "generating")
    return "\n".join(lines)
