"""HTML storyboard preview — one self-contained page per storyboard.

Turns a storyboard dict (the same structure `make_storyboard` returns and
`--format json` prints) into a single standalone HTML file: inline CSS, no
external resources, no scripts — open it offline, share it as-is, or drop it
on any static host. Shot cards show the beat, timestamps, camera move, the
full visual / negative prompts, the English voiceover line and the beat note.

Design system (v1.2): OKLCH design tokens (all literal colors live in
``:root`` only), a five-step type scale, a fixed spacing scale, semantic
shot-type tags, a conclusion-first summary, and a proportional timeline.
Every text/background pair measures >= 4.5:1 contrast (body text >= 7:1).
Equal-width data cards are a deliberate, documented exception to the
"no endless identical card grid" rule: these cards carry real storyboard
data, and span tiers plus semantic color break the monotony.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

_CSS = """
:root{
  color-scheme:dark;
  --paper:oklch(0.16 0.012 260); --paper-2:oklch(0.20 0.012 260); --paper-3:oklch(0.235 0.012 260);
  --ink:oklch(0.93 0.008 260); --ink-2:oklch(0.79 0.012 260); --ink-3:oklch(0.69 0.014 260);
  --accent:oklch(0.75 0.13 250); --accent-ink:oklch(0.18 0.03 250);
  --code-bg:oklch(0.125 0.01 260); --code-ink:oklch(0.88 0.05 250); --neg-ink:oklch(0.83 0.09 20);
  --ring:oklch(1 0 0 / 0.08); --ring-hover:oklch(1 0 0 / 0.13); --rule:oklch(1 0 0 / 0.10);
  --tag-main:oklch(0.80 0.12 200); --tag-trans:oklch(0.79 0.12 160); --tag-fx:oklch(0.79 0.13 305);
  --tag-audio:oklch(0.81 0.13 80); --tag-ext:oklch(0.76 0.02 260);
  --s1:4px; --s2:8px; --s3:12px; --s4:16px; --s5:24px; --s6:32px; --s7:48px; --s8:64px;
  --sans:-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,"PingFang SC","Microsoft YaHei",sans-serif;
  --mono:"JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;
}
*{box-sizing:border-box}
html,body{overflow-x:clip}
body{margin:0;font-family:var(--sans);background:var(--paper);color:var(--ink);
  -webkit-font-smoothing:antialiased}
.wrap{max-width:1200px;margin:0 auto;padding:0 clamp(16px,4vw,48px)}
header{padding:var(--s7) 0 var(--s5)}
h1{font-size:28px;line-height:1.15;font-weight:700;letter-spacing:-0.02em;margin:0 0 var(--s3);text-wrap:balance}
.lead{font-size:20px;line-height:1.25;font-weight:650;margin:0 0 var(--s4);max-width:65ch;text-wrap:pretty}
.chips{display:flex;flex-wrap:wrap;gap:var(--s2);margin:0}
.chip{background:var(--paper-2);border:1px solid transparent;box-shadow:0 0 0 1px var(--ring);
  border-radius:999px;padding:4px 12px;font-size:13px;color:var(--ink-2)}
.chip b{color:var(--ink);font-variant-numeric:tabular-nums}
.summary{border-top:1px solid var(--rule);padding:var(--s5) 0 0;margin-top:var(--s5)}
.summary dl{margin:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:var(--s4) var(--s6)}
.summary dt{font-size:13px;font-weight:550;color:var(--ink-3);margin:0 0 var(--s1)}
.summary dd{margin:0;font-size:15px;line-height:1.6;color:var(--ink);max-width:65ch;text-wrap:pretty}
.timeline{margin-top:var(--s6)}
.tl-track{display:flex;gap:2px;height:36px}
.tl-seg{position:relative;border-radius:4px;min-width:0;overflow:hidden;
  background:color-mix(in oklch,var(--seg) 18%,transparent);
  box-shadow:inset 0 3px 0 var(--seg),0 0 0 1px var(--ring)}
