"""Single-shot spec layer (v2.6) — the inside of one shot,
specified second by second.

Why this exists: the storyboard layer specifies shots and the
seams between them, but a single continuous shot used to get one
paragraph and one camera label ("slow push-in"). The clips that
read as real handheld footage are choreographed *inside* the
shot: the camera follows a physical path (whip down, arc out,
roll past vertical), the viewer recognises the space in a staged
order (distance first, then the seam and the back of the hand),
motion turns land on musical beats, and the light changes as
the camera crosses zones. This module encodes that as prompt
grammar:

1. ``TRAJECTORIES`` — named camera paths. Each is a chain of
   phases; a phase carries its path verbs, roll/pitch travel,
   motion-blur level, near/far parallax behaviour, what fills
   the frame, the order the viewer reads it in (perception),
   and the light zone the camera is in.

2. ``shot_spec(idea, seconds, ...)`` — cuts one shot into
   0.3-0.6 s segments on the trajectory's phase boundaries,
   computes a beat map (beat timestamps from BPM, turn points
   aligned to the nearest beat), derives shot-specific
   negatives from the shot's elements (a window frame earns
   "no bent window frames", a roll earns "no auto-leveled
   horizon"), and writes the light-zone transitions.

3. ``format_shot_spec(spec)`` — the paste-ready English prompt
   text: timecoded segments, trajectory physics, beat map,
   light zones, negatives.

Deterministic and zero-dependency, like the rest of the
package: the same idea always yields the same spec.
"""
from __future__ import annotations

import math
import re

SEGMENT_MIN_S = 0.3
SEGMENT_MAX_S = 0.6
_SEGMENT_TARGET_S = 0.45
# A turn boundary may move onto its nearest beat only when the
# shift is small and both neighbouring segments stay in band.
_SNAP_TOLERANCE_S = 0.12
_SNAP_BAND = (0.28, 0.62)

GENERIC_NEGATIVES = [
    "extra fingers",
    "deformed hands",
    "face changing within the shot",
    "flicker",
    "watermark",
    "text artifacts",
    "low quality",
]

# Element -> the failure this shot actually risks. Each negative
# names the concrete artefact the element invites, not a generic
# quality wish.
ELEMENT_NEGATIVES: dict[str, str] = {
    "window_frame": (
        "no bent or warped window frames — every frame line "
        "stays straight while the camera moves"),
    "camera_roll": (
        "no auto-leveled horizon — the roll is intentional and "
        "the frame must not correct it; no black corners appear "
        "at the frame edges"),
    "close_fabric": (
        "no texture drift on close fabric — weave, stitching "
        "and seams stay stable and legible at close range"),
    "mirror": (
        "the reflection must match the subject's motion "
        "exactly — no lag, no independent movement in the "
        "mirror"),
    "phone_selfie": (
        "no phone body blocking the frame — at most a thin "
        "sliver of phone edge may show at the frame border"),
    "water": (
        "no reversed or uphill water flow — water obeys "
        "gravity in every frame"),
    "text_surface": (
        "no garbled text — any visible writing stays legible "
        "and correctly spelled"),
    "hands_closeup": (
        "no extra fingers — fingers rest on the surface and "
        "never sink into seams, cloth or skin"),
}

_ELEMENT_CUES: dict[str, tuple[str, ...]] = {
    "window_frame": ("window", "窗"),
    "camera_roll": ("roll", "tilt", "dutch", "sideways", "倾斜"),
    "close_fabric": ("jeans", "denim", "waistband", "fabric",
                     "cloth", "shirt", "dress", "sleeve",
                     "牛仔", "裤", "衣"),
    "mirror": ("mirror", "镜"),
    "phone_selfie": ("selfie", "phone", "自拍", "手机"),
    "water": ("water", "river", "rain", "pour", "sea", "wave",
              "水", "雨"),
    "text_surface": ("text", "sign", "label", "book", "screen",
                     "poster", "字", "牌"),
    "hands_closeup": ("hand", "finger", "waistband", "手"),
}

