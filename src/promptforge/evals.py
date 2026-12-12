"""Declarative regression evals — promptfoo's lesson, kept zero-dependency.

`lint-prompt` scores one prompt; this module scores *PromptForge
itself*. A suite of cases lives in `evals/cases.json` at the repo root:
each case names a generator (storyboard / cinematic / lint / fix /
dialect), its inputs, and the assertions its output must satisfy
(score ranges, required/forbidden phrases, warning triggers). Running
the suite before and after a change turns "the prompts feel worse"
into a number that can fail CI.

Case format (JSON, one object per case)::

    {"id": "cinematic-epic", "kind": "cinematic",
     "idea": "a swordsman in the rain", "genre": "epic",
     "expect": {"lint_min": 10, "contains": ["Panavision"]}}

Kinds and their inputs:
- ``lint``      — ``prompt``; expect: score_min/score_max,
  missing_contains (lint item names that must be missing).
- ``cinematic`` — ``idea`` (+ genre/duration/aspect/camera);
  expect: lint_min/lint_max, contains/not_contains on the prompt.
- ``storyboard``— ``idea`` (+ seconds/shots/platform, ``format``
  md|srt|csv for the rendered text); expect: genre, aspect, shots,
  contains/not_contains on the rendered output.
- ``fix``       — ``prompt``; expect: before_max, after_min, lift_min,
  aspect.
- ``dialect``   — ``target``, ``text`` (+ duration/aspect);
  expect: warns (bool), warn_contains, warn_count_min.
- ``batch``     — ``items`` (project items, run through batch mode
  into a temp dir); expect: ok, failed, cinematic_lint_min.
- ``qc``        — ``idea`` (+ seconds/shots/platform, optional
  ``observations``); expect: verdict, reshoot_shots, contains on
  the rendered checklist.
- ``subtitles`` — ``transcript`` (inline WhisperX/Whisper JSON
  object, + regroup options); expect: cues (count), texts
  (exact cue texts), source.
- ``shotcard``  — ``idea`` (+ genre/defects/character/action/
  dialogue/aspect); expect: contains/not_contains on the card
  text, order (needles whose first occurrences must appear in
  the given sequence — lights before defects), genre.
- ``auto``      — ``idea`` (+ model/seconds/aspect/genre); expect:
  genre, shots, lint_min_all (every shot at or above), grade_kelvin,
  files_min, contains/not_contains across the package text files.
- ``narrative`` — ``idea`` (+ seconds/shots/genre/segment) builds a
  board, or ``board`` (inline storyboard object) checks it directly;
  expect: score_min/score_max, blocked, verdict, shape,
  error_rules_contains (rules that must carry an Error finding).
- ``dryrun``    — ``idea`` (+ seconds/shots/platform) builds a board,
  or ``board`` (inline storyboard object) checks it directly;
  ``prompts`` (explicit list) or ``prompts_from: "cinematic"``
  supplies compiled prompts; ``target``/``strict`` pass through.
  expect: ok, lint_min, narrative_min, errors_min,
  error_rules_contains (rule prefixes that must carry an error).
- ``case_ref``  — ``idea`` + ``reference`` (casebook id or free
  text), built via ``via`` storyboard (default) / cinematic /
  shotcard; expect: case_id (the resolved reference_case id),
  contains/not_contains on the output (technique words prove the
  injection landed).

Everything runs locally and deterministically: no network, no API key.
"""
from __future__ import annotations

import json
from pathlib import Path

_PACKAGED_CASES = Path(__file__).parent / "data" / "evals" / "cases.json"


def resolve_cases_path(explicit: str | Path | None = None) -> Path:
    """Where the eval cases come from.

    An explicit ``--file`` wins; otherwise a repo checkout's
    ``evals/cases.json`` (so contributors can edit cases in place);
    otherwise the copy shipped inside the installed package, so
    ``promptforge eval`` works right after ``pip install`` from any
    working directory. A sync test keeps the two copies identical.
    """
    if explicit:
        return Path(explicit)
    repo_copy = Path("evals/cases.json")
    if repo_copy.is_file():
        return repo_copy
    return _PACKAGED_CASES


