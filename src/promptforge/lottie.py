"""Lottie export (v2.5) — motion specs to Lottie JSON.

The Lottie format (airbnb/lottie-web, MIT; JSON schema in
docs/json) is a public format: generating JSON involves no
code reuse. This module covers the minimal subset a motion
spec needs: composition header {v, fr, ip, op, w, h}, null
and shape layers, ks transform keyframes (p/s/r/o) with
bezier easing handles, rect/ellipse primitives with fill and
stroke. Springs are sampled every 2-3 frames into keyframes
(the format has no spring primitive). Text layers, masks and
expressions are outside the subset by design — words stay on
the subtitle track.

Input spec shape::

    {"name": "demo", "fps": 30, "width": 1080, "height": 1920,
     "duration_frames": 90,
     "layers": [
       {"name": "card", "type": "shape",
        "shape": {"kind": "rect", "size": [400, 240],
                  "fill": "#d8b25c", "radius": 24},
        "keyframes": {
          "position": [[0, [540, 1200]], [30, [540, 900]]],
          "opacity": [[0, 0], [12, 100]],
          "scale": {"spring": {"duration_ms": 600,
                               "bounce": 0.3},
                    "from": 80, "to": 100}},
        "easing": "ease-out"},
       {"name": "rig", "type": "null", "parent": null,
        "keyframes": {"rotation": [[0, 0], [90, 12]]}}]}

Keyframe entries are [frame, value] or [frame, value, easing]
(the easing INTO that keyframe; the first keyframe's easing
is ignored). Values: position [x, y], scale [x, y] or scalar
(percent), rotation degrees, opacity 0-100.
"""
from __future__ import annotations

import math

from .motion import (EASINGS, resolve_easing, spring_response,
                     spring_settle_frames)

LOTTIE_VERSION = "5.7.4"
_LAYER_TYPES = {"null": 3, "shape": 4}
_KS_KEYS = {"position": "p", "scale": "s", "rotation": "r",
            "opacity": "o", "anchor": "a"}


def _warn(rule: str, message: str, fix: str,
          level: str = "error") -> dict:
    return {"level": level, "rule": rule, "message": message,
            "fix": fix}


def _hex_rgb(value: str) -> list[float]:
    text = str(value).lstrip("#")
    if len(text) == 3:
        text = "".join(c * 2 for c in text)
    if len(text) != 6:
        raise ValueError(f"colour {value!r} must be #rgb or #rrggbb")
    return [int(text[i:i + 2], 16) / 255 for i in (0, 2, 4)] + [1.0]


def _easing_handles(easing_name: str) -> tuple[dict, dict]:
    """(out_handle, in_handle) for one segment's easing: the
    outgoing keyframe takes o=(x1,y1), the incoming takes
    i=(x2,y2) of the cubic-bezier. Non-bezier easings fall back
    to their closest bezier cousins; springs never reach here
    (they are sampled)."""
    spec = resolve_easing(easing_name)
    bez = spec.get("bezier")
    if bez is None:
        family = spec.get("family")
        direction = spec.get("direction", "out")
        if "overshoot" in spec:
            bez = EASINGS["back-out"]["bezier"]
        elif family == "anticipate":
            bez = (0.5, -0.2, 0.3, 1.0)
        elif spec.get("curve") == "expo":
            bez = (0.16, 1, 0.3, 1) if direction == "out" \
                else (0.7, 0, 0.84, 0)
        elif direction == "in":
            bez = EASINGS["ease-in"]["bezier"]
        elif direction == "inOut":
            bez = EASINGS["ease-in-out"]["bezier"]
        else:
            bez = EASINGS["ease-out"]["bezier"]
    x1, y1, x2, y2 = bez
    return {"x": [x1], "y": [y1]}, {"x": [x2], "y": [y2]}


def _spring_keyframes(spring_spec: dict, start_frame: float,
                      from_value, to_value, fps: float) -> list:
    """Sample a spring every 2-3 frames into [frame, value]
    pairs (vector values interpolate per component)."""
    step = 3 if fps >= 30 else 2
    settle = spring_settle_frames(spring_spec, fps)
    frames = list(range(0, settle + 1, step))
    if frames[-1] != settle:
        frames.append(settle)

    def blend(a, b, u):
        if isinstance(a, (list, tuple)):
            return [round(x + (y - x) * u, 3) for x, y in zip(a, b)]
        return round(a + (b - a) * u, 3)

    out = []
    for f in frames:
        u = spring_response(spring_spec, f / fps)
        out.append([start_frame + f, blend(from_value, to_value, u)])
    return out


