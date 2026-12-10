"""Replication pack builder: measure a reference video, then translate
the measurements into a generation-ready prompt pack.

Method (learned 2026-12-10 from a public replication workflow write-up;
all code here is original): never let the model guess the prompt.
Measure hard numbers first (probe, scene cuts, motion series, beat
peaks), then write physical instructions from those numbers:

* composition is pinned with percentage coordinates read off a 10%
  grid, always in viewer perspective, plus one constant anchor;
* prompts route by shot scale: a single-shot close-up of at most
  10 s takes the micro-physiology template (dense bodily detail),
  anything full-body / multi-shot / segmented takes the strong-verb
  template (weight on actions and cuts, continuation sentence from
  segment 2 on);
* the sound layer is a required field — a pack without one is an
  error, never a silent default;
* every output filename is ASCII-linted (non-ASCII reference names
  are rejected upstream with HTTP 400).

Measurement helpers shell out to ffmpeg/ffprobe when available; the
pack builder itself is pure logic over a measurements dict, so it can
also consume measurements produced elsewhere (e.g. the Forge
replication station) via ``--measurements``.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

from .cinematic import ascii_ref_name, build_cinematic_prompt
from .dialects import TARGETS as MODEL_TARGETS
from .dialects import validate_prompt_text
from .specs import probe_media

MAX_SEGMENT_SECONDS = 10.0
MICRO_MAX_SECONDS = 10.0

TRACK_MICRO = "micro_physiology"
TRACK_STRONG = "strong_verb"

# Physiology-order phrasing for head turns: eyes lead, hair lags.
PHYSIOLOGY_ORDER = (
    "gaze shifts first, eyelids follow, then the head turns, "
    "shoulders and neck trail behind, hair settles last with a "
    "visible lag"
)

NEGATIVE_CONSTRAINTS = (
    "no readable text anywhere, no logos, no watermark, no sticker "
    "overlay, no extra fingers, no morphing faces, no mirror "
    "reflections of the subject, no small handbag props, no plastic "
    "skin, no frozen pose"
)


# ------------------------------------------------------------------
# measurement (ffmpeg/ffprobe wrappers; all degrade to notes, never
# fabricate numbers)
# ------------------------------------------------------------------

def _run(cmd: list[str], timeout: int = 180) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True,
                          timeout=timeout)


def scene_cuts(path: str | Path, threshold: float = 0.4) -> list[float]:
    """Hard-cut timestamps via ffmpeg scene detection."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return []
    proc = _run([ffmpeg, "-hide_banner", "-i", str(path),
                 "-vf", f"select='gt(scene,{threshold})',showinfo",
                 "-f", "null", "-"])
    cuts = []
    for m in re.finditer(r"pts_time:([0-9.]+)", proc.stderr):
        t = round(float(m.group(1)), 3)
        if t > 0.05:
            cuts.append(t)
    return sorted(set(cuts))


