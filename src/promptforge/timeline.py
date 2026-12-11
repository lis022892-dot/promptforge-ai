"""Frame-window timeline layer (v2.5) — shots and beats as frame
windows, interpolate five-tuples, channel-key camera timelines.

Method note: the frame-as-function model — a shot is a time
window {from_frame, duration_frames}, beats are nested
sub-windows, motion is interpolate(frame, in, out, {easing,
extrapolate}), and springs are measured before they are
scheduled — follows Remotion's published model (remotion-dev/
remotion). Remotion's licence forbids redistributing derivatives,
so this is method only: zero code, zero dependency, every
function written here from the specification. The channel-key
timeline ({t, yaw, pitch, roll, zoom-log, focus, apart, ease},
ease-into-key, t=0 completeness, whip-keeps-length retiming)
follows annnguyentt/anatomy-reveal-skill (MIT).

Why a new module instead of motion.py: motion.py owns the timing
*vocabulary* (easings, springs, budgets); this module owns the
frame *domain* (windows, interpolation evaluation, channel
keys). motion.lint_motion delegates timeline fields here.
"""
from __future__ import annotations

import math

from .motion import easing_value, resolve_easing, spring_settle_frames

DEFAULT_FPS = 24
EXTRAPOLATE_MODES = ("clamp", "extend", "wrap", "identity")
CHANNELS = ("yaw", "pitch", "roll", "zoom", "focus",
            "pan_x", "pan_y", "apart")
LOG_CHANNELS = ("zoom",)


def _warn(rule: str, message: str, fix: str,
          level: str = "warning") -> dict:
    return {"level": level, "rule": rule, "message": message,
            "fix": fix}


def frame_window(seconds: float, fps: float = DEFAULT_FPS,
                 from_frame: int = 0) -> dict:
    """A shot's frame window from its duration in seconds."""
    if seconds <= 0:
        raise ValueError(f"seconds must be positive, got {seconds}")
    if fps <= 0:
        raise ValueError(f"fps must be positive, got {fps}")
    return {"fps": fps, "from_frame": int(from_frame),
            "duration_frames": max(1, round(seconds * fps)),
            "seconds": float(seconds)}


def shot_windows(board_or_shots, fps: float = DEFAULT_FPS) -> list[dict]:
    """Frame windows for every shot, chained end to end (the
    Sequence model: windows abut, nothing renders outside its
    window). Uses each shot's start/seconds when present."""
    shots = (board_or_shots.get("shots", [])
             if isinstance(board_or_shots, dict)
             else list(board_or_shots))
    windows: list[dict] = []
    cursor = 0
    for i, s in enumerate(shots):
        if not isinstance(s, dict):
            continue
        seconds = float(s.get("seconds", 0) or 0)
        if seconds <= 0 and s.get("end") is not None:
            seconds = float(s["end"]) - float(s.get("start", 0))
        if seconds <= 0:
            seconds = 1.0
        # Chain by cursor so windows abut exactly; a shot's own
        # start is honoured only when it marks a real gap
        # (>1 frame off the chain — sub-frame rounding of
        # cumulative seconds must not open overlaps).
        start_frame = cursor
        if s.get("start") is not None:
            declared = round(float(s["start"]) * fps)
            if abs(declared - cursor) > 1:
                start_frame = declared
        win = frame_window(seconds, fps, start_frame)
        win["shot"] = s.get("index", i + 1)
        windows.append(win)
        cursor = win["from_frame"] + win["duration_frames"]
    return windows