# Indoor signals for the light-zone model and the storyboard
# lighting guard (v2.6): an indoor idea must not inherit an
# exterior dusk rig.
INDOOR_CUES = (
    "hotel room", "bedroom", "bathroom", "living room",
    "kitchen", "apartment", "indoor", "interior", "office",
    "cafe", "café", "room", "window selfie", "室内", "房间",
    "酒店", "卧室",
)

# ---------------------------------------------------------------------------
# Trajectories. A phase: share of the shot, path verbs, roll travel
# (degrees, from->to), pitch note, blur level, parallax sentence,
# frame content template, perception template (the order the viewer
# reads the frame), light zone key. Templates may use {subject}.
# ---------------------------------------------------------------------------

TRAJECTORIES: dict[str, dict] = {
    "selfie_whip_arc": {
        "label": "handheld selfie whip-and-arc",
        "cues": ("selfie", "phone", "handheld", "自拍"),
        "elements": ("phone_selfie", "camera_roll",
                     "hands_closeup", "close_fabric"),
        "phases": [
            {"name": "open-cropped", "share": 0.10,
             "verbs": "starts mid-motion, already swinging",
             "roll": (-18, -30), "pitch": "level",
             "blur": "strong motion blur on the opening frames",
             "parallax": "the near shoulder sweeps faster than "
                         "the far window lines",
             "content": "half of {subject}'s face cropped at "
                        "the frame edge, hair still moving from "
                        "the swing that opened the shot",
             "perception": "the viewer first feels the sudden "
                           "closeness, then recognises the face "
                           "at the edge",
             "light": "window_side"},
            {"name": "whip-down", "share": 0.16,
             "verbs": "whips down past the torso and the free arm",
             "roll": (-30, -55), "pitch": "tilting down hard",
             "blur": "heavy directional blur; shapes smear "
                     "vertically",
             "parallax": "the arm and clothing in the foreground "
                         "streak past while the background lags",
             "content": "the frame dives past clothing and arm "
                        "toward the waist, detail dissolving "
                        "into blur",
             "perception": "the viewer feels the drop before "
                           "identifying what is passing",
             "light": "crossing"},
            {"name": "land-close", "share": 0.22,
             "verbs": "lands and steadies at close range",
             "roll": (-55, -70), "pitch": "looking along the body",
             "blur": "blur clears as the hand settles; residual "
                     "micro-shake remains",
             "parallax": "the near fabric fills the frame; the "
                         "background is a soft, slower field",
             "content": "extreme close-up: fabric texture, "
                        "stitching and the hand coming to rest "
                        "on the waistband, fingers spreading "
                        "naturally",
             "perception": "the viewer recognises the place "
                           "from the seam, the stitching and "
                           "the back of the hand",
             "light": "interior"},
            {"name": "arc-out", "share": 0.20,
             "verbs": "arcs back out and around the side",
             "roll": (-70, -95), "pitch": "rising along the body",
             "blur": "light blur on the fastest part of the arc",
             "parallax": "the waist crosses the frame near-"
                         "horizontal while the room rotates "
                         "behind it",
             "content": "the waist fills the middle of the "
                        "frame, near-horizontal, the room "
                        "wheeling slowly behind",
             "perception": "the viewer reads the body's line "
                           "first, then the room reorients "
                           "around it",
             "light": "crossing"},
            {"name": "rise-find-face", "share": 0.18,
             "verbs": "rises along the shoulder and finds the "
                      "face from below",
             "roll": (-95, -40), "pitch": "tilting up",
             "blur": "brief blur as the face enters, then sharp",
             "parallax": "the shoulder slides out of the "
                         "foreground as the face takes the frame",
             "content": "the face re-enters from a low angle, "
                        "hair strands still settling from the "
                        "swing",
             "perception": "the viewer finds the eyes first, "
                           "then the whole expression",
             "light": "window_side"},
            {"name": "settle-face", "share": 0.14,
             "verbs": "settles with residual wrist momentum, "
                      "slightly unsteady",
             "roll": (-40, -12), "pitch": "near level",
             "blur": "no blur; a faint handheld tremor remains",
             "parallax": "the face holds steadier than the "
                         "background — the subject is the "
                         "stable element",
             "content": "bright face close-up, gaze near the "
                        "lens, lips slightly parted, a few hair "
                        "strands still moving; hard cut on the "
                        "last frame, no fade",
             "perception": "the viewer stays on the gaze; the "
                           "shot ends before the moment "
                           "resolves",
             "light": "window_side"},
        ],
    },
    "push_orbit": {
        "label": "push-in while orbiting",
        "cues": ("orbit", "circle", "around", "环绕"),
        "elements": (),
        "phases": [
            {"name": "open-wide", "share": 0.25,
             "verbs": "opens wide and begins a slow push-in",
             "roll": (0, 0), "pitch": "level",
             "blur": "no blur; movement is slow and readable",
             "parallax": "foreground elements drift gently "
                         "against the background",
             "content": "{subject} established in the space, "
                        "room to breathe around the subject",
             "perception": "the viewer takes in the place "
                           "first, then settles on the subject",
             "light": "ambient"},
            {"name": "orbit-push", "share": 0.45,
             "verbs": "pushes in while orbiting around the "
                      "subject",
             "roll": (0, 2), "pitch": "level, slight rise",
             "blur": "no blur; the move stays smooth",
             "parallax": "near objects cross the frame faster "
                         "than the far wall — the orbit reads "
                         "through this speed difference",
             "content": "the subject grows in frame as the "
                        "angle changes; new surfaces of the "
                        "scene come into view",
             "perception": "the viewer feels the approach "
                           "before noticing the angle has "
                           "changed",
             "light": "ambient"},
            {"name": "settle-close", "share": 0.30,
             "verbs": "eases to a stop at close range",
             "roll": (2, 0), "pitch": "level",
             "blur": "no blur; a breath of residual drift",
             "parallax": "parallax dies away as the camera "
                         "settles; the subject holds the frame",
             "content": "close framing on {subject}, fine "
                        "surface detail readable",
             "perception": "the viewer lands on the detail the "
                           "move was travelling toward",
             "light": "ambient"},
        ],
    },
    "dolly_reveal": {
        "label": "dolly past an occluder, reveal",
        "cues": ("reveal", "behind", "occluder", "emerge",
                 "揭示"),
        "elements": (),
        "phases": [
            {"name": "occluded", "share": 0.30,
             "verbs": "tracks sideways behind a foreground "
                      "occluder",
             "roll": (0, 0), "pitch": "level",
             "blur": "foreground edges soften with motion",
             "parallax": "the occluder sweeps across fast; the "
                         "scene behind it moves slowly",
             "content": "a foreground object fills most of the "
                        "frame; only a sliver of the scene "
                        "shows beyond it",
             "perception": "the viewer reads the blocker first "
                           "and wonders what it hides",
             "light": "ambient"},
            {"name": "reveal", "share": 0.40,
             "verbs": "clears the occluder and the subject is "
                      "revealed",
             "roll": (0, 0), "pitch": "level",
             "blur": "blur falls away as the reveal completes",
             "parallax": "the occluder exits frame-right at "
                         "speed while the revealed subject "
                         "stays composed",
             "content": "{subject} comes fully into view as "
                        "the foreground clears",
             "perception": "the viewer gets the reveal as a "
                           "single beat, then explores the "
                           "new frame",
             "light": "ambient"},
            {"name": "hold", "share": 0.30,
             "verbs": "settles and holds on the revealed "
                      "subject",
             "roll": (0, 0), "pitch": "level",
             "blur": "no blur",
             "parallax": "all layers still; only the subject "
                         "moves",
             "content": "{subject} held in a clean frame, the "
                        "occluder gone from view",
             "perception": "the viewer rests on the subject "
                           "the move promised",
             "light": "ambient"},
        ],
    },
    "whip_pan_settle": {
        "label": "whip pan between two points, settle",
        "cues": ("whip", "pan", "snap to", "甩"),
        "elements": ("camera_roll",),
        "phases": [
            {"name": "hold-first", "share": 0.30,
             "verbs": "holds on the first point, tension "
                      "building",
             "roll": (0, -4), "pitch": "level",
             "blur": "no blur; the frame is calm",
             "parallax": "static layers; stillness makes the "
                         "coming whip read harder",
             "content": "{subject} in a composed frame, "
                        "nothing yet giving away the move",
             "perception": "the viewer settles in — the calm "
                           "is the setup",
             "light": "ambient"},
            {"name": "whip", "share": 0.20,
             "verbs": "whips across to the second point",
             "roll": (-4, -20), "pitch": "level through the whip",
             "blur": "full horizontal streak blur; the scene "
                     "becomes colour bands",
             "parallax": "everything streaks at once; near "
                         "shapes stretch longest",
             "content": "the frame is pure motion — streaked "
                        "colour and light, no readable shapes",
             "perception": "the viewer feels the snap of "
                           "attention changing target",
             "light": "crossing"},
            {"name": "settle-second", "share": 0.50,
             "verbs": "lands on the second point and settles "
                      "with a small overshoot",
             "roll": (-20, -3), "pitch": "level",
             "blur": "blur clears in the first frames; a "
                     "slight overshoot then stillness",
             "parallax": "the new subject locks in while the "
                         "background finishes sliding",
             "content": "the second point of interest, sharp "
                        "and centred after the overshoot",
             "perception": "the viewer re-orients on the new "
                           "subject and reads it fresh",
             "light": "ambient"},
        ],
    },
    "orbit_rise": {
        "label": "low orbit rising to eye level",
        "cues": ("rise", "low angle", "仰拍", "升起"),
        "elements": (),
        "phases": [
            {"name": "low-open", "share": 0.30,
             "verbs": "opens low, looking up",
             "roll": (0, 0), "pitch": "tilted up",
             "blur": "no blur",
             "parallax": "the ground plane rushes beneath; "
                         "the subject towers",
             "content": "{subject} from below, monumental "
                        "against the space above",
             "perception": "the viewer feels the height "
                           "difference before the detail",
             "light": "ambient"},
            {"name": "rise-orbit", "share": 0.45,
             "verbs": "rises while orbiting toward eye level",
             "roll": (0, 3), "pitch": "levelling as it rises",
             "blur": "no blur; the rise is smooth",
             "parallax": "foreground drops away faster than "
                         "the subject; the horizon climbs "
                         "into frame",
             "content": "the angle climbs to meet the subject; "
                        "the space opens up behind",
             "perception": "the viewer rises with the camera "
                           "and meets the subject's level",
             "light": "ambient"},
            {"name": "eye-level-hold", "share": 0.25,
             "verbs": "settles at eye level and holds",
             "roll": (3, 0), "pitch": "level",
             "blur": "no blur",
             "parallax": "layers settle; the subject is met "
                         "face to face",
             "content": "{subject} at eye level, direct and "
                        "present",
             "perception": "the viewer ends level with the "
                           "subject — the rise pays off",
             "light": "ambient"},
        ],
    },
}