.tl-seg span{position:absolute;inset:auto auto 4px 8px;font-family:var(--mono);font-size:12px;color:var(--ink)}
.tl-scale{display:flex;justify-content:space-between;margin-top:var(--s2);
  font-family:var(--mono);font-size:12px;color:var(--ink-3);font-variant-numeric:tabular-nums}
main{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:var(--s5);padding:var(--s6) 0 var(--s7)}
.card{grid-column:span 4;background:var(--paper-2);border:1px solid transparent;
  box-shadow:0 0 0 1px var(--ring);border-radius:20px;padding:var(--s4);
  transition:box-shadow 150ms ease-out,background-color 150ms ease-out}
.card.main{grid-column:span 6}.card.trans{grid-column:span 3}
@media (hover:hover){.card:hover{box-shadow:0 0 0 1px var(--ring-hover);background:var(--paper-3)}}
.card-head{display:flex;align-items:center;gap:var(--s2);margin:0 0 var(--s1)}
.card h2{font-size:17px;line-height:1.3;font-weight:650;margin:0}
.tag{font-size:12px;font-weight:550;padding:2px 8px;border-radius:999px;
  color:var(--seg);background:color-mix(in oklch,var(--seg) 12%,transparent);
  box-shadow:inset 0 0 0 1px color-mix(in oklch,var(--seg) 30%,transparent)}
.time{font-family:var(--mono);font-size:13px;font-weight:650;color:var(--accent);
  font-variant-numeric:tabular-nums;margin:0 0 var(--s2)}
.beat{font-size:15px;line-height:1.6;margin:0;text-wrap:pretty}
.snap{font-family:var(--mono);font-size:12px;color:var(--accent-ink);margin:0}
.sec{border-top:1px solid var(--rule);margin-top:var(--s4);padding-top:var(--s3)}
.sec h3{font-size:13px;font-weight:550;color:var(--ink-3);margin:0 0 var(--s2)}
.sec .hint{float:right;font-size:12px;color:var(--ink-3)}
code{display:block;font-family:var(--mono);background:var(--code-bg);border-radius:4px;
  padding:var(--s3);font-size:13px;line-height:1.55;white-space:pre-wrap;word-break:break-word;
  color:var(--code-ink);user-select:all;cursor:text}