def motion_series(path: str | Path, fps: float = 2.0) -> list[dict]:
    """Mean absolute frame difference per 1/fps bin (YAVG of the
    difference frame). Used to place segment splits at motion minima
    instead of action apexes."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return []
    proc = _run([ffmpeg, "-hide_banner", "-i", str(path),
                 "-vf", (f"fps={fps},tblend=all_mode=difference,"
                         "signalstats,metadata=print"),
                 "-f", "null", "-"])
    series: list[dict] = []
    pending_t = None
    for line in proc.stderr.splitlines():
        m = re.search(r"pts_time:([0-9.]+)", line)
        if m:
            pending_t = float(m.group(1))
            continue
        m = re.search(r"lavfi\.signalstats\.YAVG=([0-9.]+)", line)
        if m and pending_t is not None:
            series.append({"t": round(pending_t, 3),
                           "motion": round(float(m.group(1)), 3)})
            pending_t = None
    return series


def _wav_samples(wav_path: Path) -> tuple[list[float], int]:
    with wave.open(str(wav_path), "rb") as wf:
        rate = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
        width = wf.getsampwidth()
        channels = wf.getnchannels()
    if width != 2:
        return [], rate
    ints = struct.unpack(f"<{len(frames) // 2}h", frames)
    if channels > 1:
        ints = ints[::channels]
    return [v / 32768.0 for v in ints], rate


def _beat_analysis_stdlib(samples: list[float], rate: int) -> dict:
    """Onset-envelope beat analysis with no third-party deps:
    RMS envelope -> positive-difference onset curve -> autocorrelation
    tempo in 40-200 BPM -> onset peaks with dB levels."""
    if not samples or rate <= 0:
        return {"bpm": None, "peaks": [], "engine": "stdlib",
                "note": "no audio samples"}
    hop = max(1, rate // 100)  # 10 ms
    env: list[float] = []
    for i in range(0, len(samples) - hop, hop):
        window = samples[i:i + hop]
        env.append(math.sqrt(sum(v * v for v in window) / hop))
    onset = [0.0] + [max(0.0, env[i] - env[i - 1])
                     for i in range(1, len(env))]
    # autocorrelation tempo
    min_lag = int(60 / 200 * 100)   # 200 BPM -> 30 frames
    max_lag = int(60 / 40 * 100)    # 40 BPM -> 150 frames
    best_lag, best_score = None, -1.0
    mean_onset = sum(onset) / len(onset)
    centered = [v - mean_onset for v in onset]
    for lag in range(min_lag, min(max_lag, len(onset) - 1)):
        score = sum(centered[i] * centered[i + lag]
                    for i in range(len(onset) - lag))
        if score > best_score:
            best_lag, best_score = lag, score
    bpm = round(60 * 100 / best_lag, 1) if best_lag else None
    # onset peaks above mean + 1.5 sigma, min distance 0.25 s
    var = sum((v - mean_onset) ** 2 for v in onset) / len(onset)
    threshold = mean_onset + 1.5 * math.sqrt(var)
    peaks: list[dict] = []
    last = -100
    for i in range(1, len(onset) - 1):
        if (onset[i] > threshold and onset[i] >= onset[i - 1]
                and onset[i] >= onset[i + 1] and i - last >= 25):
            rms = env[i] if env[i] > 0 else 1e-6
            peaks.append({"t": round(i * hop / rate, 3),
                          "db": round(20 * math.log10(rms), 1)})
            last = i
    return {"bpm": bpm, "peaks": peaks, "engine": "stdlib"}


def _beat_analysis_librosa(wav_path: Path) -> dict | None:
    try:
        import librosa  # optional; the stdlib path is the fallback
    except ImportError:
        return None
    try:
        y, sr = librosa.load(str(wav_path), sr=16000, mono=True)
        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        onset = librosa.onset.onset_strength(y=y, sr=sr)
        times = librosa.times_like(onset, sr=sr)
        peak_idx = librosa.util.peak_pick(
            onset, pre_max=3, post_max=3, pre_avg=10, post_avg=10,
            delta=float(onset.mean() + 0.5 * onset.std()), wait=8)
        peaks = []
        for idx in peak_idx:
            t = float(times[idx])
            lo = max(0, int(t * sr) - sr // 20)
            hi = min(len(y), int(t * sr) + sr // 20)
            rms = float((y[lo:hi] ** 2).mean() ** 0.5) if hi > lo else 1e-6
            peaks.append({"t": round(t, 3),
                          "db": round(20 * math.log10(max(rms, 1e-6)), 1)})
        bpm_val = float(tempo[0]) if hasattr(tempo, "__len__") else float(tempo)
        return {"bpm": round(bpm_val, 1), "peaks": peaks,
                "engine": "librosa"}
    except Exception:  # analysis must never take the pack down
        return None


def audio_analysis(path: str | Path) -> dict:
    """Extract a 16 kHz mono WAV and measure BPM + strong-beat peaks."""
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        return {"has_audio": False, "bpm": None, "peaks": [],
                "engine": "none", "note": "ffmpeg/ffprobe not on PATH"}
    probe = _run([ffprobe, "-v", "quiet", "-select_streams", "a",
                  "-show_entries", "stream=codec_type",
                  "-of", "csv=p=0", str(path)])
    if "audio" not in probe.stdout:
        return {"has_audio": False, "bpm": None, "peaks": [],
                "engine": "none", "note": "no audio stream"}
    with tempfile.TemporaryDirectory() as tmp:
        wav_path = Path(tmp) / "audio_16k.wav"
        proc = _run([ffmpeg, "-hide_banner", "-y", "-i", str(path),
                     "-vn", "-ac", "1", "-ar", "16000",
                     str(wav_path)])
        if proc.returncode != 0 or not wav_path.exists():
            return {"has_audio": True, "bpm": None, "peaks": [],
                    "engine": "none",
                    "note": "audio extraction failed"}
        result = _beat_analysis_librosa(wav_path)
        if result is None:
            samples, rate = _wav_samples(wav_path)
            result = _beat_analysis_stdlib(samples, rate)
    result["has_audio"] = True
    return result


def measure_video(path: str | Path) -> dict:
    """Full measurement pass over a reference video."""
    probe = probe_media(path)
    if not probe.get("ok"):
        raise ValueError(f"cannot probe {path}: {probe.get('error')}")
    cuts = scene_cuts(path)
    motion = motion_series(path)
    audio = audio_analysis(path)
    duration = float(probe["duration_seconds"] or 0)
    seams = soft_seam_candidates(motion, duration)
    return {
        "source": str(path),
        "probe": probe,
        "scene_cuts": cuts,
        "soft_seams": seams,
        "single_shot": len(cuts) == 0 and len(seams) == 0,
        "motion_series": motion,
        "audio": audio,
    }


# ------------------------------------------------------------------
# segmentation + routing (pure logic)
# ------------------------------------------------------------------

def soft_seam_candidates(motion: list[dict],
                         duration: float) -> list[float]:
    """Dissolve/xfade seams are invisible to scene detection (the
    change is spread over many frames). In the motion series they
    read as a dip followed by a spike: the blend suppresses frame
    difference, then the new shot's motion lands. Conservative
    rule: a bin at >=3x the previous bin where the previous bin
    sits below 60% of the series median."""
    if len(motion) < 4:
        return []
    vals = sorted(m["motion"] for m in motion)
    median = vals[len(vals) // 2]
    seams = []
    for i in range(1, len(motion)):
        prev, cur = motion[i - 1], motion[i]
        if (cur["t"] > 1.0 and cur["t"] < duration - 1.0
                and prev["motion"] <= 0.6 * median
                and cur["motion"] >= 3 * max(prev["motion"], 0.1)):
            seams.append(cur["t"])
    return seams


def _motion_min_split(start: float, end: float,
                      motion: list[dict],
                      max_len: float = MAX_SEGMENT_SECONDS) -> float:
    """Lowest-motion split point in the back half of the allowed
    window [start+max_len/2, start+max_len] — segments fill toward
    max_len instead of fragmenting at the first quiet bin.
    Midpoint when no motion data covers the window."""
    lo = start + max_len * 0.5
    hi = min(start + max_len, end - 1.0)
    candidates = [m for m in motion if lo <= m["t"] <= hi]
    if not candidates:
        candidates = [m for m in motion
                      if start + 2.0 <= m["t"] <= end - 2.0]
    if not candidates:
        return round((start + end) / 2, 3)
    return min(candidates, key=lambda m: m["motion"])["t"]


def plan_segments(duration: float, cuts: list[float],
                  motion: list[dict] | None = None,
                  max_len: float = MAX_SEGMENT_SECONDS) -> list[dict]:
    """Split [0, duration] at scene cuts first, then split any
    over-length shot at its motion minimum (never at an action apex)
    until every segment is <= max_len."""
    motion = motion or []
    bounds = [0.0] + sorted(c for c in cuts if 0 < c < duration) \
        + [round(duration, 3)]
    raw = [(bounds[i], bounds[i + 1], "scene_cut" if i > 0 else "start")
           for i in range(len(bounds) - 1)]
    segments: list[dict] = []

    def emit(start: float, end: float, reason: str) -> None:
        if end - start <= max_len + 1e-9:
            segments.append({"start": round(start, 3),
                             "end": round(end, 3),
                             "duration": round(end - start, 3),
                             "cut_reason": reason})
            return
        split = _motion_min_split(start, end, motion)
        emit(start, split, reason)
        emit(split, end, "motion_minimum")

    for start, end, reason in raw:
        emit(start, end, reason)
    for i, seg in enumerate(segments):
        seg["index"] = i + 1
    return segments


def route_track(duration: float, cuts: list[float],
                scale: str = "auto") -> dict:
    """Dual-track routing by shot scale.

    micro_physiology: <=10 s, single shot, close-up (or auto with a
    single shot — flagged as an assumption to override).
    strong_verb: full-body, multi-shot, or anything segmented."""
    if scale not in ("auto", "close", "full"):
        raise ValueError(f"scale must be auto/close/full, got {scale!r}")
    single = len(cuts) == 0
    if duration <= MICRO_MAX_SECONDS and single and scale != "full":
        note = ("single-shot close-up within 10 s"
                if scale == "close" else
                "single shot within 10 s; close-up assumed — "
                "pass --scale full if the subject is full-body")
        return {"track": TRACK_MICRO, "reason": note,
                "char_budget": "1200-3500 chars, dense micro detail"}
    reasons = []
    if duration > MICRO_MAX_SECONDS:
        reasons.append(f"duration {duration:.2f}s exceeds 10 s")
    if not single:
        reasons.append(f"{len(cuts)} scene cut(s) detected")
    if scale == "full":
        reasons.append("full-body framing")
    return {"track": TRACK_STRONG,
            "reason": "; ".join(reasons) or "segmented material",
            "char_budget": "500-1200 chars per segment, weight on "
                           "verbs and cuts"}


# ------------------------------------------------------------------
# pack building
# ------------------------------------------------------------------

def coordinates_template() -> dict:
    """Blank 10%-grid coordinate sheet. Percentages are read off the
    gridded keyframe in viewer perspective (frame-left = viewer's
    left)."""
    return {
        "perspective": "viewer (frame-left is the viewer's left)",
        "grid_step_pct": 10,
        "head_top_pct": {"x": None, "y": None},
        "left_eye_pct": {"x": None, "y": None},
        "right_eye_pct": {"x": None, "y": None},
        "anchor": {"name": None, "x_pct": None, "y_pct": None,
                   "note": "one constant visible anchor (e.g. a "
                           "strap or collar edge) pinned across "
                           "every segment to stop drift"},
        "shadow_side": None,
        "imperfections": [],
    }


def _aspect_of(probe: dict) -> str:
    w, h = probe.get("width"), probe.get("height")
    if w and h:
        return "9:16" if h > w else "16:9"
    return "16:9"


def _derive_sound_layer(audio: dict) -> str:
    if not audio.get("has_audio"):
        return ""
    bpm = audio.get("bpm")
    peaks = audio.get("peaks") or []
    parts = ["production audio only, no added score"]
    if bpm:
        parts.append(f"reference track measured at {bpm} BPM; "
                     "generate with a same-BPM placeholder and lay "
                     "the original track back aligned to the first "
                     "strong beat")
    if peaks:
        parts.append(
            f"{len(peaks)} measured strong-beat peaks are listed "
            "per segment in the Beats line; accents land on them")
    parts.append("quiet passages keep room tone and breathing; "
                 "never digital silence")
    return "; ".join(parts)


def _segment_prompt(seg: dict, track: str, base_prompt: str,
                    coordinates: dict, sound_layer: str,
                    peaks: list[dict], bpm) -> str:
    seg_peaks = [p for p in peaks
                 if seg["start"] <= p["t"] < seg["end"]]
    coord_bits = []
    for key, label in (("head_top_pct", "head top"),
                       ("left_eye_pct", "viewer-left eye"),
                       ("right_eye_pct", "viewer-right eye")):
        point = coordinates.get(key) or {}
        if point.get("x") is not None and point.get("y") is not None:
            coord_bits.append(
                f"{label} at {point['x']}% across, {point['y']}% down")
    anchor = coordinates.get("anchor") or {}
    if anchor.get("name"):
        coord_bits.append(
            f"anchor '{anchor['name']}' pinned at "
            f"{anchor.get('x_pct')}% across, {anchor.get('y_pct')}% "
            "down in every frame")
    coord_text = ("; ".join(coord_bits) if coord_bits else
                  "composition coordinates to be read off the 10% "
                  "grid sheet before generation (viewer perspective)")
    beat_text = ("no measured strong beats inside this segment"
                 if not seg_peaks else
                 "land action accents on the measured strong beats: "
                 + ", ".join(f"{p['t']:.2f}s" for p in seg_peaks))
    if bpm:
        beat_text += f" (track tempo {bpm} BPM)"
    lines = [
        base_prompt.rstrip(),
        "",
        "Replication lock (measured from the reference):",
        f"- Frame 0 lock: the first frame must match the reference "
        f"frame at {seg['start']:.2f}s exactly (pose, gaze, "
        "framing); generation continues from that frozen state.",
        f"- Exact timing: this segment covers "
        f"{seg['start']:.2f}s-{seg['end']:.2f}s "
        f"({seg['duration']:.2f}s); do not stretch or compress.",
        f"- Coordinates (viewer perspective): {coord_text}.",
        f"- Movement order: {PHYSIOLOGY_ORDER}.",
        f"- Sound layer (required): {sound_layer}.",
        f"- Beats: {beat_text}.",
        f"- Negative constraints: {NEGATIVE_CONSTRAINTS}.",
    ]
    if track == TRACK_MICRO:
        lines.append(
            "- Micro-physiology detail: uneven blink timing, "
            "subtle breathing rise in the shoulders, skin sheen "
            "shifts with head angle, shadow-side falloff kept "
            "asymmetric, fine film grain in the shadows, slight "
            "motion smear on fast micro-movements.")
    if seg["index"] > 1:
        lines.append(
            "- Continuation: this segment resumes from the exact "
            "final frame state of the previous segment (same pose, "
            "same gaze direction, same light) and continues the "
            "motion without a reset.")
    return "\n".join(lines)


def build_pack(measurements: dict, *, idea: str = "",
               subject: str = "", genre: str = "healing",
               sound_layer: str | None = None,
               coordinates: dict | None = None,
               scale: str = "auto",
               model_target: str = "none") -> dict:
    """Measurements -> replication prompt pack.

    Raises ValueError when no sound layer can be established: the
    sound layer is a required field, and a silent pack is a bug,
    not a default."""
    probe = measurements["probe"]
    duration = float(probe["duration_seconds"])
    hard_cuts = list(measurements.get("scene_cuts") or [])
    soft_seams = list(measurements.get("soft_seams") or [])
    cuts = sorted(set(hard_cuts) | set(soft_seams))
    motion = list(measurements.get("motion_series") or [])
    audio = dict(measurements.get("audio") or {})
    if sound_layer is None:
        sound_layer = _derive_sound_layer(audio)
    if not sound_layer or not sound_layer.strip():
        raise ValueError(
            "sound layer is required: the reference has no usable "
            "audio measurements and no --sound text was given. "
            "State the sound layer explicitly (even a quiet clip "
            "needs room tone / breathing / no-music wording).")
    routing = route_track(duration, cuts, scale)
    segments = plan_segments(duration, cuts, motion)
    coords = coordinates or coordinates_template()
    aspect = _aspect_of(probe)
    peaks = audio.get("peaks") or []
    bpm = audio.get("bpm")
    pack_segments = []
    warnings: list[str] = []
    for seg in segments:
        base = build_cinematic_prompt(
            idea or "replicate the reference shot faithfully",
            genre=genre,
            duration=max(1, round(seg["duration"])),
            aspect=aspect,
            character=subject or None)
        prompt = _segment_prompt(seg, routing["track"], base, coords,
                                 sound_layer, peaks, bpm)
        if model_target != "none":
            warnings.extend(
                f"segment {seg['index']}: {w}" for w in
                validate_prompt_text(prompt, model_target,
                                     duration=round(seg["duration"])))
        pack_segments.append({**seg, "prompt": prompt})
    first_beat = peaks[0]["t"] if peaks else 0.0
    pack = {
        "kind": "replication_pack",
        "source": measurements.get("source"),
        "probe": probe,
        "scene_cuts": hard_cuts,
        "soft_seams": soft_seams,
        "single_shot": len(cuts) == 0,
        "routing": routing,
        "coordinates": coords,
        "audio": {"has_audio": bool(audio.get("has_audio")),
                  "bpm": bpm, "peaks": peaks,
                  "engine": audio.get("engine")},
        "sound_layer": sound_layer,
        "segments": pack_segments,
        "stitch": stitch_commands(len(pack_segments), first_beat),
        "expectations": (
            "native generation ceiling is 720p/24fps on the "
            "reference platform class; do not prompt for 4K60 — "
            "upscale afterwards if needed"),
        "warnings": warnings,
    }
    return pack


def stitch_commands(segment_count: int, first_beat: float) -> dict:
    """ffmpeg concat (re-encode libx264 CRF18 + AAC) and the
    lay-the-original-track-back command aligned to the first
    strong beat."""
    list_lines = "\n".join(f"file 'seg_{i:02d}.mp4'"
                           for i in range(1, segment_count + 1))
    concat = (
        "ffmpeg -f concat -safe 0 -i segments.txt "
        "-c:v libx264 -crf 18 -pix_fmt yuv420p -r 24 "
        "-c:a aac -b:a 160k replicated.mp4")
    if first_beat > 0:
        align = (
            "ffmpeg -i replicated.mp4 -i original_track.wav "
            f"-filter_complex \"[1:a]atrim=start={first_beat:.3f},"
            "asetpts=PTS-STARTPTS[a]\" -map 0:v -map \"[a]\" "
            "-c:v copy -c:a aac -shortest replicated_final.mp4")
    else:
        align = (
            "ffmpeg -i replicated.mp4 -i original_track.wav "
            "-map 0:v -map 1:a -c:v copy -c:a aac -shortest "
            "replicated_final.mp4")
    return {"segments_list": list_lines, "concat": concat,
            "audio_align": align, "first_beat_seconds": first_beat}


def ascii_lint(names: list[str]) -> dict:
    """Force ASCII output names; report every rename."""
    renames = {}
    clean = []
    for name in names:
        fixed = ascii_ref_name(name)
        clean.append(fixed)
        if fixed != name:
            renames[name] = fixed
    return {"names": clean, "renames": renames}


def render_markdown(pack: dict) -> str:
    probe = pack["probe"]
    routing = pack["routing"]
    audio = pack["audio"]
    lines = [
        "# Replication pack",
        "",
        f"- Source: `{pack.get('source')}`",
        f"- Measured: {probe.get('width')}x{probe.get('height')} "
        f"@ {probe.get('fps')} fps, "
        f"{probe.get('duration_seconds')}s, {probe.get('codec')}",
        f"- Scene cuts: {pack['scene_cuts'] or 'none'}; "
        f"soft (dissolve) seams: {pack.get('soft_seams') or 'none'}"
        + (" (single shot)" if pack["single_shot"] else ""),
        f"- Track: **{routing['track']}** — {routing['reason']}",
        f"- Prompt budget: {routing['char_budget']}",
        f"- Audio: BPM {audio.get('bpm')} "
        f"(engine {audio.get('engine')}), "
        f"{len(audio.get('peaks') or [])} strong-beat peaks",
        f"- Sound layer: {pack['sound_layer']}",
        f"- Expectation: {pack['expectations']}",
        "",
        "## Segments",
        "",
    ]
    for seg in pack["segments"]:
        lines += [
            f"### Segment {seg['index']} — "
            f"{seg['start']:.2f}s to {seg['end']:.2f}s "
            f"({seg['duration']:.2f}s, cut: {seg['cut_reason']})",
            "",
            "```text",
            seg["prompt"],
            "```",
            "",
        ]
    lines += [
        "## Stitch",
        "",
        "segments.txt:",
        "",
        "```text",
        pack["stitch"]["segments_list"],
        "```",
        "",
        "```bash",
        pack["stitch"]["concat"],
        pack["stitch"]["audio_align"],
        "```",
        "",
        "## Coordinates (fill from the 10% grid sheet)",
        "",
        "```json",
        json.dumps(pack["coordinates"], ensure_ascii=False, indent=2),
        "```",
    ]
    if pack["warnings"]:
        lines += ["", "## Dialect warnings", ""]
        lines += [f"- {w}" for w in pack["warnings"]]
    return "\n".join(lines) + "\n"