DEFAULT_TRAJECTORY = "push_orbit"
DEFAULT_BPM = 120.0

_LIGHT_ZONES = {
    "window_side": (
        "window side — bright, slightly warm daylight; skin "
        "reads warm and luminous here"),
    "crossing": (
        "crossing between zones — brightness and colour "
        "temperature shift gradually with the camera's "
        "position, never in a jump"),
    "interior": (
        "room interior — softer, more neutral light; skin "
        "cools a step compared with the window side"),
    "ambient": (
        "ambient zone — even, stable light; the subject's "
        "brightness holds while the background shifts"),
}


_PERSON_NOUNS = ("woman", "man", "girl", "boy", "person",
                 "cat", "dog", "child", "dancer", "singer",
                 "chef", "athlete", "model", "character")


def _subject_phrase(idea: str) -> str:
    """A short subject phrase from the idea's first clause:
    up to and including the first person noun when one is
    named (so "young woman hotel room window selfie" reads
    as "young woman"), else the first five words."""
    text = " ".join(str(idea).split())
    head = re.split(r"[,;—-]", text, maxsplit=1)[0].strip()
    words = head.split()
    for i, w in enumerate(words[:6]):
        if w.lower().strip(".'") in _PERSON_NOUNS:
            return " ".join(words[:i + 1])
    if len(words) > 5:
        head = " ".join(words[:5])
    return head or "the subject"