def _normalise_value(channel: str, value):
    if channel == "position":
        return [float(value[0]), float(value[1]), 0.0]
    if channel == "scale":
        if isinstance(value, (int, float)):
            return [float(value), float(value), 100.0]
        return [float(value[0]), float(value[1]), 100.0]
    if channel == "anchor":
        return [float(value[0]), float(value[1]), 0.0]
    return float(value)


def _ks_property(channel: str, raw, default_easing: str,
                 fps: float) -> dict:
    """One ks property object {a, k} from keyframe pairs or a
    spring directive."""
    if isinstance(raw, dict) and "spring" in raw:
        pairs = _spring_keyframes(
            raw["spring"], float(raw.get("from_frame", 0)),
            raw.get("from", 0), raw.get("to", 1), fps)
        easing_name = "linear"  # sampled: segments are linear
        entries = [(f, v, easing_name) for f, v in pairs]
    elif isinstance(raw, (list, tuple)) and raw and \
            isinstance(raw[0], (list, tuple)):
        entries = []
        for item in raw:
            frame = float(item[0])
            value = item[1]
            easing_name = str(item[2]) if len(item) > 2 \
                else default_easing
            entries.append((frame, value, easing_name))
    else:
        return {"a": 0, "k": _normalise_value(channel, raw)}
    entries.sort(key=lambda e: e[0])
    keyframes = []
    for i, (frame, value, easing_name) in enumerate(entries):
        kf: dict = {"t": frame, "s": _normalise_value(channel, value)}
        if i + 1 < len(entries):
            kf["e"] = _normalise_value(channel, entries[i + 1][1])
            out_h, _in_h = _easing_handles(entries[i + 1][2])
            kf["o"] = out_h
        if i > 0:
            _out_h, in_h = _easing_handles(easing_name)
            kf["i"] = in_h
        keyframes.append(kf)
    if len(keyframes) == 1:
        return {"a": 0, "k": keyframes[0]["s"]}
    return {"a": 1, "k": keyframes}


def _shape_items(shape: dict) -> list[dict]:
    kind = str(shape.get("kind", "rect")).lower()
    size = shape.get("size", [100, 100])
    pos = shape.get("position", [0, 0])
    if kind == "rect":
        prim = {"ty": "rc", "d": 1, "s": {"a": 0, "k": [float(size[0]), float(size[1])]},
                "p": {"a": 0, "k": [float(pos[0]), float(pos[1])]},
                "r": {"a": 0, "k": float(shape.get("radius", 0))},
                "nm": "rect"}
    elif kind == "ellipse":
        prim = {"ty": "el", "d": 1, "s": {"a": 0, "k": [float(size[0]), float(size[1])]},
                "p": {"a": 0, "k": [float(pos[0]), float(pos[1])]},
                "nm": "ellipse"}
    else:
        raise ValueError(
            f"shape kind {kind!r} outside the export subset "
            "(rect, ellipse)")
    items = [prim]
    if shape.get("fill"):
        items.append({"ty": "fl", "c": {"a": 0, "k": _hex_rgb(shape["fill"])},
                      "o": {"a": 0, "k": float(shape.get("fill_opacity", 100))},
                      "r": 1, "nm": "fill"})
    if shape.get("stroke"):
        items.append({"ty": "st", "c": {"a": 0, "k": _hex_rgb(shape["stroke"])},
                      "o": {"a": 0, "k": 100},
                      "w": {"a": 0, "k": float(shape.get("stroke_width", 2))},
                      "lc": 2, "lj": 2, "nm": "stroke"})
    items.append({"ty": "tr", "p": {"a": 0, "k": [0, 0]},
                  "a": {"a": 0, "k": [0, 0]},
                  "s": {"a": 0, "k": [100, 100]},
                  "r": {"a": 0, "k": 0}, "o": {"a": 0, "k": 100},
                  "nm": "transform"})
    return [{"ty": "gr", "it": items, "nm": "group"}]


