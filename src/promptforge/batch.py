"""Batch / project-file mode — many ideas in, a folder of plans out.

Single commands are fine for one video; a *series* needs a manifest.
`promptforge batch project.json -o out/` (or a Markdown list) reads a
project file, generates one storyboard per item — Markdown + JSON per
item, an optional five-stage cinematic prompt per item — and writes an
`index.html` browsing page plus an `index.json` machine-readable
summary into the output folder.

Project file formats (keep them boring on purpose):

JSON — an object with an optional ``title`` and an ``items`` list
(a bare top-level list also works). Each item is an object with a
required ``idea`` and optional per-item overrides::

    {"title": "Rainy city series",
     "items": [{"idea": "a detective in the rain", "genre": "noir"},
               {"idea": "a street-food stall at night",
                "platform": "douyin", "seconds": 20, "shots": 4}]}

Markdown — one item per line; ``#`` lines are headings (the first one
becomes the project title), ``-`` / ``*`` / ``1.`` list markers are
stripped, and an optional ``| key=value, key=value`` suffix carries
the same overrides::

    # Rainy city series
    - a detective in the rain | genre=noir
    - a street-food stall at night | platform=douyin, seconds=20

Recognised item keys: ``idea`` (required), ``seconds``, ``shots``,
``platform`` (storyboard) and ``genre``, ``duration``, ``aspect``,
``camera`` (cinematic; genre also steers fix-style detection — for the
storyboard itself the genre is auto-detected from the idea text, as
usual). ``--provider`` / ``--model`` / ``--model-target`` from the CLI
apply to every item.

Failure policy: a malformed project file is a hard error (nothing is
written); a single bad item (e.g. ``seconds`` out of range) is recorded
as failed in the summary and the rest of the batch still runs.

Everything is local and deterministic; providers behave exactly as in
`promptforge storyboard` (no key → local board + a notice).
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

from .core import make_storyboard, to_markdown

_ITEM_KEYS = {"idea", "seconds", "shots", "platform",
              "genre", "duration", "aspect", "camera"}
_INT_KEYS = {"seconds", "shots", "duration"}


class BatchError(ValueError):
    """The project file itself is unusable (nothing gets written)."""


def _coerce_item(raw: dict, where: str) -> dict:
    if not isinstance(raw, dict):
        raise BatchError(f"{where}: item must be an object, got {type(raw).__name__}")
    unknown = set(raw) - _ITEM_KEYS
    if unknown:
        raise BatchError(f"{where}: unknown item key(s): {sorted(unknown)}")
    idea = raw.get("idea")
    if not isinstance(idea, str) or not idea.strip():
        raise BatchError(f"{where}: every item needs a non-empty 'idea' string")
    item: dict = {"idea": idea.strip()}
    for key, value in raw.items():
        if key == "idea":
            continue
        if key in _INT_KEYS:
            try:
                value = int(value)
            except (TypeError, ValueError):
                raise BatchError(f"{where}: {key} must be an integer, got {value!r}") from None
        item[key] = value
    return item


def _parse_markdown(text: str) -> dict:
    title = "PromptForge batch"
    items: list[dict] = []
    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            if not items and title == "PromptForge batch":
                title = line.lstrip("#").strip() or title
            continue
        line = re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", line)
        overrides: dict[str, str] = {}
        if "|" in line:
            line, _, suffix = line.partition("|")
            for pair in suffix.split(","):
                if "=" in pair:
                    k, _, v = pair.partition("=")
                    overrides[k.strip()] = v.strip()
            line = line.strip()
        if not line:
            continue
        items.append(_coerce_item({"idea": line, **overrides}, f"line {lineno}"))
    return {"title": title, "items": items}


def load_project(path: str | Path) -> dict:
    """Load and validate a project file (JSON or Markdown, by suffix)."""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        raise BatchError(f"cannot read {p}: {exc.strerror or exc}") from None
    if p.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise BatchError(f"{p}: invalid JSON: {exc}") from None
        if isinstance(data, list):
            data = {"items": data}
        if not isinstance(data, dict) or not isinstance(data.get("items"), list):
            raise BatchError(f"{p}: expected an object with an 'items' list (or a bare list)")
        project = {"title": str(data.get("title") or "PromptForge batch"),
                   "items": [_coerce_item(it, f"item {i + 1}")
                             for i, it in enumerate(data["items"])]}
    else:
        project = _parse_markdown(text)
    if not project["items"]:
        raise BatchError(f"{p}: no items found")
    return project


def _slugify(text: str, index: int) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40].strip("-")
    return f"{index:02d}-{slug}" if slug else f"{index:02d}-item"


_INDEX_CSS = """
body{margin:0;font-family:-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,"PingFang SC","Microsoft YaHei",sans-serif;background:#0f1115;color:#e8eaf0}
main{max-width:860px;margin:0 auto;padding:32px 24px 48px}
h1{font-size:26px;margin:0 0 6px} p.sub{color:#aeb6c9;margin:0 0 20px}
table{width:100%;border-collapse:collapse;font-size:14px}
td,th{border-bottom:1px solid #262c3f;padding:9px 10px;text-align:left;vertical-align:top}
th{color:#7d8699;font-size:12px;text-transform:uppercase;letter-spacing:.06em}
a{color:#8ea0ff} .fail{color:#ffb3b3}
"""


def _index_html(project: dict, entries: list[dict]) -> str:
    e = html.escape
    rows = []
    for en in entries:
        if en["ok"]:
            links = f'<a href="{e(en["slug"])}.md">storyboard</a> · <a href="{e(en["slug"])}.json">json</a>'
            if en.get("cinematic_file"):
                links += f' · <a href="{e(en["cinematic_file"])}">cinematic</a>'
            rows.append(f"<tr><td>{e(en['idea'])}</td><td>{e(en['genre'])}</td>"
                        f"<td>{e(str(en['shots']))} shots · {e(str(en['seconds']))}s</td><td>{links}</td></tr>")
        else:
            rows.append(f'<tr><td>{e(en["idea"])}</td><td colspan="3" class="fail">failed: {e(en["error"])}</td></tr>')
    return ("<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<title>{e(project['title'])}</title><style>{_INDEX_CSS}</style></head><body><main>"
            f"<h1>{e(project['title'])}</h1>"
            f"<p class=\"sub\">{len(entries)} item(s) · generated by PromptForge batch</p>"
            "<table><tr><th>Idea</th><th>Genre</th><th>Plan</th><th>Files</th></tr>"
            + "".join(rows) + "</table></main></body></html>\n")


def run_batch(project: dict, out_dir: str | Path, *, cinematic: bool = False,
              provider: str = "local", model: str | None = None,
              model_target: str = "none") -> dict:
    """Generate every item into ``out_dir``; returns the summary dict
    (also written to ``out_dir/index.json``). Per-item failures are
    recorded, never raised."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []
    notices_all: list[str] = []
    prev_cut: dict | None = None
    prev_end_state: dict | None = None
    prev_snapshot_id: str | None = None  # qualified "<slug>/SNAP-NN" of the last tail frame
    for i, item in enumerate(project["items"], 1):
        slug = _slugify(item["idea"], i)
        entry: dict = {"index": i, "slug": slug, "idea": item["idea"], "ok": False}
        try:
            seconds = item.get("seconds", 25)
            shots = item.get("shots", 5)
            platform = item.get("platform", "short")
            if provider != "local":
                from .providers import make_storyboard_with_provider

                board, notices = make_storyboard_with_provider(
                    item["idea"], seconds, shots, platform,
                    provider=provider, model=model)
                notices_all += [f"{slug}: {n}" for n in notices]
            else:
                board = make_storyboard(item["idea"], seconds, shots, platform)
            if prev_cut:
                # Series continuity (v1.1): the previous segment ended
                # mid-action (its tail-frame cut point); this segment's
                # opening description is generated from the cut point's
                # three fields — action, progress, next viewpoint — so
                # segment N+1 opens from a new viewpoint and completes
                # the action segment N left at 50%.
                opening = (
                    f"open mid-action: {prev_cut['action']} resumes at "
                    f"{prev_cut['progress_pct']}% — first frame from "
                    f"{prev_cut['next_viewpoint']}; {prev_cut['resume_point']}"
                )
                board["continuity"] = {"from_tail_frame": opening,
                                        "cut_point": prev_cut}
                entry["continued_from_tail_frame"] = True
            if prev_end_state is not None and board.get("shots"):
                # Cross-segment state chain (v1.1): the next segment's
                # first shot starts in exactly the state the previous
                # segment's last shot ended in — posture, motion, gaze
                # and breath/fabric carried over verbatim; only the
                # viewpoint changes. So second 31 continues second 30's
                # movement instead of restarting from a statue.
                board.setdefault("continuity", {})["from_end_state"] = prev_end_state
                board["shots"][0]["start_state"] = dict(prev_end_state)
                entry["continued_from_end_state"] = True
            if prev_snapshot_id is not None and board.get("shots"):
                # Cross-segment snapshot chain (v1.3): the boundary
                # keeps its name across files — this segment's first
                # shot starts at the previous segment's tail snapshot
                # (qualified by slug so ids stay unambiguous).
                board.setdefault("continuity", {})["from_snapshot_id"] = prev_snapshot_id
                board["shots"][0]["start_snapshot_id"] = prev_snapshot_id
                entry["continued_from_snapshot"] = prev_snapshot_id
            # State-chain validation with auto-completion: a broken
            # chain is repaired (each start_state reset to the
            # previous end_state) and recorded, never raised — one
            # bad item must not sink the batch.
            from .core import validate_snapshot_chain, validate_state_chain

            problems = validate_state_chain(board)
            if problems:
                for j in range(1, len(board.get("shots", []))):
                    board["shots"][j]["start_state"] = dict(board["shots"][j - 1]["end_state"])
                entry["state_chain_autofixed"] = problems
            snap_problems = validate_snapshot_chain(board)
            if snap_problems:
                for j in range(1, len(board.get("shots", []))):
                    board["shots"][j]["start_snapshot_id"] = board["shots"][j - 1]["end_snapshot_id"]
                if board.get("shots"):
                    board.setdefault("tail_frame", {})["snapshot_id"] = \
                        board["shots"][-1]["end_snapshot_id"]
                entry["snapshot_chain_autofixed"] = snap_problems
            if board.get("shots"):
                prev_end_state = board["shots"][-1].get("end_state")
                prev_snapshot_id = f"{slug}/{board['shots'][-1].get('end_snapshot_id')}"
            tf = board.get("tail_frame", {})
            if tf.get("action"):
                prev_cut = {"action": tf["action"],
                            "progress_pct": tf["progress_pct"],
                            "next_viewpoint": tf["next_viewpoint"],
                            "resume_point": tf["resume_point"]}
            files = {"storyboard_md": f"{slug}.md", "storyboard_json": f"{slug}.json"}
            (out / files["storyboard_md"]).write_text(to_markdown(board), encoding="utf-8")
            (out / files["storyboard_json"]).write_text(
                json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")
            entry.update(ok=True, genre=board["genre"], shots=len(board["shots"]),
                         seconds=board["total_seconds"], files=files)
            if model_target != "none":
                from .dialects import validate_board

                entry["model_target_warnings"] = validate_board(board, model_target)
            if cinematic:
                from .cinematic import GENRE_PACKS, build_cinematic_prompt, lint_prompt

                genre = item.get("genre") or (board["genre"]
                                              if board["genre"] in GENRE_PACKS else "epic")
                aspect = item.get("aspect") or (board["aspect_ratio"]
                                                if board["aspect_ratio"] in ("16:9", "9:16") else "16:9")
                prompt = build_cinematic_prompt(
                    item["idea"], genre=genre, duration=item.get("duration", 10),
                    aspect=aspect, camera=item.get("camera", "imax"))
                cfile = f"{slug}.cinematic.txt"
                (out / cfile).write_text(prompt, encoding="utf-8")
                entry["cinematic_file"] = cfile
                entry["cinematic_genre"] = genre
                _lint = lint_prompt(prompt)
                entry["cinematic_lint"] = _lint["score"]
                entry["cinematic_lint_max"] = _lint["max"]
        except Exception as exc:  # one bad item must not sink the batch
            entry["error"] = f"{type(exc).__name__}: {exc}"
        entries.append(entry)
    summary = {"title": project["title"], "total": len(entries),
               "ok": sum(1 for e in entries if e["ok"]),
               "failed": sum(1 for e in entries if not e["ok"]),
               "items": entries, "notices": notices_all}
    (out / "index.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    (out / "index.html").write_text(_index_html(project, entries), encoding="utf-8")
    return summary


def format_batch_report(summary: dict, out_dir: str | Path) -> str:
    lines = [f"batch: {summary['ok']}/{summary['total']} item(s) ok, "
             f"{summary['failed']} failed -> {out_dir}"]
    for e in summary["items"]:
        if e["ok"]:
            extra = (f", cinematic {e['cinematic_lint']}/{e.get('cinematic_lint_max', 10)}"
                     if "cinematic_lint" in e else "")
            lines.append(f"  [ok] {e['slug']} ({e['genre']}, {e['shots']} shots{extra})")
        else:
            lines.append(f"  [FAILED] {e['slug']}: {e['error']}")
    lines.append(f"  index: {out_dir}/index.html · {out_dir}/index.json")
    return "\n".join(lines)