def validate_beat_windows(windows, shot_frames: int) -> list[dict]:
    """Beat sub-windows inside one shot: no overlaps, the sum
    fits the shot, gaps are reported (a gap is dead time the
    beat discipline must account for)."""
    findings: list[dict] = []
    if not isinstance(windows, (list, tuple)):
        return [_warn("timeline.beat-windows",
                      "beat_windows is not a list",
                      "pass [{from_frame, duration_frames}, ...]")]
    spans = []
    for i, w in enumerate(windows):
        if not isinstance(w, dict):
            findings.append(_warn(
                "timeline.beat-windows",
                f"beat window {i} is not a dict",
                "each beat window is {from_frame, duration_frames}"))
            continue
        start = w.get("from_frame", 0)
        dur = w.get("duration_frames", 0)
        if not isinstance(start, (int, float)) \
                or not isinstance(dur, (int, float)) or dur <= 0:
            findings.append(_warn(
                "timeline.beat-windows",
                f"beat window {i} has no positive duration_frames",
                "give every beat a positive frame duration"))
            continue
        spans.append((float(start), float(start) + float(dur), i))
    spans.sort()
    total = sum(end - start for start, end, _ in spans)
    for (s1, e1, i1), (s2, e2, i2) in zip(spans, spans[1:]):
        if s2 < e1:
            findings.append(_warn(
                "timeline.beat-overlap",
                f"beat windows {i1} and {i2} overlap "
                f"({s1:g}-{e1:g} vs {s2:g}-{e2:g} frames) — two "
                "beats claim the same frames",
                "abut the windows: the next beat starts where "
                "the previous ends"))
        elif s2 > e1:
            findings.append(_warn(
                "timeline.beat-gap",
                f"gap of {s2 - e1:g} frames between beat windows "
                f"{i1} and {i2} — unassigned time inside the shot",
                "assign the gap to a beat (a hold, a breath) or "
                "close it", level="info"))
    if total > shot_frames:
        findings.append(_warn(
            "timeline.beat-overflow",
            f"beat windows total {total:g} frames but the shot "
            f"is {shot_frames} frames — beats overrun the cut",
            "shrink beats to fit, or lengthen the shot"))
    if spans and spans[-1][1] > shot_frames:
        findings.append(_warn(
            "timeline.beat-overflow",
            f"last beat window ends at frame {spans[-1][1]:g}, "
            f"past the shot's {shot_frames} frames",
            "end the last beat at or before the shot's last frame"))
    return findings


def interpolate_spec(property: str, input_range, output_range,
                     easing: str = "ease-out",
                     extrapolate: str = "clamp",
                     extrapolate_left: str | None = None,
                     extrapolate_right: str | None = None) -> dict:
    """An interpolate five-tuple: {property, input, output,
    easing, extrapolate}. Input frames strictly increase;
    output values pair 1:1 (multi-segment in one spec)."""
    spec = {"property": str(property),
            "input": [float(v) for v in input_range],
            "output": [float(v) for v in output_range],
            "easing": str(easing),
            "extrapolate": str(extrapolate)}
    if extrapolate_left:
        spec["extrapolate_left"] = str(extrapolate_left)
    if extrapolate_right:
        spec["extrapolate_right"] = str(extrapolate_right)
    problems = validate_interpolate(spec)
    errors = [p for p in problems if p["level"] == "error"]
    if errors:
        raise ValueError(errors[0]["message"])
    return spec


def validate_interpolate(spec) -> list[dict]:
    findings: list[dict] = []
    if not isinstance(spec, dict):
        return [_warn("timeline.interpolate",
                      "interpolate spec is not a dict",
                      "pass {property, input, output, easing, "
                      "extrapolate}", level="error")]
    if not str(spec.get("property", "")).strip():
        findings.append(_warn(
            "timeline.interpolate",
            "interpolate spec names no property",
            "name the animated property (opacity, scale, yaw...)",
            level="error"))
    inp = spec.get("input")
    out = spec.get("output")
    if not isinstance(inp, (list, tuple)) or len(inp) < 2 \
            or not isinstance(out, (list, tuple)) \
            or len(out) != len(inp):
        findings.append(_warn(
            "timeline.interpolate",
            "input/output ranges must pair up with at least two "
            "stops each",
            "give input [f0, f1, ...] and output [v0, v1, ...] "
            "of equal length", level="error"))
        return findings
    if any(b <= a for a, b in zip(inp, inp[1:])):
        findings.append(_warn(
            "timeline.interpolate",
            "input frames must strictly increase",
            "sort the stops and merge duplicates", level="error"))
    for side in ("extrapolate", "extrapolate_left",
                 "extrapolate_right"):
        mode = spec.get(side)
        if mode is not None and mode not in EXTRAPOLATE_MODES:
            findings.append(_warn(
                "timeline.interpolate",
                f"{side} {mode!r} is not one of {EXTRAPOLATE_MODES}",
                "clamp holds the end value, extend continues the "
                "slope, wrap loops, identity returns the frame",
                level="error"))
    easing = spec.get("easing")
    if easing is not None:
        try:
            resolve_easing(str(easing))
        except ValueError as exc:
            findings.append(_warn(
                "timeline.interpolate", str(exc),
                "use a table easing or a GSAP-style name",
                level="error"))
    return findings