def is_indoor(idea: str) -> bool:
    """True when the idea carries an indoor signal."""
    low = str(idea).lower()
    return any(cue in low for cue in INDOOR_CUES)


def select_trajectory(idea: str,
                      camera_path: str | None = None) -> str:
    """Resolve the trajectory: explicit name wins, else the
    first template whose cue words appear in the idea, else
    the default. Deterministic."""
    if camera_path:
        key = str(camera_path).strip().lower()
        if key not in TRAJECTORIES:
            raise ValueError(
                f"unknown trajectory {camera_path!r}; expected "
                f"one of {sorted(TRAJECTORIES)}")
        return key
    low = str(idea).lower()
    for name, traj in TRAJECTORIES.items():
        if any(cue in low for cue in traj["cues"]):
            return name
    return DEFAULT_TRAJECTORY


def detect_elements(idea: str, trajectory: str,
                    elements=None) -> list[str]:
    """Shot elements: explicit list wins (validated), else
    trajectory defaults plus idea-cue detections, in the
    canonical ELEMENT_NEGATIVES order."""
    if elements is not None:
        out = []
        for el in elements:
            key = str(el).strip().lower()
            if key not in ELEMENT_NEGATIVES:
                raise ValueError(
                    f"unknown element {el!r}; expected one of "
                    f"{sorted(ELEMENT_NEGATIVES)}")
            if key not in out:
                out.append(key)
        return out
    found = set(TRAJECTORIES[trajectory]["elements"])
    low = str(idea).lower()
    for el, cues in _ELEMENT_CUES.items():
        if any(cue in low for cue in cues):
            found.add(el)
    return [el for el in ELEMENT_NEGATIVES if el in found]


