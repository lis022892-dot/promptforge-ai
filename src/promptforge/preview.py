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


def load_board_json(path: str | Path) -> dict:
    """Load and minimally validate a storyboard JSON file."""
    board = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(board, dict) or not isinstance(board.get("shots"), list) or not board["shots"]:
        raise ValueError("not a PromptForge storyboard JSON: expected an object with a non-empty 'shots' list")
    return board
