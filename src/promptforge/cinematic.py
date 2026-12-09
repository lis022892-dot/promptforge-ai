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
            f"Camera rules: {p['camera_motion']}. "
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
        f"Camera rules: {p['camera_motion']}. "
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


def lint_prompt(text: str) -> dict:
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
    return {"score": len(passed), "max": total,
            "passed": passed, "missing": missing}