def derive_negatives(elements) -> list[str]:
    """Element-specific negatives in canonical order, generic
    negatives kept at the tail."""
    specific = [ELEMENT_NEGATIVES[el]
                for el in ELEMENT_NEGATIVES if el in set(elements)]
    return specific + list(GENERIC_NEGATIVES)


def beat_times(bpm: float, seconds: float,
               offset: float = 0.0) -> list[float]:
    """Beat timestamps: offset + k * (60 / bpm), inside the
    shot. The interval is exact BPM arithmetic."""
    if not math.isfinite(bpm) or bpm <= 0:
        raise ValueError(f"bpm must be positive, got {bpm}")
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError(f"seconds must be >= 0, got {seconds}")
    if not math.isfinite(offset):
        raise ValueError(f"offset must be finite, got {offset}")
    interval = 60.0 / float(bpm)
    if (seconds - offset) / interval > 100_000:
        raise ValueError(
            f"bpm {bpm} over {seconds}s would produce over "
            "100000 beats; check the tempo")
    beats = []
    t = float(offset)
    while t <= seconds + 1e-9:
        beats.append(round(t, 3))
        t += interval
    return beats


def _segment_count(seconds: float) -> int:
    n = max(1, int(seconds / _SEGMENT_TARGET_S + 0.5))
    while seconds / n > SEGMENT_MAX_S:
        n += 1
    while n > 1 and seconds / n < SEGMENT_MIN_S:
        n -= 1
    return n