def load_cases(path: str | Path) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = data["cases"] if isinstance(data, dict) else data
    if not isinstance(cases, list) or not cases:
        raise ValueError(f"{path}: no cases found")
    return cases


def _check_text(failures: list[str], text: str, expect: dict) -> None:
    for needle in expect.get("contains", []):
        if needle not in text:
            failures.append(f"output does not contain {needle!r}")
    for needle in expect.get("not_contains", []):
        if needle in text:
            failures.append(f"output must not contain {needle!r}")


def _run_case(case: dict) -> list[str]:
    kind = case.get("kind")
    expect = case.get("expect", {})
    failures: list[str] = []

    if kind == "lint":
        from .cinematic import lint_prompt

        r = lint_prompt(case["prompt"])
        if "score_min" in expect and r["score"] < expect["score_min"]:
            failures.append(f"lint score {r['score']} < expected min {expect['score_min']}")
        if "score_max" in expect and r["score"] > expect["score_max"]:
            failures.append(f"lint score {r['score']} > expected max {expect['score_max']}")
        for name in expect.get("missing_contains", []):
            if name not in r["missing"]:
                failures.append(f"expected lint item {name!r} to be missing, it passed")
        warnings = r.get("warnings", [])
        if "warnings_min" in expect and len(warnings) < expect["warnings_min"]:
            failures.append(f"lint warnings {len(warnings)} < expected min {expect['warnings_min']}")
        if "warnings_max" in expect and len(warnings) > expect["warnings_max"]:
            failures.append(f"lint warnings {len(warnings)} > expected max {expect['warnings_max']}")
        for rule in expect.get("warning_rules_contains", []):
            if rule not in [w.get("rule") for w in warnings]:
                failures.append(f"expected lint warning rule {rule!r}, got {[w.get('rule') for w in warnings]}")

    elif kind == "cinematic":
        from .cinematic import build_cinematic_prompt, lint_prompt

        out = build_cinematic_prompt(
            case["idea"], genre=case.get("genre", "epic"),
            duration=case.get("duration", 10), aspect=case.get("aspect", "16:9"),
            camera=case.get("camera", "imax"), character=case.get("character"),
            prop=case.get("prop"), prop_fixed=case.get("prop_fixed", False),
            force_sequence=case.get("force_sequence", "ground"),
            force_sequence_text=case.get("force_sequence_text", ""),
            dance_style=case.get("dance_style"), tempo=case.get("tempo"))
        r = lint_prompt(out)
        if "lint_min" in expect and r["score"] < expect["lint_min"]:
            failures.append(f"cinematic lint {r['score']} < expected min {expect['lint_min']}")
        if "lint_max" in expect and r["score"] > expect["lint_max"]:
            failures.append(f"cinematic lint {r['score']} > expected max {expect['lint_max']}")
        _check_text(failures, out, expect)

    elif kind == "storyboard":
        from .core import make_storyboard, to_markdown
        from .exporters import to_csv, to_srt

        board = make_storyboard(case["idea"], case.get("seconds", 25),
                                case.get("shots", 5), case.get("platform", "short"),
                                character=case.get("character"),
                                prop=case.get("prop"),
                                prop_fixed=case.get("prop_fixed", False),
                                force_sequence=case.get("force_sequence", "ground"),
                                force_sequence_text=case.get("force_sequence_text", ""),
                                dance_style=case.get("dance_style"),
                                tempo=case.get("tempo"))
        if expect.get("grammar_clean") and board["grammar"]["problems"]:
            failures.append(f"grammar problems: {board['grammar']['problems']}")
        fmt = case.get("format", "md")
        text = {"md": to_markdown(board), "srt": to_srt(board),
                "csv": to_csv(board)}.get(fmt)
        if text is None:
            failures.append(f"unknown storyboard format {fmt!r}")
            text = ""
        if "genre" in expect and board["genre"] != expect["genre"]:
            failures.append(f"genre {board['genre']!r} != expected {expect['genre']!r}")
        if "aspect" in expect and board["aspect_ratio"] != expect["aspect"]:
            failures.append(f"aspect {board['aspect_ratio']!r} != expected {expect['aspect']!r}")
        if "shots" in expect and len(board["shots"]) != expect["shots"]:
            failures.append(f"{len(board['shots'])} shots != expected {expect['shots']}")
        _check_text(failures, text, expect)

    elif kind == "fix":
        from .fixprompt import fix_prompt

        r = fix_prompt(case["prompt"], genre=case.get("genre"),
                       duration=case.get("duration", 10), camera=case.get("camera", "imax"))
        before, after = r["before"]["score"], r["after"]["score"]
        if "before_max" in expect and before > expect["before_max"]:
            failures.append(f"fix before-score {before} > expected max {expect['before_max']}")
        if "after_min" in expect and after < expect["after_min"]:
            failures.append(f"fix after-score {after} < expected min {expect['after_min']}")
        if "lift_min" in expect and after - before < expect["lift_min"]:
            failures.append(f"fix lift {after - before} < expected min {expect['lift_min']}")
        if "aspect" in expect and r["aspect"] != expect["aspect"]:
            failures.append(f"fix aspect {r['aspect']!r} != expected {expect['aspect']!r}")
        _check_text(failures, r["fixed"], expect)

    elif kind == "dialect":
        from .dialects import validate_prompt_text

        warnings = validate_prompt_text(case.get("text", ""), case["target"],
                                        duration=case.get("duration"),
                                        aspect=case.get("aspect"))
        joined = "\n".join(warnings)
        if "warns" in expect and bool(warnings) != bool(expect["warns"]):
            failures.append(f"expected warns={expect['warns']}, got {len(warnings)} warning(s)")
        if "warn_count_min" in expect and len(warnings) < expect["warn_count_min"]:
            failures.append(f"{len(warnings)} warning(s) < expected min {expect['warn_count_min']}")
        if "warn_contains" in expect and expect["warn_contains"] not in joined:
            failures.append(f"warnings do not contain {expect['warn_contains']!r}: {joined!r}")

    elif kind == "batch":
        import tempfile

        from .batch import run_batch

        with tempfile.TemporaryDirectory() as tmp:
            summary = run_batch({"title": case.get("title", "eval batch"),
                                 "items": case["items"]}, tmp,
                                cinematic=case.get("cinematic", False))
            if "ok" in expect and summary["ok"] != expect["ok"]:
                failures.append(f"batch ok {summary['ok']} != expected {expect['ok']}")
            if "failed" in expect and summary["failed"] != expect["failed"]:
                failures.append(f"batch failed {summary['failed']} != expected {expect['failed']}")
            if "cinematic_lint_min" in expect:
                for entry in summary["items"]:
                    if entry["ok"] and entry.get("cinematic_lint", 0) < expect["cinematic_lint_min"]:
                        failures.append(
                            f"batch item {entry['slug']} cinematic lint "
                            f"{entry.get('cinematic_lint')} < expected min {expect['cinematic_lint_min']}")

    elif kind == "qc":
        from .core import make_storyboard
        from .qc import build_qc_checklist, evaluate_qc, format_qc

        board = make_storyboard(case["idea"], case.get("seconds", 25),
                                case.get("shots", 5), case.get("platform", "short"))
        if "observations" in case:
            report = evaluate_qc(board, case["observations"])
            summary = report["summary"]
            if "verdict" in expect and summary["verdict"] != expect["verdict"]:
                failures.append(f"qc verdict {summary['verdict']!r} != expected {expect['verdict']!r}")
            if "reshoot_shots" in expect and summary["reshoot_shots"] != expect["reshoot_shots"]:
                failures.append(f"reshoot shots {summary['reshoot_shots']} != expected {expect['reshoot_shots']}")
        else:
            report = build_qc_checklist(board)
            if report["structural_problems"]:
                failures.append(f"structural problems: {report['structural_problems']}")
        _check_text(failures, format_qc(report), expect)

    elif kind == "subtitles":
        from .transcript import parse_transcript_json, regroup_cues

        transcript = parse_transcript_json(json.dumps(case["transcript"]))
        cues = regroup_cues(transcript.words,
                            max_chars=case.get("max_chars", 42),
                            max_seconds=case.get("max_seconds", 7.0),
                            gap=case.get("gap", 0.6),
                            max_cps=case.get("max_cps", 20.0))
        if "source" in expect and transcript.source != expect["source"]:
            failures.append(f"source {transcript.source!r} != expected {expect['source']!r}")
        if "cues" in expect and len(cues) != expect["cues"]:
            failures.append(f"{len(cues)} cues != expected {expect['cues']}")
        if "texts" in expect and [c.text for c in cues] != expect["texts"]:
            failures.append(f"cue texts {[c.text for c in cues]} != expected {expect['texts']}")

    elif kind == "shotcard":
        from .shotcard import build_shot_card, shot_card_to_text

        card = build_shot_card(case["idea"], genre=case.get("genre", "epic"),
                               character=case.get("character"),
                               defects=case.get("defects"),
                               action=case.get("action"),
                               dialogue=case.get("dialogue"),
                               aspect=case.get("aspect", "16:9"))
        if "genre" in expect and card["genre"] != expect["genre"]:
            failures.append(f"genre {card['genre']!r} != expected {expect['genre']!r}")
        text = shot_card_to_text(card)
        _check_text(failures, text, expect)
        positions = []
        for needle in expect.get("order", []):
            pos = text.find(needle)
            if pos < 0:
                failures.append(f"order needle {needle!r} not in output")
            positions.append(pos)
        if positions != sorted(positions):
            failures.append(f"sections out of order: {expect.get('order')}")

    elif kind == "auto":
        from .auto import build_auto_package

        result = build_auto_package(
            case["idea"], model=case.get("model", "generic"),
            seconds=case.get("seconds", 30), aspect=case.get("aspect", "16:9"),
            genre=case.get("genre"), style=case.get("style", "live"),
            write=False, character=case.get("character"),
            prop=case.get("prop"), prop_fixed=case.get("prop_fixed", False),
            force_sequence=case.get("force_sequence", "ground"),
            force_sequence_text=case.get("force_sequence_text", ""),
            dance_style=case.get("dance_style"), tempo=case.get("tempo"))
        manifest = result["manifest"]
        if "genre" in expect and manifest["genre"] != expect["genre"]:
            failures.append(f"auto genre {manifest['genre']!r} != expected {expect['genre']!r}")
        if "shots" in expect and manifest["shots"] != expect["shots"]:
            failures.append(f"auto shots {manifest['shots']} != expected {expect['shots']}")
        if "lint_min_all" in expect:
            for r in manifest["shot_reports"]:
                if r["lint_score"] < expect["lint_min_all"]:
                    failures.append(
                        f"auto shot {r['shot']} lint {r['lint_score']} < expected min {expect['lint_min_all']}")
        if "grade_kelvin" in expect and manifest["grade"]["white_balance_kelvin"] != expect["grade_kelvin"]:
            failures.append(
                f"auto grade {manifest['grade']['white_balance_kelvin']}K != expected {expect['grade_kelvin']}K")
        if "vividness_min_all" in expect:
            for r in manifest["shot_reports"]:
                if r["vividness_score"] < expect["vividness_min_all"]:
                    failures.append(
                        f"auto shot {r['shot']} vividness {r['vividness_score']} < expected min {expect['vividness_min_all']}")
        if "realism_min_all" in expect:
            for r in manifest["shot_reports"]:
                if r["realism_score"] < expect["realism_min_all"]:
                    failures.append(
                        f"auto shot {r['shot']} realism {r['realism_score']} < expected min {expect['realism_min_all']}")
        if "closeup_shot" in expect and manifest["closeup_shot"] != expect["closeup_shot"]:
            failures.append(f"auto closeup shot {manifest['closeup_shot']} != expected {expect['closeup_shot']}")
        if "files_min" in expect and len(result["files"]) < expect["files_min"]:
            failures.append(f"auto files {len(result['files'])} < expected min {expect['files_min']}")
        joined = "\n".join(result["files"][rel] for rel in sorted(result["files"])
                           if rel.endswith((".txt", ".md", ".json")))
        _check_text(failures, joined, expect)

    elif kind == "narrative":
        from .core import make_storyboard
        from .narrative import narrative_check

        if case.get("board") is not None:
            board = case["board"]
        else:
            board = make_storyboard(
                case["idea"], case.get("seconds", 25),
                case.get("shots", 5), case.get("platform", "short"),
                genre=case.get("genre"),
                narrative_segment=case.get("segment", "full"))
        r = narrative_check(board)
        if "score_min" in expect and (r["score"] is None or r["score"] < expect["score_min"]):
            failures.append(f"narrative score {r['score']} < expected min {expect['score_min']}")
        if "score_max" in expect and (r["score"] is None or r["score"] > expect["score_max"]):
            failures.append(f"narrative score {r['score']} > expected max {expect['score_max']}")
        if "blocked" in expect and r["blocked"] != expect["blocked"]:
            failures.append(f"narrative blocked {r['blocked']} != expected {expect['blocked']}")
        if "verdict" in expect and r["verdict"] != expect["verdict"]:
            failures.append(f"narrative verdict {r['verdict']!r} != expected {expect['verdict']!r}")
        if "shape" in expect and r.get("shape") != expect["shape"]:
            failures.append(f"narrative shape {r.get('shape')!r} != expected {expect['shape']!r}")
        error_rules = {f["rule"] for f in r["findings"] if f["severity"] == "error"}
        for rule in expect.get("error_rules_contains", []):
            if rule not in error_rules:
                failures.append(f"expected narrative rule {rule} to carry an Error, errors: {sorted(error_rules)}")

    elif kind == "dryrun":
        from .core import make_storyboard
        from .dryrun import dry_run

        if case.get("board") is not None:
            board = case["board"]
        else:
            board = make_storyboard(case["idea"], case.get("seconds", 25),
                                    case.get("shots", 5),
                                    case.get("platform", "short"))
        prompts = case.get("prompts")
        if case.get("prompts_from") == "cinematic":
            from .cinematic import build_cinematic_prompt

            prompts = [build_cinematic_prompt(
                case["idea"], genre=case.get("genre", board["genre"]),
                duration=case.get("duration", 5))
                for _ in board["shots"]]
        r = dry_run(board, prompts=prompts,
                    target=case.get("target", "none"),
                    strict_lint=case.get("strict", True))
        if "ok" in expect and r["ok"] != expect["ok"]:
            failures.append(f"dryrun ok {r['ok']} != expected {expect['ok']}: "
                            f"{[f['rule'] for f in r['findings'] if f['level'] == 'error']}")
        if "lint_min" in expect and (r["scores"]["lint_min"] is None
                                     or r["scores"]["lint_min"] < expect["lint_min"]):
            failures.append(f"dryrun lint_min {r['scores']['lint_min']} < expected min {expect['lint_min']}")
        if "narrative_min" in expect and (r["scores"]["narrative"] is None
                                          or r["scores"]["narrative"] < expect["narrative_min"]):
            failures.append(f"dryrun narrative {r['scores']['narrative']} < expected min {expect['narrative_min']}")
        if "errors_min" in expect and r["summary"]["errors"] < expect["errors_min"]:
            failures.append(f"dryrun errors {r['summary']['errors']} < expected min {expect['errors_min']}")
        error_rules = [f["rule"] for f in r["findings"] if f["level"] == "error"]
        for prefix in expect.get("error_rules_contains", []):
            if not any(rule.startswith(prefix) for rule in error_rules):
                failures.append(f"expected dryrun rule prefix {prefix!r} to carry an error, errors: {error_rules}")

    elif kind == "case_ref":
        via = case.get("via", "storyboard")
        resolved_id = None
        if via == "cinematic":
            from .cinematic import build_cinematic_json, build_cinematic_prompt

            text = build_cinematic_prompt(
                case["idea"], genre=case.get("genre", "epic"),
                duration=case.get("duration", 10),
                reference=case["reference"])
            obj = build_cinematic_json(
                case["idea"], genre=case.get("genre", "epic"),
                duration=case.get("duration", 10),
                reference=case["reference"])
            resolved_id = (obj.get("reference_case") or {}).get("id")
        elif via == "shotcard":
            from .shotcard import build_shot_card, shot_card_to_text

            card = build_shot_card(case["idea"],
                                   genre=case.get("genre", "epic"),
                                   reference=case["reference"])
            text = shot_card_to_text(card)
            resolved_id = (card.get("reference_case") or {}).get("id")
        else:
            from .core import make_storyboard

            board = make_storyboard(case["idea"], case.get("seconds", 25),
                                    case.get("shots", 5),
                                    case.get("platform", "short"),
                                    reference=case["reference"])
            text = json.dumps(board, ensure_ascii=False)
            resolved_id = (board.get("reference_case") or {}).get("id")
        if "case_id" in expect and resolved_id != expect["case_id"]:
            failures.append(f"reference resolved to {resolved_id!r} != expected {expect['case_id']!r}")
        _check_text(failures, text, expect)

    elif kind == "motion":
        from .core import make_storyboard
        from .motion import match_motion, validate_motion_match

        if case.get("board") is not None:
            board = case["board"]
        else:
            board = make_storyboard(case["idea"], case.get("seconds", 25),
                                    case.get("shots", 5),
                                    case.get("platform", "short"),
                                    genre=case.get("genre"))
        table = match_motion(board, look=case.get("look"))
        if "look" in expect and table["look"] != expect["look"]:
            failures.append(f"motion look {table['look']!r} != expected {expect['look']!r}")
        if "fallbacks_max" in expect and \
                table["summary"]["fallbacks"] > expect["fallbacks_max"]:
            failures.append(f"motion fallbacks {table['summary']['fallbacks']} > expected max {expect['fallbacks_max']}")
        if "fallbacks_min" in expect and \
                table["summary"]["fallbacks"] < expect["fallbacks_min"]:
            failures.append(f"motion fallbacks {table['summary']['fallbacks']} < expected min {expect['fallbacks_min']}")
        for category in expect.get("categories_include", []):
            if category not in table["summary"]["categories_used"]:
                failures.append(f"motion categories {table['summary']['categories_used']} missing {category!r}")
        if expect.get("first_category") and \
                table["matches"][0]["category"] != expect["first_category"]:
            failures.append(f"motion first category {table['matches'][0]['category']!r} != expected {expect['first_category']!r}")
        if expect.get("last_category") and \
                table["matches"][-1]["category"] != expect["last_category"]:
            failures.append(f"motion last category {table['matches'][-1]['category']!r} != expected {expect['last_category']!r}")
        if expect.get("valid", True):
            findings = validate_motion_match(table, board)
            errors = [f for f in findings if f["level"] == "error"]
            if errors:
                failures.append(f"motion table invalid: {[f['rule'] for f in errors]}")

    elif kind == "motion_design":
        from .core import make_storyboard
        from .motion import (apply_personality, emotion_motion,
                             lint_motion, shot_motion_spec)

        if case.get("emotion"):
            mapped = emotion_motion(case["emotion"])
            if "easing" in expect and mapped["easing"] != expect["easing"]:
                failures.append(f"emotion easing {mapped['easing']!r} != expected {expect['easing']!r}")
            if "duration_ms" in expect and list(mapped["duration_ms"]) != expect["duration_ms"]:
                failures.append(f"emotion duration {mapped['duration_ms']} != expected {expect['duration_ms']}")
        if case.get("spec") is not None:
            findings = lint_motion(case["spec"])
            rules = [f["rule"] for f in findings]
            for rule in expect.get("lint_rules_contains", []):
                if rule not in rules:
                    failures.append(f"expected lint rule {rule!r}, got {rules}")
            if expect.get("lint_clean") and findings:
                failures.append(f"expected clean lint, got {rules}")
        if case.get("generated_spec"):
            gen = case["generated_spec"]
            findings = lint_motion(shot_motion_spec(
                gen["personality"], gen.get("beat", "")))
            if findings:
                failures.append(f"generated spec not lint-clean: {[f['rule'] for f in findings]}")
        if case.get("idea") or case.get("board") is not None:
            board = case.get("board") or make_storyboard(
                case["idea"], case.get("seconds", 25),
                case.get("shots", 5), case.get("platform", "short"),
                genre=case.get("genre"))
            if case.get("apply"):
                board = apply_personality(board, case.get("personality"))
            mp = board.get("motion_personality") or {}
            if "personality" in expect and mp.get("name") != expect["personality"]:
                failures.append(f"motion personality {mp.get('name')!r} != expected {expect['personality']!r}")
            joined = "\n".join(str(s.get("visual_prompt", ""))
                               for s in board.get("shots") or [])
            _check_text(failures, joined, expect)
            if expect.get("specs_lint_clean"):
                for shot in board.get("shots") or []:
                    spec = shot.get("motion_design")
                    if not isinstance(spec, dict):
                        failures.append(f"shot {shot.get('index')} carries no motion_design spec")
                        continue
                    bad = lint_motion(spec)
                    if bad:
                        failures.append(f"shot {shot.get('index')} spec not lint-clean: {[f['rule'] for f in bad]}")

    elif kind == "realism":
        from .realism import process_chain, realism_block, realism_score

        idea = case.get("idea", "")
        chain = process_chain(idea)
        if "pack" in expect and chain["pack"] != expect["pack"]:
            failures.append(f"realism pack {chain['pack']!r} != expected {expect['pack']!r}")
        block = realism_block(idea, case.get("style", "live"),
                              compact=bool(case.get("compact")))
        _check_text(failures, block, expect)
        if case.get("prompt") is not None:
            report = realism_score(case["prompt"], idea)
            if "score_min" in expect and report["score"] < expect["score_min"]:
                failures.append(f"realism score {report['score']} < expected min {expect['score_min']}")
            if "score_max" in expect and report["score"] > expect["score_max"]:
                failures.append(f"realism score {report['score']} > expected max {expect['score_max']}")
            for name in expect.get("misses_contains", []):
                if name not in report["misses"]:
                    failures.append(f"realism misses {report['misses']} missing {name!r}")
            for name in expect.get("hits_contains", []):
                if name not in report["hits"]:
                    failures.append(f"realism hits {report['hits']} missing {name!r}")

    elif kind == "v25":
        # v2.5 layer: parametric camera, frame timeline, physics
        # vocabulary, technique cards, Lottie export. Sub-checks
        # are driven by the case's "check" block; expect carries
        # rules_contains / clean / value expectations.
        check = case.get("check", {})

        def _rules(findings):
            return [f.get("rule") for f in findings]

        def _expect_rules(findings):
            if expect.get("clean") and findings:
                failures.append(
                    f"v25 {case.get('id')}: expected clean, got "
                    f"{_rules(findings)}")
            for rule in expect.get("rules_contains", []):
                if rule not in _rules(findings):
                    failures.append(
                        f"v25 {case.get('id')}: expected rule "
                        f"{rule!r}, got {_rules(findings)}")

        if "camera" in check:
            from .cameramoves import lint_camera
            _expect_rules(lint_camera(check["camera"]))
        if "beat_windows" in check:
            from .timeline import validate_beat_windows
            _expect_rules(validate_beat_windows(
                check["beat_windows"], check["shot_frames"]))
        if "interpolate" in check:
            from .timeline import evaluate_interpolate
            value = evaluate_interpolate(
                check["interpolate"], check["at"])
            if abs(value - expect["value"]) > expect.get("tol", 1e-6):
                failures.append(
                    f"v25 interpolate: got {value}, expected "
                    f"{expect['value']}")
        if "spring" in check:
            from .motion import lint_motion
            spec = {"spring": check["spring"]}
            if "shot_seconds" in check:
                spec["shot_seconds"] = check["shot_seconds"]
            _expect_rules(lint_motion(spec))
        if "stagger" in check:
            from .motion import lint_motion
            _expect_rules(lint_motion({"stagger": check["stagger"]}))
        if "physics_board" in check:
            from .realism import lint_prop_physics
            _expect_rules(lint_prop_physics(check["physics_board"]))
        if "lottie_demo" in check or "lottie_spec" in check:
            from .lottie import build_lottie, demo_lottie, validate_lottie
            doc = (demo_lottie(check["lottie_demo"])
                   if "lottie_demo" in check
                   else build_lottie(check["lottie_spec"]))
            _expect_rules(validate_lottie(doc))
            if len(doc["layers"]) < expect.get("min_layers", 1):
                failures.append(
                    f"v25 lottie: {len(doc['layers'])} layers < "
                    f"expected {expect.get('min_layers', 1)}")
        if "reveal_seconds" in check:
            from .techniques import product_reveal_plan
            plan = product_reveal_plan(check["reveal_seconds"])
            _expect_rules(plan["findings"])
            whip = [b for b in plan["beats"]
                    if b["name"] == "whip-to-macro"]
            if not whip or abs(whip[0]["seconds"] - 0.24) > 0.01:
                failures.append(
                    "v25 reveal: whip beat must stay ~0.24s")
        if "reveal_lint" in check:
            from .techniques import lint_product_reveal
            _expect_rules(lint_product_reveal(check["reveal_lint"]))
        if "exploded" in check:
            from .techniques import exploded_spec, lint_exploded
            spec = exploded_spec(check["exploded"]["parts"],
                                 check["exploded"].get("apart", 0.6))
            _expect_rules(lint_exploded(spec))
            if "order_first" in expect and \
                    spec["order"][0] != expect["order_first"]:
                failures.append(
                    f"v25 exploded: first part "
                    f"{spec['order'][0]!r} != "
                    f"{expect['order_first']!r}")

    elif kind == "shotspec":
        # v2.6 layer: single-shot spec. check carries the
        # shot_spec arguments; expect asserts trajectory,
        # coverage, segment band, beat alignment and the
        # element-derived negatives.
        from .shotspec import shot_spec, validate_shot_spec
        check = case.get("check", {})
        spec = shot_spec(
            check.get("idea", ""), float(check.get("seconds", 8)),
            camera_path=check.get("trajectory"),
            bpm=check.get("bpm"),
            elements=check.get("elements"))
        if expect.get("trajectory") and \
                spec["trajectory"] != expect["trajectory"]:
            failures.append(
                f"shotspec {case.get('id')}: trajectory "
                f"{spec['trajectory']!r} != "
                f"{expect['trajectory']!r}")
        if len(spec["segments"]) < expect.get("min_segments", 1):
            failures.append(
                f"shotspec {case.get('id')}: "
                f"{len(spec['segments'])} segments < "
                f"{expect.get('min_segments', 1)}")
        neg_text = "; ".join(spec["negatives"])
        for phrase in expect.get("negatives_contains", []):
            if phrase not in neg_text:
                failures.append(
                    f"shotspec {case.get('id')}: negatives "
                    f"missing {phrase!r}")
        for phrase in expect.get("negatives_absent", []):
            if phrase in neg_text:
                failures.append(
                    f"shotspec {case.get('id')}: negatives "
                    f"must not contain {phrase!r}")
        findings = validate_shot_spec(spec)
        if expect.get("clean") and findings:
            failures.append(
                f"shotspec {case.get('id')}: expected clean, "
                f"got {[f['rule'] for f in findings]}")
        if expect.get("beat_interval") is not None:
            got = spec["beat_map"]["interval_s"]
            if abs(got - expect["beat_interval"]) > 0.001:
                failures.append(
                    f"shotspec {case.get('id')}: beat interval "
                    f"{got} != {expect['beat_interval']}")

    else:
        failures.append(f"unknown case kind {kind!r}")
    return failures


def run_suite(cases: list[dict]) -> dict:
    results = []
    for case in cases:
        try:
            failures = _run_case(case)
        except Exception as exc:  # a crashing generator is a failed case, not a crashed suite
            failures = [f"error: {type(exc).__name__}: {exc}"]
        results.append({"id": case.get("id", "<unnamed>"), "kind": case.get("kind"),
                        "ok": not failures, "failures": failures})
    passed = sum(1 for r in results if r["ok"])
    return {"total": len(results), "passed": passed,
            "failed": len(results) - passed, "results": results}


def format_report(summary: dict) -> str:
    lines = [f"eval: {summary['passed']}/{summary['total']} cases passed"]
    for r in summary["results"]:
        mark = "PASS" if r["ok"] else "FAIL"
        lines.append(f"  [{mark}] {r['id']} ({r['kind']})")
        for f in r["failures"]:
            lines.append(f"         - {f}")
    return "\n".join(lines)
