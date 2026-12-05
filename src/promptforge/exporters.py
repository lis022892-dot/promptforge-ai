"""Export a storyboard to production formats: SRT subtitles and CSV shot list."""
from __future__ import annotations

import csv
import io


def _ts(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def to_srt(board: dict) -> str:
    blocks = []
    for s in board["shots"]:
        blocks.append(f"{s['index']}\n{_ts(s['start'])} --> {_ts(s['end'])}\n{s['voiceover_en']}\n")
    return "\n".join(blocks)


def to_csv(board: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["shot", "beat", "start_s", "end_s", "seconds", "camera", "visual_prompt", "negative_prompt", "voiceover_en", "note"])
    for s in board["shots"]:
        w.writerow([s["index"], s["beat"], s["start"], s["end"], s["seconds"], s["camera"], s["visual_prompt"], s["negative_prompt"], s["voiceover_en"], s["note"]])
    return buf.getvalue()