def _build_segments(idea: str, seconds: float,
                    trajectory: str) -> tuple[list[dict], list[float]]:
    """Segments on a uniform grid, each assigned to the phase
    covering its midpoint; phase boundaries are the turns."""
    traj = TRAJECTORIES[trajectory]
    phases = traj["phases"]
    total_share = sum(p["share"] for p in phases)
    bounds = []
    acc = 0.0
    for p in phases:
        acc += p["share"] / total_share * seconds
        bounds.append(round(acc, 3))
    bounds[-1] = round(seconds, 3)
    turns = bounds[:-1]

    n = _segment_count(seconds)
    edges = [round(seconds * i / n, 2) for i in range(n + 1)]
    edges[0] = 0.0
    edges[-1] = round(seconds, 2)
    subject = _subject_phrase(idea)
    segments = []
    for i in range(n):
        start, end = edges[i], edges[i + 1]
        mid = (start + end) / 2
        phase_idx = next(
            (j for j, b in enumerate(bounds) if mid <= b + 1e-9),
            len(phases) - 1)
        phase = phases[phase_idx]
        p_start = bounds[phase_idx - 1] if phase_idx else 0.0
        p_end = bounds[phase_idx]
        u = ((mid - p_start) / (p_end - p_start)
             if p_end > p_start else 0.0)
        roll0, roll1 = phase["roll"]
        roll = round(roll0 + (roll1 - roll0) * min(max(u, 0.0), 1.0))
        # Within-phase progression: consecutive segments of one
        # phase must not read identically — the move enters,
        # travels, completes.
        progression = (
            "the move is just entering this phase" if u < 0.34
            else "the move is midway through this phase"
            if u < 0.67 else "the move completes this phase")
        segments.append({
            "index": i + 1,
            "start": start,
            "end": end,
            "phase": phase["name"],
            "progression": progression,
            "content": phase["content"].format(subject=subject),
            "perception": phase["perception"],
            "camera": phase["verbs"],
            "roll_deg": roll,
            "pitch": phase["pitch"],
            "blur": phase["blur"],
            "parallax": phase["parallax"],
            "light_zone": phase["light"],
            "turn": False,
        })
    return segments, turns


def _align_turns(segments: list[dict], turns: list[float],
                 beats: list[float]) -> list[dict]:
    """Align each turn to its nearest beat: move the segment
    boundary onto the beat when the shift is small and both
    neighbours stay in band; always report the mapping."""
    alignment = []
    if not beats:
        return alignment
    for turn in turns:
        beat = min(beats, key=lambda b: abs(b - turn))
        delta = round(beat - turn, 3)
        moved = False
        # The boundary nearest the turn is the segment edge
        # closest to it (turns sit between segments).
        edge_i = min(range(1, len(segments)),
                     key=lambda i: abs(segments[i]["start"] - turn),
                     default=None)
        if edge_i is not None and abs(delta) <= _SNAP_TOLERANCE_S:
            left = segments[edge_i - 1]
            right = segments[edge_i]
            new_left = beat - left["start"]
            new_right = right["end"] - beat
            lo, hi = _SNAP_BAND
            if lo <= new_left <= hi and lo <= new_right <= hi:
                left["end"] = round(beat, 2)
                right["start"] = round(beat, 2)
                moved = True
        if edge_i is not None:
            segments[edge_i]["turn"] = True
        alignment.append({
            "turn_s": turn,
            "beat_s": beat,
            "delta_s": delta,
            "boundary_moved": moved,
        })
    return alignment


