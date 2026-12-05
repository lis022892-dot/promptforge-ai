"""HTML storyboard preview — one self-contained page per storyboard.

Turns a storyboard dict (the same structure `make_storyboard` returns and
`--format json` prints) into a single standalone HTML file: inline CSS, no
external resources, no scripts — open it offline, share it as-is, or drop it
on any static host. Shot cards show the beat, timestamps, camera move, the
full visual / negative prompts, the English voiceover line and the beat note.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

_CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,"PingFang SC","Microsoft YaHei",sans-serif;background:#0f1115;color:#e8eaf0}
header{padding:32px 24px 8px;max-width:1080px;margin:0 auto}
h1{font-size:28px;line-height:1.25;margin:0 0 12px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}
.chip{background:#1c2130;border:1px solid #2c3348;border-radius:999px;padding:4px 12px;font-size:13px;color:#aeb6c9}
.chip b{color:#fff}
.meta{max-width:1080px;margin:0 auto;padding:0 24px 8px;color:#aeb6c9;font-size:14px;line-height:1.6}
.meta b{color:#e8eaf0}
main{max-width:1080px;margin:0 auto;padding:16px 24px 32px;display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px}
.card{background:#171b26;border:1px solid #262c3f;border-radius:12px;padding:16px 18px}
.card h2{font-size:17px;margin:0 0 4px}
.time{color:#8ea0ff;font-size:13px;font-weight:600;margin:0 0 10px}
.card h3{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:#7d8699;margin:12px 0 4px}
.card p{margin:0;font-size:14px;line-height:1.55}
code{display:block;background:#0d0f14;border:1px solid #232838;border-radius:8px;padding:8px 10px;font-size:12.5px;line-height:1.5;white-space:pre-wrap;word-break:break-word;color:#c9d4ff}
.neg code{color:#ffb3b3}
footer{max-width:1080px;margin:0 auto;padding:0 24px 36px;color:#69718a;font-size:12.5px}
"""


def _fmt(t: float) -> str:
    return f"{t:g}"


def board_to_html(board: dict) -> str:
    """Render a storyboard dict as one standalone HTML page (str)."""
    e = html.escape
    chips = "".join(
        f'<span class="chip">{label}: <b>{e(str(value))}</b></span>'
        for label, value in [
            ("Genre", board.get("genre", "")),
            ("Platform", board.get("platform", "")),
            ("Aspect", board.get("aspect_ratio", "")),
            ("Total", f"{board.get('total_seconds', '')}s"),
            ("Shots", len(board.get("shots", []))),
        ]
    )
    cards = []
    for s in board.get("shots", []):
        cards.append(
            '<section class="card">'
            f"<h2>Shot {s['index']} — {e(str(s['beat']))}</h2>"
            f'<p class="time">{_fmt(s["start"])}–{_fmt(s["end"])}s · {e(str(s["seconds"]))}s · {e(str(s["camera"]))}</p>'
            f"<h3>Visual prompt</h3><code>{e(str(s['visual_prompt']))}</code>"
            f'<div class="neg"><h3>Negative prompt</h3><code>{e(str(s["negative_prompt"]))}</code></div>'
            f"<h3>Voiceover (EN)</h3><p>{e(str(s['voiceover_en']))}</p>"
            f"<h3>Note</h3><p>{e(str(s['note']))}</p>"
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
        "<header>",
        f"<h1>🎬 Storyboard: {e(str(board.get('title', '')))}</h1>",
        f'<div class="chips">{chips}</div>',
        "</header>",
        '<div class="meta">'
        f"<p><b>Platform note:</b> {e(str(board.get('platform_note', '')))}</p>"
        f"<p><b>Music:</b> {e(str(board.get('music_direction', '')))}</p>"
        f"<p><b>Consistency lock:</b> {e(str(board.get('consistency_lock', '')))}</p>"
        "</div>",
        "<main>",
        *cards,
        "</main>",
        "<footer>Generated with PromptForge AI — local-first, zero dependencies. "
        "This page is fully self-contained: no external resources, works offline.</footer>",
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