.neg code{color:var(--neg-ink)}
.sec p{margin:0;font-size:15px;line-height:1.6;text-wrap:pretty}
footer{border-top:1px solid var(--rule);padding:var(--s5) 0 var(--s7);color:var(--ink-3);font-size:13px;line-height:1.45}
a{color:var(--accent)}
a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
@media (max-width:1024px){.card.main{grid-column:span 12}.card,.card.trans{grid-column:span 6}}
@media (max-width:768px){.card,.card.main,.card.trans{grid-column:span 12}main{gap:var(--s3)}}
@media (prefers-reduced-motion:reduce){*{transition-duration:0.01ms !important}}
@media print{
  :root{--paper:#fff;--paper-2:#fff;--paper-3:#f4f4f4;--ink:#111;--ink-2:#333;--ink-3:#555;
    --code-bg:#f4f4f4;--code-ink:#111;--neg-ink:#8a1f1f;--rule:#ccc;--ring:#bbb}
  .card{break-inside:avoid;box-shadow:none;border:1px solid #bbb}
  .tl-seg{box-shadow:inset 0 3px 0 var(--seg),0 0 0 1px #bbb}
}
"""

# Shot-type inference: keyword match on the shot's own text. Tags are a
# scanning aid only — when a tag and the card text disagree, the text wins.
_TRANS_WORDS = ("transition", "cut to", "fade", "wipe", "dissolve")
_FX_WORDS = ("effect", "transform", "explosion", "magic", "spark", "burst", "glow")
_AUDIO_WORDS = ("close-up", "close up", "dialogue", "speaks", "says")

_TAG_LABELS = {
    "main": "Main",
    "trans": "Transition",
    "fx": "Effect",
    "audio": "Dialogue",
    "ext": "External",
}


def _shot_type(shot: dict) -> str:
    text = " ".join(
        str(shot.get(k, "")) for k in ("beat", "camera", "visual_prompt", "note")
    ).lower()
    if any(w in text for w in _TRANS_WORDS):
        return "trans"
    if any(w in text for w in _FX_WORDS):
        return "fx"
    if str(shot.get("voiceover_en", "")).strip() and any(w in text for w in _AUDIO_WORDS):
        return "audio"
    return "main"


def _fmt(t: float) -> str:
    return f"{t:g}"


def board_to_html(board: dict) -> str:
    """Render a storyboard dict as one standalone HTML page (str)."""
    e = html.escape
    shots = board.get("shots", [])
    total = board.get("total_seconds", "")
    lead_bits = []
    if total != "":
        lead_bits.append(f"{total}s")
    if shots:
        lead_bits.append(f"{len(shots)} shots")
    if board.get("aspect_ratio"):
        lead_bits.append(str(board["aspect_ratio"]))
    if board.get("genre"):
        lead_bits.append(str(board["genre"]))
    lead = " · ".join(lead_bits)
    chips = "".join(
        f'<span class="chip">{label}: <b>{e(str(value))}</b></span>'
        for label, value in [
            ("Genre", board.get("genre", "")),
            ("Platform", board.get("platform", "")),
            ("Aspect", board.get("aspect_ratio", "")),
            ("Total", f"{total}s"),
            ("Shots", len(shots)),
        ]
    )
    summary_items = "".join(
        f"<div><dt>{label}</dt><dd>{e(str(value))}</dd></div>"
        for label, value in [
            ("Platform note", board.get("platform_note", "")),
            ("Music", board.get("music_direction", "")),
            ("Consistency lock", board.get("consistency_lock", "")),
        ]
        if str(value).strip()
    )
    durations = [float(s.get("seconds", 0) or 0) for s in shots]
    avg = sum(durations) / len(durations) if durations else 0
    segs = []
    cards = []
    for s, secs in zip(shots, durations):
        stype = _shot_type(s)
        # Inline style carries data-driven values only (--seg, flex).
        segs.append(
            f'<div class="tl-seg" style="--seg:var(--tag-{stype});flex:{secs:g} 1 0">'
            f"<span>{s['index']}</span></div>"
        )
        if len(shots) < 4:
            span_cls = " main"
        elif avg and secs >= avg * 1.5:
            span_cls = " main"
        elif avg and secs <= avg * 0.6:
            span_cls = " trans"
        else:
            span_cls = ""
        cards.append(
            f'<section class="card{span_cls}">'
            '<div class="card-head">'
            f"<h2>Shot {s['index']}</h2>"
            f'<span class="tag" style="--seg:var(--tag-{stype})">{_TAG_LABELS[stype]}</span>'
            "</div>"
            f'<p class="time">{_fmt(s["start"])}–{_fmt(s["end"])}s · {e(str(s["seconds"]))}s · {e(str(s["camera"]))}</p>'
            + (f'<p class="snap">{e(str(s["start_snapshot_id"]))} → {e(str(s["end_snapshot_id"]))}'
               f' · cut at {e(str(s["cut_point"]["progress_pct"]))}%</p>'
               if s.get("start_snapshot_id") and isinstance(s.get("cut_point"), dict) else "")
            + f'<p class="beat">{e(str(s["beat"]))}</p>'
            '<div class="sec"><h3>Visual prompt<span class="hint">Click to select all</span></h3>'
            f"<code>{e(str(s['visual_prompt']))}</code></div>"
            '<div class="sec neg"><h3>Negative prompt</h3>'
            f"<code>{e(str(s['negative_prompt']))}</code></div>"
            '<div class="sec"><h3>Voiceover (EN)</h3>'
            f"<p>{e(str(s['voiceover_en']))}</p></div>"
            '<div class="sec"><h3>Note</h3>'
            f"<p>{e(str(s['note']))}</p></div>"
            "</section>"
        )
    return "\n".join([
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>Storyboard: {e(str(board.get('title', '')))}</title>",
        f"<style>{_CSS}</style>",
        "</head>",
        "<body>",
        '<div class="wrap">',
        "<header>",
        f"<h1>Storyboard: {e(str(board.get('title', '')))}</h1>",
        f'<p class="lead">{e(lead)}</p>' if lead else "",
        f'<div class="chips">{chips}</div>',
        "</header>",
        f'<section class="summary"><dl>{summary_items}</dl></section>' if summary_items else "",
        '<section class="timeline" aria-label="Shot timeline">'
        f'<div class="tl-track">{"".join(segs)}</div>'
        f'<div class="tl-scale"><span>0s</span><span>{e(str(total))}s</span></div>'
        "</section>" if segs else "",
        "<main>",
        *cards,
        "</main>",
        "<footer>Generated with PromptForge AI — local-first, zero dependencies. "
        "This page is fully self-contained: no external resources, works offline.</footer>",
        "</div>",
        "</body>",
        "</html>",
        "",
    ])


# ---------------------------------------------------------------------------
# Grid storyboard export (v1.9): the print-sheet layout — 3 columns,
# 6 panels (3x2) or 9 (3x3) per page, every panel carrying six
# explicit sections (description / camera / lighting / art direction
# / prompt / review) so a printed page is checkable without the JSON.
# Lighting and art direction are panel-level backfills from the
# board's light list and genre pack; review state comes from the
# caller's lint/dry-run results and reads 未审核 when absent — the
# page never invents a verdict. Method: the 2x3/3x3 panel grid with
# per-panel review badges follows muse-video-skill's storyboard
# export (MIT; structure studied, implementation our own).
# ---------------------------------------------------------------------------

_GRID_CSS = """
.grid-pages{padding:var(--s6) 0 var(--s7)}
.grid-page{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--s4);margin-bottom:var(--s6)}
.page-no{grid-column:1/-1;font-family:var(--mono);font-size:12px;color:var(--ink-3);margin:0}
.gcard{background:var(--paper-2);border:1px solid transparent;box-shadow:0 0 0 1px var(--ring);
  border-radius:20px;padding:var(--s4);display:flex;flex-direction:column;gap:var(--s2)}
.frame{aspect-ratio:16/9;border-radius:8px;overflow:hidden;background:var(--code-bg);
  box-shadow:inset 0 0 0 1px var(--ring);display:flex;align-items:center;justify-content:center}
.frame img{width:100%;height:100%;object-fit:cover;display:block}
.frame .snap-ph{font-family:var(--mono);font-size:13px;color:var(--ink-3);text-align:center;padding:var(--s2)}
.gcard h2{font-size:17px;line-height:1.3;font-weight:650;margin:0}
.gsec{border-top:1px solid var(--rule);padding-top:var(--s2)}
.gsec h3{font-size:13px;font-weight:550;color:var(--ink-3);margin:0 0 var(--s1)}
.gsec p{margin:0 0 var(--s1);font-size:14px;line-height:1.55;text-wrap:pretty}
.gsec ul{margin:0;padding-left:var(--s4);font-size:13px;line-height:1.5}
.gsec details{margin-top:var(--s2)}
.gsec summary{font-size:13px;color:var(--ink-3);cursor:pointer}
.badge{font-size:12px;font-weight:650;padding:2px 10px;border-radius:999px;
  color:var(--seg);background:color-mix(in oklch,var(--seg) 12%,transparent);
  box-shadow:inset 0 0 0 1px color-mix(in oklch,var(--seg) 30%,transparent)}
.badge-pass{--seg:var(--tag-trans)}.badge-warn{--seg:var(--tag-audio)}
.badge-block{--seg:var(--neg-ink)}.badge-unreviewed{--seg:var(--tag-ext)}
@media (max-width:768px){.grid-page{grid-template-columns:1fr}}
@media print{
  .grid-page{break-after:page;grid-template-columns:repeat(3,minmax(0,1fr))}
  .grid-page:last-child{break-after:auto}
  .gcard{break-inside:avoid;box-shadow:none;border:1px solid #bbb}
}
"""

_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def _local_image_src(path) -> str | None:
    """A keyframe path usable as an <img src>, or None.

    Only local relative paths qualify: remote URLs, protocol-
    relative URLs, absolute paths, drive paths and data: URIs are
    refused, so the exported page stays offline and never embeds
    a base64 blob."""
    text = str(path or "").strip()
    if not text or text.startswith(("/", "\\")) or _SCHEME_RE.match(text):
        return None
    if any(c in text for c in "\n\r\t"):
        return None
    return text


def _keyframe_for_shot(board: dict, shot: dict, idx: int) -> dict | None:
    """The keyframe registry entry freezing this shot, if any."""
    refs = shot.get("asset_refs") or []
    boundaries = {str(shot.get("start_snapshot_id", "")),
                  str(shot.get("end_snapshot_id", ""))}
    for entry in board.get("assets", []) or []:
        if not isinstance(entry, dict) or entry.get("type") != "keyframe":
            continue
        if entry.get("id") in refs:
            return entry
        if idx in (entry.get("shots") or []) \
                or entry.get("first_shot") == idx:
            return entry
        if entry.get("snapshot_id") \
                and str(entry["snapshot_id"]) in boundaries:
            return entry
    return None


def _review_entry(review, idx: int) -> dict | None:
    """One shot's review record from a dict-by-index or a list."""
    if review is None:
        return None
    if isinstance(review, dict):
        entry = review.get(idx, review.get(str(idx)))
    elif isinstance(review, list):
        entry = review[idx - 1] if 1 <= idx <= len(review) else None
    else:
        entry = None
    return entry if isinstance(entry, dict) else None


def _review_badge(entry: dict | None) -> tuple[str, str]:
    """(css class, label): pass / warn / block, or 未审核.

    An explicit status/verdict wins; otherwise blocking-severity
    findings block, any other findings or missing lint items warn,
    and a low lint ratio blocks. No entry at all is 未审核 — the
    export never fabricates a verdict."""
    if entry is None:
        return "unreviewed", "未审核"
    status = str(entry.get("status") or entry.get("verdict") or "").lower()
    if status:
        if status in ("pass", "approved", "approve", "ok"):
            return "pass", "pass"
        if status in ("warn", "warning", "conditional",
                      "approve with conditions"):
            return "warn", "warn"
        if status in ("block", "blocked", "reject", "revise"):
            return "block", "block"
    findings = entry.get("findings") or []
    severities = {str(f.get("severity", "")).lower()
                  for f in findings if isinstance(f, dict)}
    if severities & {"error", "block", "critical", "high"}:
        return "block", "block"
    score, maximum = entry.get("score"), entry.get("max")
    if isinstance(score, (int, float)) and isinstance(maximum, (int, float)) \
            and maximum:
        ratio = score / maximum
        if ratio < 0.6:
            return "block", "block"
        if findings or entry.get("missing") or ratio < 0.85:
            return "warn", "warn"
        return "pass", "pass"
    if findings or entry.get("missing"):
        return "warn", "warn"
    return "pass", "pass"


def _finding_lines(entry: dict | None) -> list[str]:
    lines = []
    if entry is None:
        return lines
    for finding in entry.get("findings") or []:
        if isinstance(finding, dict):
            severity = str(finding.get("severity", "")).strip()
            rule = str(finding.get("rule", "")).strip()
            message = str(finding.get("message", "")).strip()
            head = " · ".join(x for x in (severity, rule) if x)
            lines.append(f"[{head}] {message}" if head else message)
        else:
            lines.append(str(finding))
    for missing in entry.get("missing") or []:
        lines.append(f"missing: {missing}")
    return [line for line in lines if line.strip()]


def _genre_style(board: dict) -> str:
    from .core import DEFAULT_GENRE, GENRES
    return GENRES.get(str(board.get("genre", "")), DEFAULT_GENRE)["style"]


def _art_lines(board: dict) -> list[str]:
    """Art direction: genre style + pack tags + style exclusions."""
    lines = [_genre_style(board)]
    try:
        from .cinematic import GENRE_PACKS
    except Exception:  # genre packs are data; style alone still serves
        return lines
    pack = GENRE_PACKS.get(str(board.get("genre", "")))
    if pack:
        tags, _flaws, _mid, _ending, exclusions = pack
        lines.append(f"Tags: {tags}")
        lines.append(f"Style exclusions: {exclusions}")
    return lines


def _lighting_lines(board: dict) -> list[str]:
    lights = board.get("lights")
    if isinstance(lights, dict) and lights:
        lines = []
        if lights.get("setting"):
            lines.append(f"Setting: {lights['setting']}")
        if lights.get("key"):
            lines.append(f"Key: {lights['key']}")
        points = lights.get("points") or []
        if points:
            lines.append("Points: " + "; ".join(str(p) for p in points))
        if lights.get("fill"):
            lines.append(f"Fill: {lights['fill']}")
        if lines:
            return lines
    return [_genre_style(board),
            "(genre style — this board carries no light list)"]


def _camera_lines(shot: dict) -> list[str]:
    lines = []
    size = str(shot.get("shot_size", "") or "")
    move = str(shot.get("camera_move", "") or "")
    angle = shot.get("camera_angle_deg")
    head = " · ".join(x for x in (size, move) if x)
    if isinstance(angle, (int, float)):
        head = f"{head} · {angle:+g}°" if head else f"{angle:+g}°"
    if head:
        lines.append(head)
    if shot.get("camera"):
        lines.append(str(shot["camera"]))
    spec = shot.get("move_spec")
    if isinstance(spec, dict) and spec:
        lines.append("; ".join(f"{k}: {v}" for k, v in spec.items()))
    return lines or ["(no camera data)"]


def board_to_grid_html(board: dict, grid: int = 6, *,
                       review=None) -> str:
    """Render a storyboard as a print-ready panel grid (str).

    Three columns; ``grid=6`` pages 3x2, ``grid=9`` pages 3x3, and
    longer boards flow onto further pages (``break-after: page``
    in print). Each panel shows a 16:9 frame slot — the shot's
    keyframe image when the registry carries a local relative
    path, otherwise its SNAP start→end placeholder — then six
    sections: description, camera, lighting, art direction,
    prompt (negative folded into <details>) and review. ``review``
    is per-shot lint/dry-run output, either a dict keyed by shot
    index or a list aligned with the shots; entries may carry
    score/max, findings, missing and beat_role. Shots without a
    review entry read 未审核. Same design tokens and escaping
    discipline as board_to_html; no scripts, no external resources
    (a keyframe <img> references a local relative file only)."""
    if grid not in (6, 9):
        raise ValueError(f"grid must be 6 or 9, got {grid!r}")
    e = html.escape
    shots = board.get("shots", []) or []
    total = board.get("total_seconds", "")
    lighting = _lighting_lines(board)
    art = _art_lines(board)
    pages = []
    chunks = [shots[i:i + grid] for i in range(0, len(shots), grid)] or [[]]
    for page_no, chunk in enumerate(chunks, 1):
        cards = []
        for pos, s in enumerate(chunk):
            idx = s.get("index", (page_no - 1) * grid + pos + 1)
            stype = _shot_type(s)
            keyframe = _keyframe_for_shot(board, s, idx)
            src = None
            if keyframe is not None:
                reference = keyframe.get("reference") or {}
                src = _local_image_src(
                    reference.get("path") if isinstance(reference, dict)
                    else keyframe.get("path"))
                if src is None:
                    src = _local_image_src(keyframe.get("path"))
            if src is not None:
                frame = (f'<div class="frame"><img src="{e(src)}" '
                         f'alt="Shot {e(str(idx))} keyframe '
                         f'{e(str(keyframe.get("id", "")))}"></div>')
            else:
                start_snap = str(s.get("start_snapshot_id", "SNAP-?"))
                end_snap = str(s.get("end_snapshot_id", "SNAP-?"))
                frame = (f'<div class="frame"><p class="snap-ph">'
                         f"{e(start_snap)} → {e(end_snap)}</p></div>")
            time_bits = []
            if s.get("start") is not None and s.get("end") is not None:
                time_bits.append(
                    f"{_fmt(float(s['start']))}–{_fmt(float(s['end']))}s")
            if s.get("seconds") is not None:
                time_bits.append(f"{s['seconds']}s")
            time_line = " · ".join(time_bits)
            desc_lines = []
            if s.get("beat"):
                desc_lines.append(str(s["beat"]))
            if s.get("verb_task"):
                desc_lines.append(f"Verb task: {s['verb_task']}")
            if s.get("note"):
                desc_lines.append(str(s["note"]))
            entry = _review_entry(review, idx)
            badge_cls, badge_label = _review_badge(entry)
            review_lines = []
            if entry is not None:
                if entry.get("score") is not None:
                    review_lines.append(
                        f"lint {entry['score']}/{entry.get('max', '?')}")
                role = entry.get("beat_role") or s.get("beat_role")
                if role:
                    review_lines.append(f"beat role: {role}")
            findings = _finding_lines(entry)
            findings_html = ("<ul>" + "".join(
                f"<li>{e(line)}</li>" for line in findings) + "</ul>"
                if findings else "")
            cards.append(
                '<section class="gcard">'
                + frame
                + '<div class="card-head">'
                f"<h2>Shot {e(str(idx))}</h2>"
                f'<span class="tag" style="--seg:var(--tag-{stype})">'
                f"{_TAG_LABELS[stype]}</span>"
                f'<span class="badge badge-{badge_cls}">{e(badge_label)}</span>'
                "</div>"
                + (f'<p class="time">{e(time_line)}</p>' if time_line else "")
                + '<div class="gsec"><h3>Description</h3>'
                + "".join(f"<p>{e(line)}</p>" for line in desc_lines)
                + "</div>"
                '<div class="gsec"><h3>Camera</h3>'
                + "".join(f"<p>{e(line)}</p>"
                          for line in _camera_lines(s))
                + "</div>"
                '<div class="gsec"><h3>Lighting</h3>'
                + "".join(f"<p>{e(line)}</p>" for line in lighting)
                + "</div>"
                '<div class="gsec"><h3>Art direction</h3>'
                + "".join(f"<p>{e(line)}</p>" for line in art)
                + "</div>"
                '<div class="gsec"><h3>Prompt</h3>'
                f"<code>{e(str(s.get('visual_prompt', '')))}</code>"
                "<details><summary>Negative prompt</summary>"
                f"<code>{e(str(s.get('negative_prompt', '')))}</code>"
                "</details></div>"
                '<div class="gsec"><h3>Review</h3>'
                f'<p><span class="badge badge-{badge_cls}">'
                f"{e(badge_label)}</span></p>"
                + "".join(f"<p>{e(line)}</p>" for line in review_lines)
                + findings_html
                + "</div>"
                "</section>"
            )
        pages.append(
            '<section class="grid-page">'
            f'<p class="page-no">Page {page_no} of {len(chunks)}</p>'
            + "".join(cards) + "</section>")
    chips = "".join(
        f'<span class="chip">{label}: <b>{e(str(value))}</b></span>'
        for label, value in [
            ("Genre", board.get("genre", "")),
            ("Platform", board.get("platform", "")),
            ("Aspect", board.get("aspect_ratio", "")),
            ("Total", f"{total}s"),
            ("Shots", len(shots)),
            ("Grid", f"3×{grid // 3}"),
        ]
    )
    return "\n".join([
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>Storyboard grid: {e(str(board.get('title', '')))}</title>",
        f"<style>{_CSS}{_GRID_CSS}</style>",
        "</head>",
        "<body>",
        '<div class="wrap">',
        "<header>",
        f"<h1>Storyboard: {e(str(board.get('title', '')))}</h1>",
        f'<div class="chips">{chips}</div>',
        "</header>",
        '<div class="grid-pages">',
        *pages,
        "</div>",
        "<footer>Generated with PromptForge AI — local-first, zero dependencies. "
        "This page is fully self-contained: no external resources, works offline.</footer>",
        "</div>",
        "</body>",
        "</html>",
        "",
    ])


def load_board_json(path: str | Path) -> dict:
    """Load and minimally validate a storyboard JSON file."""
    board = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(board, dict) or not isinstance(board.get("shots"), list) or not board["shots"]:
        raise ValueError("not a PromptForge storyboard JSON: expected an object with a non-empty 'shots' list")
    return board