def shot_spec(idea: str, seconds: float, *,
              camera_path: str | None = None,
              bpm: float | None = None,
              elements=None) -> dict:
    """Build the single-shot spec: timecoded segments on a
    camera trajectory, beat map with aligned turns,
    element-derived negatives, light-zone transitions.

    ``bpm=None`` uses the default 120 BPM grid and marks it
    assumed; pass a BPM to lock the grid to a track."""
    seconds = float(seconds)
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError(f"seconds must be positive, got {seconds}")
    if seconds > 3600:
        raise ValueError(
            f"seconds must be <= 3600 for one shot, got {seconds}")
    trajectory = select_trajectory(idea, camera_path)
    traj = TRAJECTORIES[trajectory]
    els = detect_elements(idea, trajectory, elements)
    assumed_bpm = bpm is None
    bpm_value = DEFAULT_BPM if assumed_bpm else float(bpm)
    if not math.isfinite(bpm_value) or bpm_value <= 0:
        raise ValueError(f"bpm must be positive, got {bpm_value}")
    if bpm_value > 1000:
        raise ValueError(f"bpm must be <= 1000, got {bpm_value}")
    beats = beat_times(bpm_value, seconds)

    segments, turns = _build_segments(idea, seconds, trajectory)
    alignment = _align_turns(segments, turns, beats)

    zones = []
    for phase in traj["phases"]:
        zone = phase["light"]
        if not zones or zones[-1]["zone"] != zone:
            zones.append({"phase": phase["name"], "zone": zone,
                          "sentence": _LIGHT_ZONES[zone]})
    indoor = is_indoor(idea)
    light_sentence = (
        "Light moves with the camera: "
        + " → ".join(z["sentence"].split(" — ")[0]
                     for z in zones)
        + ". Brightness and skin tone shift gradually across "
          "zones, never in a jump."
        if indoor else
        "Light holds its direction while the camera moves; "
        "brightness on the subject stays even across the shot.")

    return {
        "idea": str(idea),
        "seconds": seconds,
        "trajectory": trajectory,
        "trajectory_label": traj["label"],
        "subject": _subject_phrase(idea),
        "indoor": indoor,
        "elements": els,
        "segments": segments,
        "turns": turns,
        "beat_map": {
            "bpm": bpm_value,
            "assumed": assumed_bpm,
            "interval_s": round(60.0 / bpm_value, 4),
            "beats": beats,
            "alignment": alignment,
        },
        "negatives": derive_negatives(els),
        "light_zones": zones,
        "light_sentence": light_sentence,
        "intent": (
            f"One continuous {traj['label']} shot of "
            f"{_subject_phrase(idea)}: the camera move itself "
            "is the event, readable from the first frame to "
            "the hard cut at the end."),
    }


def _tc(t: float) -> str:
    return f"{t:05.2f}"


def format_shot_spec(spec: dict) -> str:
    """The paste-ready prompt text: trajectory physics,
    timecoded segments with perception order, beat map,
    light zones, negatives."""
    traj = TRAJECTORIES[spec["trajectory"]]
    lines = [
        f"Single continuous shot, {spec['seconds']:g}s, no cuts. "
        f"Camera trajectory ({traj['label']}): "
        + "; ".join(p["verbs"] for p in traj["phases"]) + ".",
        "Camera physics: near elements move faster than far "
        "ones (real parallax); motion blur follows camera "
        "speed and clears when the camera settles; the frame "
        "keeps its roll — never auto-leveled.",
        "",
        "Timeline:",
    ]
    for seg in spec["segments"]:
        lines.append(
            f"{_tc(seg['start'])}–{_tc(seg['end'])}s "
            f"[{seg['phase']}] {seg['content']} "
            f"({seg['progression']}). "
            f"Camera: {seg['camera']}; roll {seg['roll_deg']:+d}°, "
            f"{seg['pitch']}; {seg['blur']}. "
            f"Parallax: {seg['parallax']}. "
            f"Perception: {seg['perception']}.")
    bm = spec["beat_map"]
    lines += ["", f"Beat map ({bm['bpm']:g} BPM"
              + (", assumed grid — pass a BPM to lock it to a "
                 "track" if bm["assumed"] else "")
              + f"): beats at "
              + ", ".join(f"{b:.2f}" for b in bm["beats"]) + "s."]
    for a in bm["alignment"]:
        lines.append(
            f"  turn at {a['turn_s']:.2f}s lands on beat "
            f"{a['beat_s']:.2f}s (Δ{a['delta_s']:+.2f}s"
            + (", boundary snapped to the beat"
               if a["boundary_moved"] else "") + ")")
    lines += ["", spec["light_sentence"],
              "Light zones: "
              + "; ".join(f"{z['phase']}: {z['sentence']}"
                          for z in spec["light_zones"]) + ".",
              "",
              "Negative: " + "; ".join(spec["negatives"]) + "."]
    return "\n".join(lines)