def evaluate_interpolate(spec: dict, frame: float) -> float:
    """The property value at a frame: eased interpolation inside
    the range, the extrapolate strategy outside it."""
    problems = validate_interpolate(spec)
    errors = [p for p in problems if p["level"] == "error"]
    if errors:
        raise ValueError(errors[0]["message"])
    inp = [float(v) for v in spec["input"]]
    out = [float(v) for v in spec["output"]]
    frame = float(frame)
    left = spec.get("extrapolate_left", spec.get("extrapolate", "clamp"))
    right = spec.get("extrapolate_right", spec.get("extrapolate", "clamp"))
    if frame < inp[0]:
        if left == "identity":
            return frame
        if left == "extend":
            slope = (out[1] - out[0]) / (inp[1] - inp[0])
            return out[0] + slope * (frame - inp[0])
        if left == "wrap":
            span = inp[-1] - inp[0]
            frame = inp[0] + ((frame - inp[0]) % span)
        else:
            return out[0]
    if frame > inp[-1]:
        if right == "identity":
            return frame
        if right == "extend":
            slope = (out[-1] - out[-2]) / (inp[-1] - inp[-2])
            return out[-1] + slope * (frame - inp[-1])
        if right == "wrap":
            span = inp[-1] - inp[0]
            frame = inp[0] + ((frame - inp[0]) % span)
        else:
            return out[-1]
    for i in range(len(inp) - 1):
        if inp[i] <= frame <= inp[i + 1]:
            u = (frame - inp[i]) / (inp[i + 1] - inp[i])
            eased = easing_value(spec.get("easing", "linear"), u)
            return out[i] + (out[i + 1] - out[i]) * eased
    return out[-1]


def validate_channel_keys(keys, duration_s: float | None = None) -> list[dict]:
    """Channel-key camera timeline validation (anatomy-reveal
    discipline): keys sorted by t; every channel that moves
    later must carry a value at t=0; zoom interpolates in log
    space so it must stay positive; apart stays in [0, 1];
    ease is the easing INTO the key."""
    findings: list[dict] = []
    if not isinstance(keys, (list, tuple)) or not keys:
        return [_warn("timeline.channel-keys",
                      "channel_keys is empty",
                      "pass [{t, yaw, pitch, roll, zoom, focus, "
                      "apart, ease}, ...]", level="error")]
    times = []
    channels_seen: set[str] = set()
    for i, key in enumerate(keys):
        if not isinstance(key, dict) or "t" not in key:
            findings.append(_warn(
                "timeline.channel-keys",
                f"channel key {i} has no t",
                "every key is {t, <channels...>, ease}",
                level="error"))
            continue
        times.append(float(key["t"]))
        for ch in key:
            if ch in CHANNELS:
                channels_seen.add(ch)
        zoom = key.get("zoom")
        if isinstance(zoom, (int, float)) and zoom <= 0:
            findings.append(_warn(
                "timeline.channel-keys",
                f"key {i} zoom {zoom} is not positive — zoom "
                "interpolates logarithmically and cannot cross 0",
                "keep zoom > 0 (macro range 4-8x)", level="error"))
        apart = key.get("apart")
        if isinstance(apart, (int, float)) and not 0 <= apart <= 1:
            findings.append(_warn(
                "timeline.channel-keys",
                f"key {i} apart {apart} outside [0, 1]",
                "apart is the 0-1 explosion driver", level="error"))
        ease = key.get("ease")
        if ease is not None:
            try:
                resolve_easing(str(ease))
            except ValueError as exc:
                findings.append(_warn(
                    "timeline.channel-keys", str(exc),
                    "ease names the easing INTO this key",
                    level="error"))
    if times != sorted(times):
        findings.append(_warn(
            "timeline.channel-keys",
            "channel keys are not sorted by t",
            "order keys by time", level="error"))
    if times and times[0] != 0:
        findings.append(_warn(
            "timeline.channel-keys",
            f"first channel key is at t={times[0]:g}, not t=0 — "
            "the timeline must define the opening frame",
            "start the key list at t=0", level="error"))
    first = keys[0] if isinstance(keys[0], dict) else {}
    missing = sorted(ch for ch in channels_seen if ch not in first)
    if missing:
        findings.append(_warn(
            "timeline.channel-t0",
            f"channels {missing} move later but carry no value "
            "at t=0 — a channel that starts mid-timeline pops "
            "in from nowhere",
            "give every moving channel its opening value in "
            "the t=0 key"))
    if duration_s is not None and times and times[-1] > duration_s:
        findings.append(_warn(
            "timeline.channel-keys",
            f"last key at t={times[-1]:g}s runs past the shot "
            f"duration {duration_s:g}s",
            "retime with rescale_channel_keys (whip segments "
            "keep their length)"))
    return findings


