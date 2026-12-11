"""Cinematic 5-stage prompt builder.

Implements the five-stage structure used by top AI-short-film creators
(core theme -> character & scene -> atmosphere & quality -> camera rules ->
per-second storyboard), with real camera/lens anchoring, deliberate
imperfections, an empty ending, production-audio rule and anti-garble
guardrails. Plus an 18-item self-check (`lint_prompt`) that scores any
video prompt against the same rules.

v1.1: the builder also emits a structured JSON form (`--format json`,
keys split shot / subject / scene / cinematography / audio / dialogue,
in the style of the Veo JSON prompt collections), a single-shot mode
(`--shot N`), and the genre packs carry a `style_exclusions` field
(adjacent styles the picture must not drift into). The lint grew from
10 to 14 items: negatives must be *named elements*, not instruction
sentences; camera-side imperfections must be present; a style-exclusion
list must exist; the prompt must state an explicit end state; and
non-final beats must state an action cut point with its progress
(cut the action at 50%, open the next beat from another viewpoint and
complete it — the stitching rule from real production practice).

Everything is local and deterministic: no network, no API key.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

# Camera anchors are data files too (same assetisation pattern as the
# genre packs, applied to the camera cards): one Markdown file per
# camera in data/cameras/<name>.md, listed in data/cameras/index.json,
# each carrying a single `anchor: value` line (camera body + lens +
# focal length + aperture). Adding a camera = adding a file and an
# index entry; no code change needed.
_CAMERA_DIR = Path(__file__).parent / "data" / "cameras"


def _load_cameras() -> dict[str, str]:
    index = json.loads((_CAMERA_DIR / "index.json").read_text(encoding="utf-8"))
    cameras: dict[str, str] = {}
    for entry in index["cameras"]:
        for line in (_CAMERA_DIR / entry["file"]).read_text(encoding="utf-8").splitlines():
            if ": " in line and not line.lstrip().startswith(("<!--", "#")):
                key, value = line.split(": ", 1)
                if key.strip() == "anchor":
                    cameras[entry["name"]] = value.strip()
        if entry["name"] not in cameras:
            raise ValueError(f"camera card {entry['file']} is missing key: anchor")
    return cameras


CAMERAS: dict[str, str] = _load_cameras()

# Genre packs are data files, not code (v0.8 template assetisation):
# one Markdown file per pack in data/genres/<name>.md, listed in
# data/genres/index.json. Each file carries five `key: value` lines —
# tags (core-theme tags), flaws (imperfection bank), mid (mid-action
# beat), ending (empty/quiet ending) and style_exclusions (adjacent
# styles the picture must not drift into; v1.1). Adding a pack = adding
# a file and an index entry; no code change needed.
_GENRE_DIR = Path(__file__).parent / "data" / "genres"
_PACK_KEYS = ("tags", "flaws", "mid", "ending", "style_exclusions")


def _load_genre_packs() -> dict[str, tuple[str, str, str, str, str]]:
    index = json.loads((_GENRE_DIR / "index.json").read_text(encoding="utf-8"))
    packs: dict[str, tuple[str, str, str, str, str]] = {}
    for entry in index["genres"]:
        fields: dict[str, str] = {}
        for line in (_GENRE_DIR / entry["file"]).read_text(encoding="utf-8").splitlines():
            if ": " in line and not line.lstrip().startswith(("<!--", "#")):
                key, value = line.split(": ", 1)
                if key.strip() in _PACK_KEYS:
                    fields[key.strip()] = value.strip()
        missing = [k for k in _PACK_KEYS if k not in fields]
        if missing:
            raise ValueError(f"genre pack {entry['file']} is missing keys: {missing}")
        packs[entry["name"]] = tuple(fields[k] for k in _PACK_KEYS)  # type: ignore[assignment]
    return packs


GENRE_PACKS: dict[str, tuple[str, str, str, str, str]] = _load_genre_packs()

DEFAULT_PACK = GENRE_PACKS["epic"]

_CAMERA_IMPERFECTIONS = ("gentle focus breathing, slight exposure drift, "
                         "soft highlight roll-off")
_COLOUR_PALETTE = ("low-saturation palette, warm highlights and cool shadows, "
                   "skin tones kept natural, one accent colour only")
_QUALITY_LINE = ("high-resolution capture, 24 fps motion cadence, fine film grain, "
                 "clean highlight roll-off, no plastic CGI sheen")
_GUARDRAILS = ("original characters only, no logos, no readable text anywhere "
               "(signs and screens stay blurred shapes of color)")

# Genres whose people must read clean and photogenic (v1.2 skin rule).
# Gritty genres (epic, noir, horror, cyberpunk, documentary) keep
# environmental wear via their flaw banks instead.
_BEAUTY_GENRES = {"romance", "healing", "comedy", "kids", "education",
                  "travel", "food", "product", "tech", "sports", "dance",
                  "drama", "beauty", "fitness", "knowledge", "music", "workplace"}
_BEAUTY_GUARDRAILS = ("no acne, no pimples, no blemishes, no enlarged pores, "
                      "no rough skin texture, no skin imperfections")


def _beat_ranges(duration: int) -> list[tuple[int, int]]:
    a = max(1, round(duration * 0.3))
    b = max(a + 1, round(duration * 0.7))
    return [(0, a), (a, b), (b, duration)]


def _beats_compact(duration: int, pack: tuple[str, str, str, str, str],
                   idea: str) -> list[str]:
    """Shorter beat sentences for character-capped dialects (Kling):
    same contracts (SNAP chain, cut points, chained start states,
    quiet ending), fewer words."""
    _, flaws, mid, ending, _ = pack
    (s0, e0), (s1, e1), (s2, e2) = _beat_ranges(duration)
    return [
        f"{s0}-{e0}s: Start snapshot SNAP-00 (alive at rest, already breathing). "
        f"{idea} — establish scene and character; small true details: {flaws}. "
        "Cut point: cut at 40% of the movement — end snapshot SNAP-01; "
        "next beat opens from SNAP-01 at a different viewpoint and completes it.",
        f"{s1}-{e1}s: Start state: continuous from SNAP-01 — the action resumes "
        f"at 40% from a closer viewpoint, same posture and breath. {mid}. "
        "Cut point: cut at 35% mid-gesture — end snapshot SNAP-02; "
        "next beat opens from SNAP-02 and completes it.",
        f"{s2}-{e2}s: Start state: continuous from SNAP-02 — the action "
        "completes, then resolves and settles into its end state. "
        f"Ending: no dialogue, no explosion — {ending}; end snapshot SNAP-03.",
    ]


def _beats(duration: int, pack: tuple[str, str, str, str, str], idea: str) -> list[str]:
    _, flaws, mid, ending, _ = pack
    (s0, e0), (s1, e1), (s2, e2) = _beat_ranges(duration)
    # Non-final beats end on an action cut point (v1.1 principle, v2
    # parameters): the action is cut at 33-50% of the movement, 1-2
    # frames before the velocity peak, and the next beat opens from a
    # different viewpoint and completes it — the join reads as one
    # continuous motion. Only the final beat resolves and freezes.
    # Snapshot chain (v1.3): every beat boundary is a named snapshot
    # (SNAP-00 opening, SNAP-01 / SNAP-02 cut points, SNAP-03 final
    # frame) so each generated segment can be frame-checked against
    # the exact state it must start and end on — the same ids the
    # storyboard and `promptforge qc` use.
    return [
        f"{s0}-{e0}s: Start snapshot SNAP-00 (alive at rest, already breathing). "
        f"{idea} — establish the scene and the character in one clear image; "
        f"small true details visible: {flaws}. "
        "Cut point: the establishing action is cut at 40% of the movement, inside the 33-50% window — "
        "end snapshot SNAP-01 holds this exact state; the next beat opens "
        "from SNAP-01 at a different viewpoint and completes the action.",
        f"{s1}-{e1}s: Start state: continuous from SNAP-01 — the establishing action resumes at 40% "
        "from a closer viewpoint, same posture, same momentum, same breath. "
        f"{mid}; the physical world reacts (fabric, water, dust, light) in believable ways. "
        "Cut point: the action is cut at 35% of the movement, mid-gesture — "
        "end snapshot SNAP-02 holds this exact state; the next beat opens "
        "from SNAP-02 at the answering viewpoint and completes it.",
        f"{s2}-{e2}s: Start state: continuous from SNAP-02 — the action completes from the answering viewpoint, "
        "then resolves and settles into its end state. Ending: no dialogue, "
        f"no explosion, no light burst — {ending}; the camera holds on the final frame, "
        "end snapshot SNAP-03.",
    ]


VARIANTS = ("none", "pov", "talking-head")


def _parts(idea: str, genre: str, duration: int, aspect: str,
           camera: str, character: str | None,
           variant: str = "none", dialogue: list[str] | None = None,
           prop: str | None = None, prop_fixed: bool = False,
           force_sequence: str = "ground", force_sequence_text: str = "",
           dance_style: str | None = None,
           tempo: str | None = None,
           signature_override: dict | None = None,
           prop_state_line: str | None = None,
           dance_cont: dict | None = None,
           compact_locks: bool = False,
           reference=None) -> dict:
    """All the pieces of a cinematic prompt, shared by the text and
    JSON renderings so the two formats can never drift apart.

    ``reference`` (v1.9 casebook): a case id, free text resolving to
    a case (「参考牛奶浪」), or a resolved case dict. Its technique
    fills the matching slots — camera into camera_motion, lighting
    into its own line, composition into the composition anchor,
    motion into every beat, guardrails/negative into
    guardrails/exclusions. Priority: explicit parameters
    (character/prop/dialogue/signature/camera anchor/variant) win
    over technique; technique wins over the genre pack defaults.

    Variants (v1.3, structure learned from the six-part template's
    POV / talking-head variants): ``pov`` locks strict first-person
    (the person never appears except hands/forearms at the frame
    edge — stated as a hard constraint, weak wording gets ignored);
    ``talking-head`` frames the subject facing the lens with
    lip-sync dialogue and no visible camera/phone."""
    if variant not in VARIANTS:
        raise ValueError(f"variant must be one of {VARIANTS}, got {variant!r}")
    pack = GENRE_PACKS.get(genre, DEFAULT_PACK)
    tags, flaws, _, _, exclusions = pack
    if character:
        who = (f"@C01 identity lock — {character}; the same face must survive head turns, "
               "looking down, speaking and a hand passing near the face; "
               "restate @C01 in every beat")
    elif variant == "pov":
        who = ("the unseen first-person protagonist — only hands or forearms "
               "may enter the frame edge; the person's face, shoulders and "
               "body never appear")
    elif variant == "talking-head":
        who = ("the character described in the idea, facing the camera and "
               "speaking to the lens; not a selfie — no camera or phone "
               "visible in frame")
    elif genre in _BEAUTY_GENRES:
        # v1.2 skin rule: pleasant genres get clean modelling. Skin-flaw
        # wording ("visible pores") is amplified by generators into
        # acne-covered faces; realism comes from soft light and natural
        # skin-tone transitions, not from pores.
        who = ("the character described in the idea, with clean smooth clear "
               "skin and even skin tone, photogenic"
               if compact_locks else
               "the character described in the idea, with clean smooth clear "
               "skin, even skin tone and a natural healthy glow, "
               "well-groomed and photogenic")
    else:
        who = ("the character described in the idea, with natural skin "
               "and lived-in clothing")
    # v1.5 locks: movement signature (force sequence overridable),
    # prop state chain over the three beats, and the dance identity
    # (style/tempo/choreography) for the dance pack. The same
    # contracts the storyboard validates, written into the prompt.
    from .character import (make_action_signature, resolve_force_sequence,
                            signature_with_force, signature_to_text)
    from .core import (DANCE_GUARDRAILS, DANCE_STYLES, dance_lines,
                       detect_dance_style, film_prop_lock_line, prop_arc,
                       prop_lock_line, resolve_dance)
    dance = resolve_dance(dance_style or detect_dance_style(idea), tempo,
                          dance_cont) if genre == "dance" else None
    if signature_override:
        signature = make_action_signature(signature_override)
    elif dance:
        signature = make_action_signature(DANCE_STYLES[dance["style"]]["signature"])
        if force_sequence == "custom" and force_sequence_text.strip():
            signature["force_sequence"] = force_sequence_text.strip()
        elif force_sequence not in ("ground", "", None):
            signature["force_sequence"] = resolve_force_sequence(force_sequence)
    else:
        signature = signature_with_force(force_sequence, force_sequence_text)
    prop_label = (prop or "").strip() or "the signature prop"
    prop_states = prop_arc(["Hook", "Turn", "Payoff"], fixed=bool(prop_fixed))
    beats = (_beats_compact(duration, pack, idea) if compact_locks
             else _beats(duration, pack, idea))
    if dance and not compact_locks:
        beats = [
            beat + f" Choreography (bar {dance['bar_offset'] + i + 1}, counts 1-8): "
            f"{dance['phrases'][i % len(dance['phrases'])]}; "
            + ("the cut lands on the musical accent at the bar line."
               if i < len(beats) - 1 else
               "the final accent holds the line into the end state.")
            for i, beat in enumerate(beats)
        ]
    # v1.9 casebook injection: technique fills its slots without
    # touching explicit locks (who/prop/dialogue/signature/camera
    # anchor are built above and stay verbatim).
    from .casebook import coerce_reference, technique_lines
    ref_case = coerce_reference(reference)
    ref_lines = technique_lines(ref_case) if ref_case else {}
    ref_id = ref_case["id"] if ref_case else ""
    if ref_lines.get("motion"):
        beats = [beat + f" Motion technique (reference {ref_id}): "
                 f"{ref_lines['motion']}." for beat in beats]
    camera_motion = (
        "one single continuous shot, handheld first-person POV — the "
        "camera is the protagonist's eyes; natural head-height movement, "
        "breath-like float, one slow move only, no fast pans"
        if variant == "pov" else
        "one single continuous shot, breath-like handheld float; "
        "one slow move only, no fast pans"
        if compact_locks else
        "one single continuous shot, handheld — extremely subtle, "
        "breath-like camera float throughout; one slow move only, "
        "no fast pans")
    if ref_lines.get("camera"):
        if variant != "none":
            # An explicit variant's camera contract is more specific
            # than the case technique: append, never replace.
            camera_motion += (f"; reference technique ({ref_id}): "
                              f"{ref_lines['camera']}")
        else:
            camera_motion = ("one single continuous shot — "
                             f"{ref_lines['camera']}")
    ref_exclusions = [x.strip() for x in
                      (ref_case or {}).get("technique", {}).get("negative", [])
                      if x.strip()]
    # v2.5 parametric camera line: the anchor's focal length
    # becomes a camera spec (vertical FOV from the three.js
    # filmGauge model, MIT) with inertia damping on the float;
    # the Camera rules line carries the parameterized text.
    from .cameramoves import build_camera_spec, camera_spec_text
    anchor_text = CAMERAS.get(camera, CAMERAS["imax"])
    focal_match = re.search(r"(\d+(?:\.\d+)?)mm focal", anchor_text)
    focal_mm = float(focal_match.group(1)) if focal_match else 35.0
    camera_spec = build_camera_spec(focal_mm=focal_mm, damping=True)
    camera_line = (f"Lens spec: {camera_spec_text(camera_spec)}; "
                   "the float never stops dead")
    return {
        "idea": idea,
        "genre": genre if genre in GENRE_PACKS else "epic",
        "duration": duration,
        "aspect": aspect,
        "frame": "Widescreen 16:9" if aspect == "16:9" else "Vertical 9:16",
        "tags": tags,
        "who": who,
        "flaws": flaws,
        "scene": ("Specific physical environment, realistic light and weather."
                  if compact_locks else
                  "The environment is specific and physical — surfaces, weather "
                  "and light behave realistically."),
        "camera_anchor": CAMERAS.get(camera, CAMERAS["imax"]),
        "camera_name": camera if camera in CAMERAS else "imax",
        "grade": ("Low-saturation film grade, fine film grain, "
                  "motivated practical lighting."),
        "colour_palette": ("low-saturation palette, warm highlights, "
                           "cool shadows, natural skin tones"
                           if compact_locks else _COLOUR_PALETTE),
        "subtitles_line": ("Subtitles: no burned-in subtitles, no on-screen text."
                           if compact_locks else
                           "Subtitles & language: no burned-in subtitles, no "
                           "on-screen text; spoken lines, if any, in the "
                           "scene's natural language."),
        "variant": variant,
        "dialogue_lines": list(dialogue or []),
        "reference_scope": ("Reference scope: identity, outfit and hairstyle only — "
                            "ignore the reference image's background, pose, "
                            "composition and lighting; reference filenames "
                            "ASCII only" if character else None),
        "camera_motion": camera_motion,
        "camera_spec": camera_spec,
        "camera_line": camera_line,
        "lighting": ref_lines.get("lighting") or None,
        "composition": ref_lines.get("composition") or None,
        "reference_case": ({"id": ref_case["id"],
                            "title": ref_case["title"]}
                           if ref_case else None),
        "technique": ref_lines,
        "camera_imperfections": ("focus breathing, slight exposure drift"
                                 if compact_locks else _CAMERA_IMPERFECTIONS),
        "beats": beats,
        "beat_ranges": [f"{s}-{e}s" for s, e in _beat_ranges(duration)],
        "audio": "production audio only — the real sounds of the scene",
        "audio_line": (
            f"Audio: {dance['music']} at {dance['tempo_feel']}; movement "
            "accents land on the beat, breath and fabric audible under the "
            "music — production audio carries the room, no spoken dialogue."
            if dance else
            "Audio: production audio only — the real sounds of the scene. "
            "No score, no dialogue unless scripted."),
        "exclusions": ([x.strip() for x in exclusions.split(",") if x.strip()]
                       + [x for x in ref_exclusions
                          if x not in exclusions]),
        "quality": ("high-resolution capture, 24 fps motion cadence, fine film grain"
                    if compact_locks else _QUALITY_LINE),
        "guardrails": ((_GUARDRAILS + "; " + _BEAUTY_GUARDRAILS
                        if genre in _BEAUTY_GENRES else _GUARDRAILS)
                       + ("; " + DANCE_GUARDRAILS if dance else "")
                       + (f"; reference technique ({ref_id}): "
                          f"{ref_lines['guardrails']}"
                          if ref_lines.get("guardrails") else "")),
        "action_signature": signature,
        "signature_line": (
            f"Action signature: {signature['force_sequence']}."
            if compact_locks else
            f"Action signature: {signature_to_text(signature)}."),
        "prop": {"label": prop_label, "fixed": bool(prop_fixed),
                 "states": prop_states},
        "prop_lock_line": prop_state_line or film_prop_lock_line(
            prop_label, bool(prop_fixed), prop_states),
        "prop_lock_lines": ([prop_state_line] * len(prop_states)
                            if prop_state_line else
                            [prop_lock_line(prop_label, bool(prop_fixed),
                                            prop_states, i)
                             for i in range(len(prop_states))]),
        "dance": dance,
        # Compact mode (Kling's character ceiling): the caller carries
        # a one-line dance contract in its appendix instead.
        "dance_lines": dance_lines(dance) if dance and not compact_locks else [],
    }


def build_cinematic_prompt(idea: str, genre: str = "epic", duration: int = 10,
                           aspect: str = "16:9", camera: str = "imax",
                           character: str | None = None,
                           shot: int | None = None,
                           variant: str = "none",
                           dialogue: list[str] | None = None,
                           prop: str | None = None, prop_fixed: bool = False,
                           force_sequence: str = "ground",
                           force_sequence_text: str = "",
                           dance_style: str | None = None,
                           tempo: str | None = None,
                           signature_override: dict | None = None,
                           prop_state_line: str | None = None,
                           dance_cont: dict | None = None,
                           compact_locks: bool = False,
                           reference=None) -> str:
    p = _parts(idea, genre, duration, aspect, camera, character,
               variant=variant, dialogue=dialogue, prop=prop,
               prop_fixed=prop_fixed, force_sequence=force_sequence,
               force_sequence_text=force_sequence_text,
               dance_style=dance_style, tempo=tempo,
               signature_override=signature_override,
               prop_state_line=prop_state_line, dance_cont=dance_cont,
               compact_locks=compact_locks, reference=reference)
    extra: list[str] = []
    if p["reference_scope"]:
        extra.append(f"{p['reference_scope']}.")
    if p["dialogue_lines"]:
        quoted = " ".join(f'"{line}"' for line in p["dialogue_lines"])
        extra.append(f"Dialogue (lip-sync, natural delivery): {quoted}")
    if shot is not None:
        if not 1 <= shot <= len(p["beats"]):
            raise ValueError(f"shot must be between 1 and {len(p['beats'])}, got {shot}")
        lines = [
            f"{p['frame']} — single shot {shot} of {len(p['beats'])}.",
            f"Core theme: {p['tags']}.",
            f"Character & scene: {p['who']}. Small true details kept: {p['flaws']}. "
            f"{p['scene']}",
            p["signature_line"],
            p["prop_lock_lines"][shot - 1],
            *p["dance_lines"],
            *extra,
            f"Atmosphere & quality: {p['camera_anchor']}. {p['grade']}",
            *([f"Lighting: {p['lighting']}."] if p["lighting"] else []),
            *([f"Composition: {p['composition']}."] if p["composition"] else []),
            f"Colour palette: {p['colour_palette']}.",
            f"Camera rules: {p['camera_motion']}. {p['camera_line']}. "
            f"Camera imperfections kept in, not polished out: {p['camera_imperfections']}.",
            f"Shot {shot} ({p['beat_ranges'][shot - 1]}): {p['beats'][shot - 1].split(': ', 1)[1]}",
            p["audio_line"],
            p["subtitles_line"],
            f"Style exclusions: {', '.join(p['exclusions'])}.",
            f"Quality: {p['quality']}.",
            f"Constraints: one single generation, {duration} seconds, {aspect} frame; "
            "no cuts inside the shot.",
            f"Guardrails: {p['guardrails']}.",
        ]
        return "\n".join(lines)
    lines = [
        f"{p['frame']}.",
        f"Core theme: {p['tags']}.",
        f"Character & scene: {p['who']}. Small true details kept: {p['flaws']}. "
        f"{p['scene']}",
        p["signature_line"],
        p["prop_lock_line"],
        *p["dance_lines"],
        *extra,
        f"Atmosphere & quality: {p['camera_anchor']}. {p['grade']}",
        *([f"Lighting: {p['lighting']}."] if p["lighting"] else []),
        *([f"Composition: {p['composition']}."] if p["composition"] else []),
        f"Colour palette: {p['colour_palette']}.",
        f"Camera rules: {p['camera_motion']}. {p['camera_line']}. "
        f"Camera imperfections kept in, not polished out: {p['camera_imperfections']}.",
        "Storyboard:",
        *[f"  {beat}" for beat in p["beats"]],
        p["audio_line"],
        "Subtitles & language: no burned-in subtitles, no on-screen text; "
        "spoken lines, if any, in the scene's natural language.",
        f"Style exclusions: {', '.join(p['exclusions'])}.",
        f"Quality: {p['quality']}.",
        f"Constraints: one single generation, {duration} seconds, {aspect} frame; "
        "no cuts inside a beat.",
        f"Guardrails: {p['guardrails']}.",
    ]
    return "\n".join(lines)


def build_cinematic_json(idea: str, genre: str = "epic", duration: int = 10,
                         aspect: str = "16:9", camera: str = "imax",
                         character: str | None = None,
                         shot: int | None = None,
                         variant: str = "none",
                         dialogue: list[str] | None = None,
                         prop: str | None = None, prop_fixed: bool = False,
                         force_sequence: str = "ground",
                         force_sequence_text: str = "",
                         dance_style: str | None = None,
                         tempo: str | None = None,
                         signature_override: dict | None = None,
                         prop_state_line: str | None = None,
                         dance_cont: dict | None = None,
                         compact_locks: bool = False,
                         reference=None) -> dict:
    """The same prompt as structured JSON: shot / subject / scene /
    cinematography split into named keys, audio split into ambient /
    tempo / vocal_style sub-keys, and `dialogue.subtitles` as an
    explicit boolean — the shape Veo-style JSON workflows consume."""
    p = _parts(idea, genre, duration, aspect, camera, character,
               variant=variant, dialogue=dialogue, prop=prop,
               prop_fixed=prop_fixed, force_sequence=force_sequence,
               force_sequence_text=force_sequence_text,
               dance_style=dance_style, tempo=tempo,
               signature_override=signature_override,
               prop_state_line=prop_state_line, dance_cont=dance_cont,
               compact_locks=compact_locks, reference=reference)
    if shot is not None and not 1 <= shot <= len(p["beats"]):
        raise ValueError(f"shot must be between 1 and {len(p['beats'])}, got {shot}")
    timeline = [{"range": rng, "beat": beat.split(": ", 1)[1],
                 "start_snapshot_id": f"SNAP-{i:02d}",
                 "end_snapshot_id": f"SNAP-{i + 1:02d}",
                 "start_prop_state": p["prop"]["states"][i]["start"],
                 "end_prop_state": p["prop"]["states"][i]["end"],
                 "prop_action": p["prop"]["states"][i]["action"]}
                for i, (rng, beat) in enumerate(zip(p["beat_ranges"], p["beats"]))]
    if p["dance"]:
        for i, entry in enumerate(timeline):
            entry["choreography"] = {
                "style": p["dance"]["style"], "tempo": p["dance"]["tempo"],
                "bar": i + 1, "counts": "1-8",
                "phrase": p["dance"]["phrases"][i % len(p["dance"]["phrases"])],
            }
    if shot is not None:
        timeline = [timeline[shot - 1]]
    return {
        "format": "promptforge.cinematic/1",
        "idea": p["idea"],
        "genre": p["genre"],
        "duration_seconds": duration,
        "aspect_ratio": aspect,
        "shot": {
            "composition": (f"{p['frame']} frame, one clear establishing image per beat"
                            + (f"; {p['composition']}" if p["composition"] else "")),
            "camera": p["camera_anchor"],
            "camera_motion": p["camera_motion"],
        },
        "subject": p["who"],
        "scene": p["scene"],
        "visual_details": {
            "imperfections": p["flaws"],
            "atmosphere": p["grade"],
        },
        "cinematography": {
            **({"lighting": p["lighting"]} if p["lighting"] else {}),
            "camera_anchor": p["camera_anchor"],
            "camera_imperfections": p["camera_imperfections"],
            "colour_palette": p["colour_palette"],
        },
        "timeline": timeline,
        "audio": {
            "mode": "production audio only",
            "ambient": "the real sounds of the scene",
            "score": "none",
            "tempo": "natural, unscored timing",
            "vocal_style": {
                "delivery": "natural, unscripted",
                "note": "no dialogue unless scripted in the idea",
            },
        },
        "variant": p["variant"],
        "action_signature": p["action_signature"],
        "prop_lock": {"prop": "P01", "label": p["prop"]["label"],
                      "fixed": p["prop"]["fixed"]},
        "dance": ({"style": p["dance"]["style"],
                   "style_label": p["dance"]["style_label"],
                   "tempo": p["dance"]["tempo"],
                   "tempo_feel": p["dance"]["tempo_feel"],
                   "music": p["dance"]["music"],
                   "costume": p["dance"]["costume"]}
                  if p["dance"] else None),
        **({"reference_case": p["reference_case"]}
           if p["reference_case"] else {}),
        "reference_scope": p["reference_scope"],
        "dialogue": {"lines": p["dialogue_lines"], "subtitles": False,
                     "lip_sync": bool(p["dialogue_lines"])},
        "style_exclusions": p["exclusions"],
        "quality": p["quality"],
        "constraints": {
            "takes": "one single continuous shot",
            "duration_seconds": duration,
            "aspect_ratio": aspect,
        },
        "guardrails": p["guardrails"],
    }


_CHECKS: list[tuple[str, re.Pattern]] = [
    ("real camera body named", re.compile(r"IMAX|Alexa|Bolex|RED |Panavision camera|film camera", re.I)),
    ("lens named", re.compile(r"Panavision|Cooke|Zeiss|Leica|Switar|anamorphic lens", re.I)),
    ("focal length + aperture", re.compile(r"\d+\s*mm.*f/\d", re.I)),
    ("imperfections described", re.compile(r"scar|worn|torn|scratch|mud|stain|blemish|pores|chipped|fingerprint|wrinkled|scuffed|dust|crooked|squeaky|flickering|smudge|smudged|mismatched|sunburn|burn mark|loose thread|gone cold|curled|water damage|coffee ring|grass stain", re.I)),
    ("per-second / per-shot beats", re.compile(r"\d+\s*[-–]\s*\d+\s*s\b|shot \d", re.I)),
    ("camera movement rule", re.compile(r"handheld|locked-off|dolly|breath-like|single continuous shot", re.I)),
    ("empty / quiet ending", re.compile(r"no dialogue|no explosion|just the|ending:", re.I)),
    ("audio rule", re.compile(r"production audio|no score|sound only", re.I)),
    ("no-readable-text guardrail", re.compile(r"no readable text|no logos|blurred.*text|no text", re.I)),
    ("aspect ratio declared", re.compile(r"16:9|9:16|widescreen|vertical", re.I)),
    # v1.1 additions — structure checks, not just keyword presence:
    ("camera imperfections kept (focus/exposure/grain)",
     re.compile(r"focus breathing|autofocus|exposure (drift|shift|jump)|handheld judder|highlight roll-off|chromatic aberration|rolling shutter|sensor noise", re.I)),
    ("style exclusions listed",
     re.compile(r"style exclusions|excluded styles|not anime|not cartoon|not a? ?(video-game|game) render", re.I)),
    ("action cut points stated (non-final beats)",
     re.compile(r"cut (?:point|mid-action)[^.\n]{0,60}\d+\s*%|cut at \d+\s*%", re.I)),
]

_END_STATE_RE = re.compile(r"end state|ends on|final frame|holds on", re.I)
_START_STATE_RE = re.compile(
    r"start state|opens mid-action|resumes at \d+\s*%|continuous —|continuous from", re.I)


def _end_state_chain_ok(text: str) -> bool:
    """An end state alone is not continuity: the prompt must also
    chain it — a start state that resumes the previous beat's end
    state (same posture/motion/breath, new viewpoint). A beat that
    restarts from a still, neutral pose is the 'reset' that makes
    stitched clips feel lifeless."""
    return bool(_END_STATE_RE.search(text)) and bool(_START_STATE_RE.search(text))

_IMPERATIVE_NEGATIVE = re.compile(
    r"don'?t\b|do not\b|never\s+(show|add|use|include|render|put)\b", re.I)
_NAMED_NEGATIVE = re.compile(
    r"guardrails:|negative:|style exclusions|no logos|no readable text|no watermark|no text", re.I)


def _named_negatives_ok(text: str) -> bool:
    """Negatives must name the elements they exclude ('no logos,
    watermark, text artifacts'), not bark instructions at the model
    ('don't show walls') — named lists survive model translation,
    imperative sentences mostly get ignored or inverted."""
    if _IMPERATIVE_NEGATIVE.search(text):
        return False
    return bool(_NAMED_NEGATIVE.search(text)) or len(re.findall(r"\bno\s+[a-z]", text)) >= 2


def _flatten_json_text(text: str) -> str:
    """lint accepts a JSON prompt (e.g. `cinematic --format json`
    output): flatten every string value and check the joined text."""
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return text
    parts: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, str):
            parts.append(node)
        elif isinstance(node, dict):
            for k, v in node.items():
                if k in ("genre", "format"):
                    continue  # metadata, not prompt prose ("epic", "promptforge.cinematic/1")
                parts.append(str(k).replace("_", " "))
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(data)
    return "\n".join(parts)


# v1.2 aesthetic blacklist: empty filler words that name no camera,
# light, color or motion behaviour. Two independent high-star prompt
# ecosystems ban the same list; video weighting comes from word order,
# repetition and specificity, not numeric weight syntax.
_FILLER_RE = re.compile(
    r"\bcinematic\b|\bepic\b|\bstunning\b|\bmasterpiece\b|beautiful lighting|"
    r"dynamic camera|\b8k\b|hyper[- ]?realistic|highly detailed|"
    r"\boctane\b|unreal engine|\bvray\b|\(\s*[\w ]+:\s*\d+(?:\.\d+)?\s*\)",
    re.I)


def _no_filler_ok(text: str) -> bool:
    """No empty aesthetic filler: every quality claim must name a
    camera, a light direction, a color relation or a motion."""
    return not _FILLER_RE.search(text)


# v1.7 (zahT3/china study): the anchor must be the subject's own shape.
# A composition rule that forces one silhouette onto every subject
# ("the arc spans the full width, highest at the centre") makes the
# model squeeze scrolls, peaks and terraces into the same dome — the
# single root cause behind three "looks fake" complaints in that
# production. Forcing phrases pass only when the prompt declares the
# anchor as the subject's native geometry.
_ANCHOR_FORCING_RE = re.compile(
    r"spans? (?:the )?full width|highest at (?:the )?(?:horizontal )?(?:centre|center)|"
    r"semicircular (?:dome|arc|silhouette)|perfect (?:arc|dome)|"
    r"arc (?:runs|stretches|spans) across|dome-shaped silhouette|"
    r"one (?:smooth )?arc across|horizon-like arc|"
    r"every (?:shot|subject) (?:forms|makes) (?:a|the same) (?:arc|dome)",
    re.I)
_ANCHOR_NATIVE_RE = re.compile(
    r"subject'?s own (?:shape|curve|arc|silhouette)|native (?:curve|arc|shape|geometry) of|"
    r"the (?:hill|peak|ridge|roof|dune|wave|arch|dome|canopy|shoreline)'?s own|"
    r"anchor (?:is|:)[^.]{0,60}(?:own|native|natural)|"
    r"naturally (?:rounded|arched|curved)|its own rounded",
    re.I)


def _subject_native_anchor_ok(text: str) -> bool:
    """Composition anchors must be the subject's native geometry, not
    an imposed silhouette. A prompt that forces one arc/dome shape
    across subjects passes only if it declares the anchor as the
    subject's own shape (pick subjects that natively are the line)."""
    if not _ANCHOR_FORCING_RE.search(text):
        return True
    return bool(_ANCHOR_NATIVE_RE.search(text))


# v1.7 (zahT3/china study): material decides motion. Porcelain, paper,
# cloth and stone may hold still; fire, smoke, steam, water, hands and
# animals must move — a frozen flame or a motionless hand is the
# "fake" tell viewers name first. In fast-cut pieces a still shot
# longer than 0.6s also breaks the cadence the reference films keep.
_MOVING_MATERIAL_RE = re.compile(
    r"\b(?:fire|flame|flames|smoke|steam|waterfall|river|stream|waves?|"
    r"rain|snowfall|hands?|fingers?|horse|dog|cat|bird|animals?|crowd|"
    r"embers?|sparks?|bubbles?|water)\b", re.I)
_STATIC_DESC_RE = re.compile(
    r"\bfrozen\b|motionless|perfectly still|completely still|"
    r"static (?:shot|frame|image)|still frame|no movement|"
    r"held (?:perfectly )?still|stays? (?:completely )?still", re.I)
_MOTION_VERB_RE = re.compile(
    r"flicker|flow|rise|rising|drift|pour|gallop|run|walk|wave|"
    r"ripple|swirl|curl|billow|dance|move|moving|motion|flutter|"
    r"splash|steam rises|smoke curls|breath", re.I)
_STILL_DURATION_RE = re.compile(
    r"(?:still|static|frozen|held)[^.]{0,40}?(\d+(?:\.\d+)?)\s*(?:s\b|seconds?\b)|"
    r"(\d+(?:\.\d+)?)\s*(?:s\b|seconds?\b)[^.]{0,40}?(?:still|static|frozen)",
    re.I)
_FAST_CUT_RE = re.compile(
    r"fast[- ]cut|rapid (?:montage|cuts)|quick cuts|fast montage|"
    r"36 shots|hard cuts? every", re.I)


def _material_motion_ok(text: str) -> bool:
    """Inherently-moving materials must be given motion, and in
    fast-cut pieces no still shot may exceed 0.6s."""
    if _MOVING_MATERIAL_RE.search(text) and _STATIC_DESC_RE.search(text) \
            and not _MOTION_VERB_RE.search(text):
        return False
    if _FAST_CUT_RE.search(text):
        for m in _STILL_DURATION_RE.finditer(text):
            dur = m.group(1) or m.group(2)
            if dur and float(dur) > 0.6:
                return False
    return True


_FUNCTIONAL_CHECKS = [
    ("negatives named as elements, not instructions", _named_negatives_ok),
    ("explicit end state + chained start state", _end_state_chain_ok),
    ("no empty aesthetic filler words", _no_filler_ok),
    ("composition anchor is the subject's own shape",
     _subject_native_anchor_ok),
    ("material-motion rule (moving matter moves; fast-cut stills ≤0.6s)",
     _material_motion_ok),
]


# Quoted-action-text warnings (Omni observation): some video models
# render words wrapped in quotes inside ACTION/motion descriptions as
# literal on-screen text/subtitles. Decision: this is a warning-level
# sub-check under the existing "no-readable-text guardrail" item, NOT
# a 19th checklist item — the lint stays at 18 (docs and evals depend
# on max=18), and a prompt can score 18/18 while still carrying these
# warnings. Fix: strip the quotes and add a no-text clause.
_QUOTED_SPAN_RE = re.compile(
    r'"([^"\n]+?)"'
    r"|“([^”\n]+?)”"
    r"|«([^»\n]+?)»"
    r"|‘([^’\n]+?)’"
    r"|(?<![A-Za-z0-9])'([^'\n]+?)'(?![A-Za-z0-9])")
_ACTION_CUE_RE = re.compile(
    r"\b(?:says|saying|said|points|pointing|gesture|gestures|gesturing|"
    r"while|when|speaks|speaking|spoke|mouths|mouthing|whispers|"
    r"whispering|shouts|shouting|turns|turning|looks|looking|moves|"
    r"moving)\b|\bat the word\b|\bon the word\b", re.I)
_ACTION_LABEL_RE = re.compile(r"\b(?:action|motion|direction)\s*:", re.I)
# Explicit dialogue declarations: the quote after the label is the
# spoken line itself, which is legitimate — not a warning.
_DIALOGUE_LABEL_RE = re.compile(
    r"\b(?:dialogue|voiceover|voice-over|spoken line|narration|line|says)"
    r"\s*(?:\([^)]*\))?\s*:", re.I)
_NO_TEXT_CLAUSE_RE = re.compile(
    r"no\s+text\s+on\s+screen|no\s+readable\s+text|no\s+on-screen\s+text|"
    r"no\s+text\b|no\s+(?:burned-in\s+)?subtitles|no\s+subtitles", re.I)


def _span_word_count(inner: str) -> int:
    latin = len(re.findall(r"[A-Za-z0-9']+", inner))
    cjk = sum(1 for ch in inner if "一" <= ch <= "鿿")
    return latin + (cjk + 1) // 2


def _sentence_around(text: str, start: int, end: int) -> tuple[str, int]:
    """The sentence (or line) containing text[start:end], plus the
    offset where that sentence starts in the full text."""
    bounds = [text.rfind(c, 0, start) for c in ".!?\n"]
    ctx_start = max(bounds) + 1
    ctx_end = len(text)
    for c in ".!?\n":
        i = text.find(c, end)
        if i != -1:
            ctx_end = min(ctx_end, i + 1 if c != "\n" else i)
    return text[ctx_start:ctx_end], ctx_start


def _risky_quoted_spans(text: str) -> list[dict]:
    """Quoted spans that sit in an action/motion context (or are
    short non-dialogue quotes): the ones a model may paint on screen."""
    spans = []
    for m in _QUOTED_SPAN_RE.finditer(text):
        inner = next(g for g in m.groups() if g is not None)
        if not inner.strip():
            continue
        line_start = text.rfind("\n", 0, m.start()) + 1
        line_end = text.find("\n", m.end())
        line = text[line_start:line_end if line_end != -1 else len(text)]
        label = _DIALOGUE_LABEL_RE.search(line)
        if label and (m.start() - line_start) >= label.end():
            continue  # spoken line after a dialogue label: legitimate
        prev_start = text.rfind("\n", 0, max(0, line_start - 1)) + 1
        prev_line = text[prev_start:line_start].strip()
        if prev_line.endswith(":") and _DIALOGUE_LABEL_RE.search(prev_line):
            continue  # dialogue label on the line above
        raw_ctx, ctx_start = _sentence_around(text, m.start(), m.end())
        lead = len(raw_ctx) - len(raw_ctx.lstrip())
        context = raw_ctx.strip()
        cue = bool(_ACTION_CUE_RE.search(context)
                   or _ACTION_LABEL_RE.search(line))
        if cue or _span_word_count(inner) <= 4:
            spans.append({"start": m.start(), "end": m.end(),
                          "inner": inner, "context": context,
                          "rel_start": m.start() - ctx_start - lead,
                          "rel_end": m.end() - ctx_start - lead})
    return spans


def _strip_span_from_context(span: dict) -> str:
    ctx = span["context"]
    stripped = ctx[:span["rel_start"]] + span["inner"] + ctx[span["rel_end"]:]
    return re.sub(r"[ \t]{2,}", " ", stripped).strip()


def _append_no_text_clause(sentence: str) -> str:
    base = sentence.rstrip()
    if base.endswith((".", "!", "?")):
        base = base[:-1].rstrip()
    return f"{base}; no text on screen."


def quoted_action_text_warnings(text: str) -> list[dict]:
    """Warn about quoted words in action descriptions: some video
    models render them as literal on-screen text. Warning-level only
    — the 18-item lint score is unaffected."""
    clause_present = bool(_NO_TEXT_CLAUSE_RE.search(text))
    warnings = []
    for span in _risky_quoted_spans(text)[:10]:
        stripped = _strip_span_from_context(span)
        fix = stripped if clause_present else _append_no_text_clause(stripped)
        warnings.append({
            "rule": "quoted-action-text",
            "span": span["inner"],
            "context": span["context"],
            "message": ("quoted words in action descriptions may render "
                        "as on-screen text; remove the quotes and add a "
                        "no-text clause"),
            "fix": fix,
        })
    return warnings


def fix_quoted_action_text(text: str) -> str:
    """Strip quotes around risky spans and append a no-text clause
    once, if any risky span existed and no clause is present."""
    spans = _risky_quoted_spans(text)
    if not spans:
        return text
    result = text
    for span in reversed(spans):
        result = result[:span["start"]] + span["inner"] + result[span["end"]:]
    if not _NO_TEXT_CLAUSE_RE.search(text):
        result = _append_no_text_clause(result)
    return result


# ------------------------------------------------------------------
# Muse-ceiling warning family (v2.0). An empirical study of 205
# viral Muse prompts + 8 real MP4s (LiEvancool, 2026-12) measured
# the failure modes these checks encode: 19.5% of prompts claim
# specs the model ignores (720p/24fps/~10s native ceiling), 36.1%
# silently depend on reference images, 4-5 strong actions in 10s
# make the model self-cut and drift faces, sensory pieces die
# without an explicit sound layer, and prompt length is
# school-specific (401字 POV vs 3,758字 long scripts). All are
# warning-level: the 18-item score is untouched.
# ------------------------------------------------------------------

MUSE_CEILING = {"max_seconds": 10.0, "fps": 24, "height": 720}

_FAKE_RES_RE = re.compile(
    r"\b(?:4K|8K|UHD|ultra[ -]?hd)\b|超高清|4\s?K(?![a-z])", re.I)
_FAKE_FPS_RE = re.compile(
    r"\b(?:30|48|60|120)\s?(?:fps|帧(?:每秒)?|帧率)\b|"
    r"\b(?:30|60)\s?帧\b", re.I)
_DURATION_CLAIM_RE = re.compile(
    r"(?P<num>\d+(?:\.\d+)?)\s?(?:s\b|sec(?:onds?)?\b|秒)", re.I)
_ONE_TAKE_RE = re.compile(
    r"一镜到底|one[ -]?(?:take|shot)|single[ -]?(?:take|shot)|"
    r"no cuts?|不切镜|无剪辑", re.I)


def spec_honesty_warnings(text: str,
                          dialect: str | None = None) -> list[dict]:
    """Flag spec claims Muse cannot honour: 4K/8K, 30/60fps,
    single-generation durations over ~10s, one-take claims over
    10s. Applies to the muse dialect (and when no dialect is
    named, since Muse-class ceilings are the conservative
    default); other dialects have their own documented limits in
    ``dialects.validate_prompt_text``."""
    if dialect not in (None, "muse"):
        return []
    warnings: list[dict] = []

    def add(span: str, claim: str, fix: str) -> None:
        warnings.append({
            "rule": "spec-honesty",
            "span": span,
            "context": span,
            "message": (
                f"{claim} exceeds the Muse native ceiling "
                f"(720p, 24fps, ~10s per segment, no audio input) "
                f"— the model ignores it and the dead words dilute "
                f"the effective instructions"),
            "fix": fix,
        })

    for m in _FAKE_RES_RE.finditer(text):
        add(m.group(0), f"resolution claim {m.group(0)!r}",
            "delete the resolution claim; Muse renders 720p — "
            "spend the words on skin micro-detail and real "
            "optical behaviour instead")
    for m in _FAKE_FPS_RE.finditer(text):
        add(m.group(0), f"frame-rate claim {m.group(0)!r}",
            "delete the frame-rate claim; Muse renders 24fps")
    long_claims = []
    for m in _DURATION_CLAIM_RE.finditer(text):
        try:
            value = float(m.group("num"))
        except ValueError:
            continue
        if value > MUSE_CEILING["max_seconds"]:
            long_claims.append((m.group(0), value))
    for span, value in long_claims[:5]:
        add(span, f"single-generation duration {value:g}s",
            f"split into {max(2, round(value / 10))} acts of "
            f"≤10s each (see split_board_into_acts); never write "
            f"a >10s span as one generation")
    one_take = _ONE_TAKE_RE.search(text)
    if one_take and long_claims:
        add(one_take.group(0),
            f"one-take claim {one_take.group(0)!r} over a "
            f">{MUSE_CEILING['max_seconds']:g}s span",
            "drop the one-take claim or cut the span to ≤10s; "
            "overloaded 10s segments self-cut at ~6.8s anyway "
            "(MV033 measurement)")
    return warnings[:10]


def fix_spec_honesty(text: str) -> str:
    """Strip fake-spec claims: remove 4K/8K and 30/60fps tokens,
    rewrite >10s duration claims to a 10s segment note."""
    result = _FAKE_RES_RE.sub("", text)
    result = _FAKE_FPS_RE.sub("", result)

    def _cap(m: re.Match) -> str:
        value = float(m.group("num"))
        if value > MUSE_CEILING["max_seconds"]:
            return "10s (one act; split longer spans into ≤10s acts)"
        return m.group(0)

    result = _DURATION_CLAIM_RE.sub(_cap, result)
    return re.sub(r"[ \t]{2,}", " ", result).strip()


_REF_DEPENDENCY_RE = re.compile(
    r"参考图|第二张图|第一张图|第三张图|按照[^。\n]{0,12}图|"
    r"如图所示|按图|reference image|reference photo|"
    r"as shown in the (?:reference|image|photo)|"
    r"match(?:es)? the reference|@(?:Image|Video|Audio)\s*\d|"
    r"三视图|脸部特写图|定妆图|母图", re.I)


def reference_dependency_warnings(
        text: str, has_refs: bool | None = None) -> list[dict]:
    """Flag prompts that lean on reference images. 36.1% of viral
    Muse prompts require refs (multi-shot: 96.8%) yet the public
    library ships none — copying the text alone cannot reproduce
    them. ``has_refs`` says whether the board actually carries
    reference images: False → hard warning; None → unverifiable
    warning; True → clean."""
    hits = _REF_DEPENDENCY_RE.findall(text)
    if not hits or has_refs is True:
        return []
    severity = "error" if has_refs is False else "warning"
    if has_refs is False:
        message = (
            "prompt depends on reference images but none are "
            "attached — the model cannot know what to match "
            "(36.1% of viral prompts hide this dependency; "
            "multi-shot prompts: 96.8%)")
    else:
        message = (
            "prompt references images; verify reference images "
            "are actually attached before generating (text-only "
            "copies of ref-dependent prompts fail ~9 times in 10)")
    return [{
        "rule": "reference-dependency",
        "severity": severity,
        "span": hits[0],
        "context": hits[0],
        "message": message,
        "fix": ("attach the reference images the text names "
                "(full-body three-view + face close-up for "
                "multi-shot work), or rewrite the prompt to be "
                "self-contained"),
    }]


def ascii_ref_name(filename: str) -> str:
    """ASCII-safe reference filename: non-ASCII names trigger an
    upstream HTTP 400 on Muse reference upload. Transliteration
    is lossy by design — the point is a stable, uploadable name."""
    stem, dot, ext = filename.rpartition(".")
    if not dot:
        stem, ext = filename, ""
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "ref"
    safe_ext = re.sub(r"[^A-Za-z0-9]+", "", ext).lower() or "png"
    return f"{safe}.{safe_ext}"


def ref_filename_warnings(filenames) -> list[dict]:
    """Preflight: reference-image filenames must be ASCII."""
    warnings = []
    for name in filenames or []:
        name = str(name)
        if any(ord(ch) > 127 for ch in name):
            warnings.append({
                "rule": "reference-filename",
                "severity": "error",
                "span": name,
                "context": name,
                "message": (
                    f"reference filename {name!r} contains "
                    f"non-ASCII characters — Muse reference "
                    f"upload rejects it with HTTP 400"),
                "fix": f"rename to {ascii_ref_name(name)!r} before upload",
            })
    return warnings


# Strong action verbs: one occurrence ≈ one staged action. The
# MV033 measurement: 5 strong actions in 10s → self-cut at 6.79s
# + stranger face. Cap: 2-3 natural actions per 10s segment.
_STRONG_ACTIONS_EN = (
    "pulls", "drags", "opens", "tears", "feeds", "pinches",
    "leans", "kisses", "hugs", "grabs", "throws", "catches",
    "jumps", "spins", "dances", "runs", "chases", "hits",
    "kicks", "punches", "falls", "climbs", "pours", "stirs",
    "cuts", "bites", "chews", "swallows", "waves", "points",
    "turns", "lifts", "drops", "pushes", "shakes", "wipes",
    "applies", "sprays", "squeezes", "twists", "flips",
)
_STRONG_ACTIONS_ZH = (
    "拉进", "拆开", "拆", "喂", "捏", "靠", "撞", "抱", "亲",
    "抓", "扔", "接住", "跳", "转圈", "旋转", "跑", "追", "打",
    "踢", "摔", "爬", "倒", "搅拌", "切", "咬", "嚼", "挥",
    "指", "转身", "举起", "放下", "推", "摇", "擦", "涂", "喷",
    "挤", "拧", "翻", "甩", "扑", "躲", "冲",
)
_ACTION_EN_RE = re.compile(
    r"\b(?:" + "|".join(_STRONG_ACTIONS_EN) + r")\b", re.I)


def count_strong_actions(text: str) -> tuple[int, list[str]]:
    """Count strong staged actions (EN verb hits + ZH verb hits,
    longest-first so 拉进 does not also count as 拉）. Returns
    (count, matched verbs in order)."""
    found: list[str] = []
    found += [m.group(0).lower() for m in _ACTION_EN_RE.finditer(text)]
    zh_text = text
    for verb in sorted(_STRONG_ACTIONS_ZH, key=len, reverse=True):
        hits = zh_text.count(verb)
        if hits:
            found += [verb] * hits
            zh_text = zh_text.replace(verb, " ")
    return len(found), found


def action_density_warnings(text: str,
                            seconds: float = 10.0) -> list[dict]:
    """Warn when a ≤10s segment stages more than 3 strong
    actions. Measured failure: 4-5 actions in 10s → the model
    self-cuts at ~6.8s and a stranger face appears (MV033)."""
    count, verbs = count_strong_actions(text)
    cap = 3 if seconds <= 10 else max(3, round(seconds / 10 * 3))
    if count <= cap:
        return []
    return [{
        "rule": "action-density",
        "span": ", ".join(verbs[:8]),
        "context": f"{count} strong actions in {seconds:g}s",
        "message": (
            f"{count} strong actions in a {seconds:g}s segment "
            f"(cap {cap}): overloaded segments self-cut at "
            f"~6.8s and drift faces — measured on MV033 with 5 "
            f"actions (拉进/拆/喂/捏/靠撞）"),
        "fix": ("keep 2-3 natural actions per 10s; move the "
                "rest to the next segment/act"),
    }]


_SENSORY_CUE_RE = re.compile(
    r"ASMR|助眠|白噪音|雨声|雨打|雷声|风声|水声|溪流|海浪|"
    r"虫鸣|鸟鸣|soundscape|ambien(?:ce|t sound)|rain sounds?|"
    r"thunder|white noise|sleep sounds?|感官|沉浸式听", re.I)
_SOUND_LAYER_RE = re.compile(
    r"雨打|雨声|雷声|闷雷|风声|水声|滴水|溪流|海浪|虫鸣|鸟鸣|"
    r"环境音|环境拟音|拟音|音效|白噪音|落叶声|脚步声|呼吸声|"
    r"咀嚼|吞咽|敲击声|翻页声|sound of|sound[s]?\b|ambien|"
    r"audio layer|diegetic|foley|thunder|rain on|waves? crash",
    re.I)
_SENSORY_GENRES = {"asmr", "nature"}


def sound_layer_warnings(text: str,
                         genre: str | None = None) -> list[dict]:
    """Sensory/ASMR prompts must write the sound layer as the
    protagonist: Muse always emits audio, and an unspecified
    sound layer gets a cheap mismatched BGM that ruins the
    piece."""
    sensory = genre in _SENSORY_GENRES or bool(_SENSORY_CUE_RE.search(text))
    if not sensory or _SOUND_LAYER_RE.search(text):
        return []
    return [{
        "rule": "sound-layer",
        "span": (genre or "sensory cues"),
        "context": "no explicit sound description",
        "message": (
            "sensory/ASMR prompt without an explicit sound "
            "layer: Muse forces audio, so unspecified sound "
            "becomes a cheap mismatched BGM that ruins the "
            "piece — write the sound as the protagonist"),
        "fix": ("name the concrete sounds (e.g. 雨打荷叶、远处"
                "闷雷、窗纸轻响） and their rhythm; keep music "
                "out or subordinate"),
    }]


def length_budget_warnings(text: str,
                           genre: str | None = None) -> list[dict]:
    """Warn when a prompt's length is far outside its genre
    school's measured band: >1.8× the band top (static-detail
    weight starves motion) or, when the genre is explicit,
    <0.35× the band bottom (under-specified for the school)."""
    from .schools import genre_budget, prompt_length_units, school_of

    resolved = genre
    if resolved is None:
        try:
            from .core import detect_genre
            resolved, _ = detect_genre(text)
        except Exception:
            resolved = None
    if not resolved:
        return []
    budget = genre_budget(resolved)
    if budget is None:
        return []
    lo, hi = budget
    units = prompt_length_units(text)
    school = school_of(resolved) or {}
    if units > hi * 1.8:
        return [{
            "rule": "length-budget",
            "span": f"{units} units",
            "context": f"genre {resolved} band {lo}-{hi}",
            "message": (
                f"prompt is {units} length units, over 1.8× the "
                f"{resolved} school band ({lo}-{hi}, "
                f"{school.get('name', '')}): long static-detail "
                f"prompts applied to motion genres starve the "
                f"action — weight goes to the face, limbs go stiff"),
            "fix": ("cut static detail to fit the band; spend "
                    "words on strong verbs, beats and the sound "
                    "layer instead"),
        }]
    if genre is not None and units < lo * 0.35:
        return [{
            "rule": "length-budget",
            "span": f"{units} units",
            "context": f"genre {resolved} band {lo}-{hi}",
            "message": (
                f"prompt is {units} length units, under 0.35× "
                f"the {resolved} school band ({lo}-{hi}): "
                f"under-specified for this school — one-line "
                f"prompts ride the model's default taste and "
                f"cannot hold a consistent series style"),
            "fix": ("add the school's load-bearing detail "
                    "(anti-beautification list for fashion, "
                    "sound layer for sensory, subject lock for "
                    "drama) up into the band"),
        }]
    return []


def lint_prompt(text: str, *, dialect: str | None = None,
                genre: str | None = None,
                seconds: float | None = None,
                has_refs: bool | None = None) -> dict:
    if text.lstrip().startswith("{"):
        text = _flatten_json_text(text)
    passed = [name for name, pat in _CHECKS if pat.search(text)]
    missing = [name for name, pat in _CHECKS if not pat.search(text)]
    for name, fn in _FUNCTIONAL_CHECKS:
        (passed if fn(text) else missing).append(name)
    total = len(_CHECKS) + len(_FUNCTIONAL_CHECKS)
    # keep the report in checklist order regardless of the extra checks
    order = [name for name, _ in _CHECKS] + [name for name, _ in _FUNCTIONAL_CHECKS]
    passed.sort(key=order.index)
    missing.sort(key=order.index)
    # Warnings ride along without touching score/max: warning-level
    # sub-checks (quoted text, Muse ceiling honesty, reference
    # dependency, action density, sound layer, length budget) flag
    # failure modes measured in the wild without diluting the
    # 18-item score.
    warnings = quoted_action_text_warnings(text)
    from .motion import motion_text_warnings
    warnings += motion_text_warnings(text)
    warnings += spec_honesty_warnings(text, dialect=dialect)
    warnings += reference_dependency_warnings(text, has_refs=has_refs)
    warnings += action_density_warnings(text, seconds=seconds or 10.0)
    warnings += sound_layer_warnings(text, genre=genre)
    warnings += length_budget_warnings(text, genre=genre)
    return {"score": len(passed), "max": total,
            "passed": passed, "missing": missing,
            "warnings": warnings}