def build_lottie(spec: dict) -> dict:
    """Motion spec -> Lottie JSON dict (minimal subset).
    Layers render top-first in Lottie, so the spec's layer
    order is reversed on export (spec order = back-to-front)."""
    if not isinstance(spec, dict):
        raise ValueError("lottie spec must be a dict")
    fps = float(spec.get("fps", 30))
    duration = spec.get("duration_frames")
    if duration is None:
        duration = round(float(spec.get("duration_s", 3)) * fps)
    duration = int(duration)
    layers_in = spec.get("layers") or []
    if not layers_in:
        raise ValueError("lottie spec needs at least one layer")
    layers = []
    for idx, layer in enumerate(reversed(layers_in)):
        ltype = str(layer.get("type", "shape")).lower()
        if ltype not in _LAYER_TYPES:
            raise ValueError(
                f"layer type {ltype!r} outside the export subset "
                f"{sorted(_LAYER_TYPES)}")
        default_easing = str(layer.get("easing", "ease-out"))
        keyframes = layer.get("keyframes") or {}
        ks = {}
        for channel, ks_key in _KS_KEYS.items():
            if channel in keyframes:
                ks[ks_key] = _ks_property(
                    channel, keyframes[channel], default_easing, fps)
        ks.setdefault("a", {"a": 0, "k": [0, 0, 0]})
        ks.setdefault("p", {"a": 0, "k": [0, 0, 0]})
        ks.setdefault("s", {"a": 0, "k": [100, 100, 100]})
        ks.setdefault("r", {"a": 0, "k": 0})
        ks.setdefault("o", {"a": 0, "k": 100})
        out_layer = {
            "ddd": 0, "ind": idx + 1, "ty": _LAYER_TYPES[ltype],
            "nm": str(layer.get("name", f"layer-{idx + 1}")),
            "sr": 1, "ks": ks, "ao": 0,
            "ip": float(layer.get("in_frame", 0)),
            "op": float(layer.get("out_frame", duration)),
            "st": float(layer.get("start_frame", 0)),
            "bm": 0,
        }
        if layer.get("parent") is not None:
            out_layer["parent"] = int(layer["parent"])
        if ltype == "shape":
            out_layer["shapes"] = _shape_items(layer.get("shape") or {})
        layers.append(out_layer)
    doc = {"v": LOTTIE_VERSION, "fr": fps, "ip": 0, "op": duration,
           "w": int(spec.get("width", 1080)),
           "h": int(spec.get("height", 1920)),
           "nm": str(spec.get("name", "promptforge-motion")),
           "ddd": 0, "assets": [], "layers": layers}
    problems = validate_lottie(doc)
    errors = [p for p in problems if p["level"] == "error"]
    if errors:
        raise ValueError(errors[0]["message"])
    return doc


