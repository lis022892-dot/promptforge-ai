"""Spec verification — claimed vs actual media specs (v2.0).

The six-school study's sharpest measurement: a viral prompt
claiming "15s, ultra-HD 4K, 30fps" produced a real 720×1280,
24fps, 10.11s file — all three specs silently ignored by the
model. ``verify_specs`` closes that loop on real files: probe
with ffprobe (read-only subprocess) and compare against what
was claimed, reporting every ignored spec.

``compare_specs`` is the pure comparison core (testable on
synthetic metadata); ``probe_media`` shells out to ffprobe and
degrades gracefully when ffprobe is missing.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path


def probe_media(path: str | Path) -> dict:
    """ffprobe a media file. Returns {ok, duration_seconds,
    width, height, fps, codec} or {ok: False, error}."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {"ok": False,
                "error": "ffprobe not found on PATH — install "
                         "ffmpeg to verify real files; "
                         "compare_specs still works on "
                         "synthetic metadata"}
    cmd = [ffprobe, "-v", "quiet", "-print_format", "json",
           "-show_format", "-show_streams", str(path)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "error": f"ffprobe failed: {exc}"}
    if proc.returncode != 0:
        return {"ok": False,
                "error": f"ffprobe exited {proc.returncode}: "
                         f"{proc.stderr.strip()[:200]}"}
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return {"ok": False, "error": f"ffprobe JSON unreadable: {exc}"}
    video = next((s for s in data.get("streams", [])
                  if s.get("codec_type") == "video"), None)
    if video is None:
        return {"ok": False, "error": "no video stream found"}
    fps = None
    rate = video.get("avg_frame_rate") or video.get("r_frame_rate")
    if rate:
        try:
            fps = float(Fraction(rate))
        except (ValueError, ZeroDivisionError):
            fps = None
    duration = None
    fmt = data.get("format") or {}
    if fmt.get("duration"):
        duration = float(fmt["duration"])
    elif video.get("duration"):
        duration = float(video["duration"])
    return {
        "ok": True,
        "duration_seconds": round(duration, 3) if duration else None,
        "width": video.get("width"),
        "height": video.get("height"),
        "fps": round(fps, 3) if fps else None,
        "codec": video.get("codec_name"),
    }


_RESOLUTION_CLAIMS = {
    "8k": (7680, 4320), "4k": (3840, 2160), "uhd": (3840, 2160),
    "1440p": (2560, 1440), "1080p": (1920, 1080),
    "720p": (1280, 720), "480p": (854, 480),
}


def parse_claimed(text: str) -> dict:
    """Parse a claim string like "15s 4K 30fps" / "15秒 超高清
    30帧" into {duration_seconds, min_height, fps}."""
    claimed: dict = {}
    low = str(text or "").lower()
    m = re.search(r"(\d+(?:\.\d+)?)\s?(?:s\b|sec|秒)", low)
    if m:
        claimed["duration_seconds"] = float(m.group(1))
    for name, (_w, h) in _RESOLUTION_CLAIMS.items():
        if name in low:
            claimed["min_height"] = h
            claimed["resolution_claim"] = name.upper()
            break
    if "超高清" in low and "min_height" not in claimed:
        claimed["min_height"] = 2160
        claimed["resolution_claim"] = "4K（超高清）"
    m = re.search(r"(\d+(?:\.\d+)?)\s?(?:fps|帧)", low)
    if m:
        claimed["fps"] = float(m.group(1))
    m = re.search(r"(\d{3,4})\s?[x×]\s?(\d{3,4})", low)
    if m:
        claimed["width"] = int(m.group(1))
        claimed["height"] = int(m.group(2))
        claimed["min_height"] = min(int(m.group(1)), int(m.group(2)))
    return claimed


def compare_specs(actual: dict, claimed: dict,
                  duration_tolerance: float = 0.6,
                  fps_tolerance: float = 0.6) -> dict:
    """Compare probed specs against claims. A claim counts as
    honoured when the actual value meets it (duration within
    tolerance, fps within tolerance, short side ≥ claimed
    height). Returns per-spec verdicts + the ignored list."""
    checks = []
    ignored = []

    def verdict(spec: str, claimed_v, actual_v, honoured: bool,
                note: str) -> None:
        checks.append({"spec": spec, "claimed": claimed_v,
                       "actual": actual_v, "honoured": honoured,
                       "note": note})
        if not honoured:
            ignored.append(spec)

    if claimed.get("duration_seconds") is not None:
        c = float(claimed["duration_seconds"])
        a = actual.get("duration_seconds")
        ok = a is not None and abs(a - c) <= duration_tolerance
        verdict("duration", c, a, ok,
                f"claimed {c:g}s, actual {a}s" if a is not None
                else "duration unknown")
    if claimed.get("fps") is not None:
        c = float(claimed["fps"])
        a = actual.get("fps")
        ok = a is not None and abs(a - c) <= fps_tolerance
        verdict("fps", c, a, ok,
                f"claimed {c:g}fps, actual {a}fps" if a is not None
                else "fps unknown")
    min_h = claimed.get("min_height")
    if min_h is not None:
        w, h = actual.get("width"), actual.get("height")
        short = min(w, h) if w and h else None
        ok = short is not None and short >= int(min_h)
        label = claimed.get("resolution_claim") or f"{min_h}p"
        verdict("resolution", label,
                f"{w}×{h}" if w and h else None, ok,
                f"claimed {label} (short side ≥{min_h}), actual "
                f"{w}×{h}" if w and h else "resolution unknown")
    return {
        "ok": not ignored,
        "checks": checks,
        "ignored": ignored,
        "actual": {k: actual.get(k) for k in
                   ("duration_seconds", "width", "height", "fps",
                    "codec")},
        "claimed": claimed,
    }


def verify_specs(path: str | Path, claimed) -> dict:
    """Probe ``path`` and compare against ``claimed`` (a claim
    string like "15s 4K 30fps" or a dict from parse_claimed)."""
    actual = probe_media(path)
    if not actual.get("ok"):
        return {"ok": False, "file": str(path),
                "error": actual.get("error"), "ignored": [],
                "checks": []}
    claim_dict = parse_claimed(claimed) if isinstance(claimed, str) \
        else dict(claimed or {})
    report = compare_specs(actual, claim_dict)
    report["file"] = str(path)
    if report["ignored"]:
        report["summary"] = (
            f"{len(report['ignored'])} claimed spec(s) ignored "
            f"by the model: {', '.join(report['ignored'])} — "
            f"actual file is {report['actual']}")
    else:
        report["summary"] = "all claimed specs honoured"
    return report


def format_verify_report(report: dict) -> str:
    lines = [f"verify-specs: {report.get('file', '?')}"]
    if report.get("error"):
        lines.append(f"  error: {report['error']}")
        return "\n".join(lines)
    for check in report.get("checks", []):
        mark = "OK " if check["honoured"] else "IGNORED"
        lines.append(f"  [{mark}] {check['spec']}: {check['note']}")
    lines.append(f"  {report.get('summary', '')}")
    return "\n".join(lines)