def rescale_channel_keys(keys, new_duration_s: float) -> list[dict]:
    """Retime a channel timeline: whip segments keep their
    length, every other segment scales proportionally (the
    anatomy-reveal retiming rule). A segment is a whip when its
    target key carries ease 'whip' or whip: true."""
    if not keys:
        return []
    old_duration = float(keys[-1]["t"])
    if old_duration <= 0 or new_duration_s <= 0:
        raise ValueError("durations must be positive")
    segments = []
    whip_total = 0.0
    for a, b in zip(keys, keys[1:]):
        seg = float(b["t"]) - float(a["t"])
        is_whip = bool(b.get("whip")) or str(
            b.get("ease", "")).lower() == "whip"
        segments.append((seg, is_whip))
        if is_whip:
            whip_total += seg
    flexible = old_duration - whip_total
    target_flexible = new_duration_s - whip_total
    if flexible <= 0 or target_flexible <= 0:
        raise ValueError(
            "new duration leaves no room for the non-whip "
            "segments (whip segments keep their length)")
    scale = target_flexible / flexible
    out = []
    t = 0.0
    for i, key in enumerate(keys):
        new_key = dict(key)
        new_key["t"] = round(t, 4)
        out.append(new_key)
        if i < len(segments):
            seg, is_whip = segments[i]
            t += seg if is_whip else seg * scale
    return out


def channel_value_at(keys, channel: str, t: float) -> float:
    """A channel's value at time t: eased interpolation between
    keys (ease into the target key), logarithmic for zoom."""
    pts = [(float(k["t"]), float(k[channel]), k.get("ease"))
           for k in keys if channel in k]
    if not pts:
        raise ValueError(f"channel {channel!r} not in keys")
    if t <= pts[0][0]:
        return pts[0][1]
    if t >= pts[-1][0]:
        return pts[-1][1]
    for (t0, v0, _), (t1, v1, ease) in zip(pts, pts[1:]):
        if t0 <= t <= t1:
            u = (t - t0) / (t1 - t0) if t1 > t0 else 1.0
            eased = easing_value(ease or "ease-in-out", u)
            if channel in LOG_CHANNELS:
                return math.exp(math.log(v0)
                                + (math.log(v1) - math.log(v0)) * eased)
            return v0 + (v1 - v0) * eased
    return pts[-1][1]


def lint_timeline_fields(spec: dict) -> list[dict]:
    """Timeline checks over the timeline fields of a motion/shot
    spec: frame_window, beat_windows, interpolate (one spec or a
    list), channel_keys, and spring-vs-shot overrun in frames."""
    findings: list[dict] = []
    fps = float(spec.get("fps", DEFAULT_FPS))
    shot_frames = spec.get("shot_frames")
    win = spec.get("frame_window")
    if isinstance(win, dict):
        shot_frames = win.get("duration_frames", shot_frames)
        fps = float(win.get("fps", fps))
    if shot_frames is None and isinstance(
            spec.get("shot_seconds"), (int, float)):
        shot_frames = round(float(spec["shot_seconds"]) * fps)
    beats = spec.get("beat_windows")
    if beats is not None and isinstance(shot_frames, (int, float)):
        findings.extend(validate_beat_windows(beats, int(shot_frames)))
    interp = spec.get("interpolate")
    if interp is not None:
        specs = interp if isinstance(interp, list) else [interp]
        for one in specs:
            findings.extend(validate_interpolate(one))
    keys = spec.get("channel_keys")
    if keys is not None:
        duration_s = (shot_frames / fps
                      if isinstance(shot_frames, (int, float)) else None)
        findings.extend(validate_channel_keys(keys, duration_s))
    spring_spec = spec.get("spring")
    if spring_spec is not None and isinstance(shot_frames, (int, float)):
        try:
            settle = spring_settle_frames(spring_spec, fps)
        except (ValueError, TypeError, KeyError):
            settle = None
        if settle is not None and settle > shot_frames:
            findings.append(_warn(
                "timeline.spring-overrun",
                f"spring settles at ~{settle} frames but the "
                f"shot window is {shot_frames:g} frames",
                "measure the spring first, then schedule: "
                "stiffen it or widen the window"))
    return findings


def format_timeline_report(spec: dict) -> str:
    """Human-readable timeline summary for the CLI."""
    lines = []
    win = spec.get("frame_window") or {}
    if win:
        lines.append(
            f"window: fps {win.get('fps')} from frame "
            f"{win.get('from_frame')} for "
            f"{win.get('duration_frames')} frames")
    beats = spec.get("beat_windows") or []
    for i, b in enumerate(beats):
        lines.append(
            f"  beat {i}: frames {b.get('from_frame')}.."
            f"{float(b.get('from_frame', 0)) + float(b.get('duration_frames', 0)):g}")
    findings = lint_timeline_fields(spec)
    if findings:
        lines.append("findings:")
        for f in findings:
            lines.append(f"  [{f['level']}] {f['rule']}: {f['message']}")
    else:
        lines.append("timeline: OK")
    return "\n".join(lines)
