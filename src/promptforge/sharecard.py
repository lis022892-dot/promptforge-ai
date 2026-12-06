"""Share card — one 1200x630 page per storyboard, built to be posted.

A storyboard preview is a working document; a share card is the
poster: fixed 1200x630 (the social-card size), the shot timeline as
the hero strip, the longest shot spotlighted, and the numbers a
scroller needs (total seconds, shot count, genre, aspect). Screenshot
it and post it — the card carries the tool's name so the work
advertises itself.

Same design system as the preview (OKLCH tokens, one accent, measured
contrast), same constraints: one self-contained HTML file, inline CSS,
no external resources, no scripts, works offline. All numbers come
from the board dict; nothing is invented.
"""
from __future__ import annotations

import html

_CSS = """
:root{
  color-scheme:dark;
  --paper:oklch(0.16 0.012 260); --paper-2:oklch(0.20 0.012 260); --paper-3:oklch(0.235 0.012 260);
  --ink:oklch(0.93 0.008 260); --ink-2:oklch(0.79 0.012 260); --ink-3:oklch(0.69 0.014 260);
  --accent:oklch(0.75 0.13 250); --accent-ink:oklch(0.18 0.03 250);
  --ring:oklch(1 0 0 / 0.08); --ring-hover:oklch(1 0 0 / 0.13); --rule:oklch(1 0 0 / 0.10);
  --tag-main:oklch(0.80 0.12 200); --tag-trans:oklch(0.79 0.12 160); --tag-fx:oklch(0.79 0.13 305);
  --tag-audio:oklch(0.81 0.13 80); --tag-ext:oklch(0.76 0.02 260);
  --s1:4px; --s2:8px; --s3:12px; --s4:16px; --s5:24px; --s6:32px; --s7:48px; --s8:64px;
  --sans:-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,"PingFang SC","Microsoft YaHei",sans-serif;
  --mono:"JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0;background:var(--paper)}
body{font-family:var(--sans);color:var(--ink);-webkit-font-smoothing:antialiased}
.card{width:1200px;height:630px;margin:0 auto;padding:var(--s7) var(--s8);
  display:flex;flex-direction:column;background:var(--paper)}
.kicker{font-size:15px;font-weight:650;letter-spacing:0.02em;color:var(--accent);margin:0 0 var(--s3)}
h1{font-size:52px;line-height:1.08;font-weight:700;letter-spacing:-0.02em;margin:0 0 var(--s4);text-wrap:balance}
.stats{display:flex;gap:var(--s5);margin:0 0 var(--s6)}
.stat{font-size:15px;color:var(--ink-3)}
.stat b{display:block;font-size:30px;font-weight:700;color:var(--ink);font-variant-numeric:tabular-nums}
.tl-track{display:flex;gap:3px;height:72px;margin-top:auto}
.tl-seg{position:relative;border-radius:6px;min-width:0;overflow:hidden;
  background:color-mix(in oklch,var(--seg) 18%,transparent);
  box-shadow:inset 0 4px 0 var(--seg),0 0 0 1px var(--ring)}
.tl-seg.hero{background:color-mix(in oklch,var(--seg) 34%,transparent);
  box-shadow:inset 0 4px 0 var(--seg),0 0 0 1px var(--ring-hover)}
.tl-seg span{position:absolute;inset:auto auto 8px 10px;font-family:var(--mono);font-size:14px;color:var(--ink)}
.tl-scale{display:flex;justify-content:space-between;margin-top:var(--s2);
  font-family:var(--mono);font-size:13px;color:var(--ink-3);font-variant-numeric:tabular-nums}
.hero-line{font-size:19px;line-height:1.45;color:var(--ink-2);margin:var(--s5) 0 0;max-width:62ch;text-wrap:pretty}
.hero-line b{color:var(--ink)}
footer{display:flex;justify-content:space-between;align-items:baseline;
  border-top:1px solid var(--rule);margin-top:var(--s5);padding-top:var(--s4);
  color:var(--ink-3);font-size:14px}
footer b{color:var(--ink-2)}
"""

_TRANS_WORDS = ("transition", "cut to", "fade", "wipe", "dissolve")
_FX_WORDS = ("effect", "transform", "explosion", "magic", "spark", "burst", "glow")
_AUDIO_WORDS = ("close-up", "close up", "dialogue", "speaks", "says")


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


def _fmt(t) -> str:
    try:
        return f"{float(t):g}"
    except (TypeError, ValueError):
        return str(t)


def share_card_html(board: dict) -> str:
    """Render a storyboard dict as one 1200x630 share-card page (str)."""
    e = html.escape
    shots = board.get("shots", [])
    total = board.get("total_seconds", "")
    durations = []
    for s in shots:
        try:
            durations.append(float(s.get("seconds", 0) or 0))
        except (TypeError, ValueError):
            durations.append(0.0)
    hero_idx = max(range(len(shots)), key=lambda i: durations[i]) if shots else -1

    segs = []
    for i, (s, secs) in enumerate(zip(shots, durations)):
        stype = _shot_type(s)
        hero = " hero" if i == hero_idx else ""
        # Inline style carries data-driven values only (--seg, flex).
        segs.append(
            f'<div class="tl-seg{hero}" style="--seg:var(--tag-{stype});flex:{secs:g} 1 0">'
            f"<span>{s.get('index', i + 1)}</span></div>"
        )

    stats = []
    if total != "":
        stats.append(("Total", f"{_fmt(total)}s"))
    if shots:
        stats.append(("Shots", str(len(shots))))
    if board.get("aspect_ratio"):
        stats.append(("Aspect", str(board["aspect_ratio"])))
    if board.get("genre"):
        stats.append(("Genre", str(board["genre"])))
    stats_html = "".join(
        f'<div class="stat"><b>{e(v)}</b>{e(k)}</div>' for k, v in stats
    )

    hero_line = ""
    if shots and hero_idx >= 0:
        h = shots[hero_idx]
        hero_line = (
            f'<p class="hero-line">Longest shot: <b>Shot {h.get("index", hero_idx + 1)}</b> — '
            f'{e(str(h.get("beat", "")))} · {_fmt(h.get("start", ""))}–{_fmt(h.get("end", ""))}s · '
            f'{e(str(h.get("camera", "")))}</p>'
        )

    title = str(board.get("title", "Untitled storyboard"))
    return "\n".join([
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=1200, initial-scale=1">',
        f"<title>Share card: {e(title)}</title>",
        f"<style>{_CSS}</style>",
        "</head>",
        "<body>",
        '<div class="card">',
        '<p class="kicker">Storyboard</p>',
        f"<h1>{e(title)}</h1>",
        f'<div class="stats">{stats_html}</div>',
        hero_line,
        '<div class="tl-track">' + "".join(segs) + "</div>",
        f'<div class="tl-scale"><span>0s</span><span>{e(_fmt(total))}s</span></div>',
        "<footer><span>Made with <b>PromptForge AI</b> — local-first storyboard &amp; prompt toolkit</span>"
        "<span>1200 × 630</span></footer>",
        "</div>",
        "</body>",
        "</html>",
        "",
    ])