def validate_shot_spec(spec: dict) -> list[dict]:
    """Spec self-check: coverage without gaps/overlaps,
    segment band, beat arithmetic, turn alignment. Returns
    findings in the timeline module's shape."""
    findings = []

    def warn(rule, message, fix, level="warning"):
        findings.append({"level": level, "rule": rule,
                         "message": message, "fix": fix})

    segments = spec.get("segments") or []
    seconds = float(spec.get("seconds") or 0)
    if not segments:
        warn("shotspec.segments", "spec has no segments",
             "build the spec with shot_spec()", level="error")
        return findings
    if abs(segments[0]["start"]) > 1e-9:
        warn("shotspec.coverage",
             f"first segment starts at {segments[0]['start']}s, "
             "not 0", "start the timeline at 0.00s",
             level="error")
    if abs(segments[-1]["end"] - seconds) > 0.011:
        warn("shotspec.coverage",
             f"last segment ends at {segments[-1]['end']}s, "
             f"shot is {seconds}s",
             "end the timeline exactly at the shot duration",
             level="error")
    for a, b in zip(segments, segments[1:]):
        if abs(b["start"] - a["end"]) > 1e-9:
            warn("shotspec.coverage",
                 f"gap/overlap between segments {a['index']} "
                 f"and {b['index']}",
                 "abut segments: next start = previous end",
                 level="error")
    for seg in segments:
        length = seg["end"] - seg["start"]
        if not (SEGMENT_MIN_S - 0.02 <= length
                <= SEGMENT_MAX_S + 0.02):
            warn("shotspec.band",
                 f"segment {seg['index']} is {length:.2f}s, "
                 f"outside the {SEGMENT_MIN_S}-{SEGMENT_MAX_S}s "
                 "band", "retime the segment grid")
        if not str(seg.get("perception", "")).strip():
            warn("shotspec.perception",
                 f"segment {seg['index']} has no perception "
                 "line", "state what the viewer reads first")
    bm = spec.get("beat_map") or {}
    beats = bm.get("beats") or []
    bpm = bm.get("bpm")
    if bpm and len(beats) >= 2:
        expected = 60.0 / float(bpm)
        for x, y in zip(beats, beats[1:]):
            if abs((y - x) - expected) > 0.002:
                warn("shotspec.beats",
                     f"beat spacing {y - x:.3f}s != "
                     f"60/{bpm:g} = {expected:.3f}s",
                     "recompute beats from the BPM",
                     level="error")
                break
    for a in bm.get("alignment", []):
        if beats and a["beat_s"] not in beats:
            warn("shotspec.alignment",
                 f"turn {a['turn_s']}s aligned to non-beat "
                 f"{a['beat_s']}s",
                 "align turns to actual beat timestamps",
                 level="error")
        if abs(a["delta_s"]) > (60.0 / float(bpm)) / 2 + 0.002 \
                if bpm else False:
            warn("shotspec.alignment",
                 f"turn {a['turn_s']}s is {a['delta_s']}s from "
                 "its beat — not the nearest",
                 "align to the nearest beat")
    return findings