def validate_lottie(doc) -> list[dict]:
    """Structural validation of a Lottie document against the
    export subset: composition fields, layer types, ks shape,
    keyframe ordering and easing handles."""
    findings: list[dict] = []
    if not isinstance(doc, dict):
        return [_warn("lottie.doc", "lottie document is not an object",
                      "pass a dict from build_lottie()")]
    for field in ("v", "fr", "ip", "op", "w", "h", "layers"):
        if field not in doc:
            findings.append(_warn(
                "lottie.comp", f"composition missing field {field!r}",
                "a Lottie comp needs v/fr/ip/op/w/h/layers"))
    if findings:
        return findings
    if not (isinstance(doc["fr"], (int, float)) and doc["fr"] > 0):
        findings.append(_warn("lottie.comp", "fr must be positive",
                              "set fr to the frame rate (e.g. 30)"))
    if not doc["op"] > doc["ip"]:
        findings.append(_warn(
            "lottie.comp", "op must exceed ip",
            "op is the out-point frame (duration in frames)"))
    if not isinstance(doc["layers"], list) or not doc["layers"]:
        findings.append(_warn("lottie.layers", "no layers",
                              "add at least one null/shape layer"))
        return findings
    for i, layer in enumerate(doc["layers"]):
        if not isinstance(layer, dict):
            findings.append(_warn(
                "lottie.layer", f"layer {i} is not an object",
                "layers are objects with ty/ks/ip/op"))
            continue
        if layer.get("ty") not in (3, 4):
            findings.append(_warn(
                "lottie.layer",
                f"layer {i} ty {layer.get('ty')!r} outside the "
                "subset (3 null, 4 shape)",
                "use ty 3 (null) or 4 (shape)"))
        ks = layer.get("ks")
        if not isinstance(ks, dict):
            findings.append(_warn(
                "lottie.ks", f"layer {i} has no ks transform",
                "every layer carries ks {a,p,s,r,o}"))
            continue
        for prop in ("a", "p", "s", "r", "o"):
            entry = ks.get(prop)
            if not isinstance(entry, dict) or "k" not in entry:
                findings.append(_warn(
                    "lottie.ks",
                    f"layer {i} ks.{prop} missing or malformed",
                    "ks properties are {a: 0|1, k: value|keyframes}"))
                continue
            if entry.get("a") == 1:
                kfs = entry["k"]
                if not isinstance(kfs, list) or len(kfs) < 2:
                    findings.append(_warn(
                        "lottie.keyframes",
                        f"layer {i} ks.{prop} animated with "
                        "fewer than 2 keyframes",
                        "animated properties need >= 2 keyframes"))
                    continue
                times = [kf.get("t") for kf in kfs
                         if isinstance(kf, dict)]
                if times != sorted(times):
                    findings.append(_warn(
                        "lottie.keyframes",
                        f"layer {i} ks.{prop} keyframes not "
                        "sorted by t",
                        "order keyframes by frame"))
                for j, kf in enumerate(kfs):
                    if not isinstance(kf, dict) or "s" not in kf:
                        findings.append(_warn(
                            "lottie.keyframes",
                            f"layer {i} ks.{prop} keyframe {j} "
                            "has no s value",
                            "each keyframe is {t, s, e?, i?, o?}"))
                    elif j < len(kfs) - 1 and not kf.get("h") \
                            and "o" not in kf:
                        findings.append(_warn(
                            "lottie.keyframes",
                            f"layer {i} ks.{prop} keyframe {j} "
                            "has no out-handle o",
                            "non-hold keyframes carry bezier "
                            "handles i/o"))
        if layer.get("ty") == 4 and not layer.get("shapes"):
            findings.append(_warn(
                "lottie.shapes",
                f"shape layer {i} carries no shapes",
                "shape layers need a shapes array (gr/rc/el/fl)"))
    return findings


def demo_lottie(personality: str = "playful") -> dict:
    """A small valid demo document from a motion personality:
    a card springs in, a dot orbits — proof the export plays."""
    from .motion import shot_motion_spec

    spec = shot_motion_spec(personality, "Hook")
    lo, hi = spec["duration_ms"]
    mid = (lo + hi) // 2
    return build_lottie({
        "name": f"promptforge-demo-{personality}",
        "fps": 30, "width": 1080, "height": 1920,
        "duration_frames": 90,
        "layers": [
            {"name": "backdrop", "type": "shape",
             "shape": {"kind": "rect", "size": [1080, 1920],
                       "fill": "#101013"},
             "keyframes": {"position": [[0, [540, 960]]]}},
            {"name": "card", "type": "shape",
             "shape": {"kind": "rect", "size": [640, 360],
                       "fill": "#d8b25c", "radius": 28},
             "easing": spec["easing"],
             "keyframes": {
                 "position": [[0, [540, 1250]], [18, [540, 900]]],
                 "opacity": [[0, 0], [10, 100]],
                 "scale": {"spring": {"duration_ms": mid,
                                      "bounce": spec["spring"]["bounce"]},
                           "from": 80, "to": 100}}},
            {"name": "dot", "type": "shape",
             "shape": {"kind": "ellipse", "size": [90, 90],
                       "fill": "#35d07f"},
             "keyframes": {
                 "position": [[20, [300, 700]], [45, [780, 700]],
                              [70, [540, 520]]],
                 "opacity": [[20, 0], [28, 100], [84, 100],
                             [90, 0]]}},
        ]})
