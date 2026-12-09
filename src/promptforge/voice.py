"""Voice direction and take QC for dialogue films.

Two jobs, both zero-dependency:

1. Direction — turn a dialogue line into a directed voice spec
   (emotion arc, stress word, pauses, pace) so generated speech stops
   sounding flat. Generic "young voice" prompts produce average,
   monotone delivery; a directed spec gives the generator decisions
   to perform. The same direction maps to Chatterbox parameters for
   the local-GPU route.

2. Take QC — measure generated takes (pitch movement in semitones,
   pause structure, speech rate) with pure-stdlib WAV analysis and
   rank them, so multi-take selection is quantitative instead of
   vibes. Flat intonation is the main failure this catches.
"""
from __future__ import annotations

import json
import math
import re
import struct
import wave

# ---------------------------------------------------------------------------
# Direction
# ---------------------------------------------------------------------------

_BEAT_EMOTION = {
    "Hook": "curious",
    "Build": "warm",
    "Detail": "soft",
    "Turn": "hesitant",
    "Payoff": "resolved",
    "Callback": "nostalgic",
    "Button": "quiet",
    "Reaction": "surprised",
}

_EMOTION_TEXT = {
    "curious": "curious, leaning in, pitch rising at the end",
    "teasing": "playful and teasing, a smile audible in the voice",
    "warm": "warm and relaxed, unhurried",
    "soft": "soft and close, almost a murmur",
    "hesitant": "hesitant, thinking while speaking, small pauses",
    "resolved": "warm and resolved, settled and sure",
    "nostalgic": "nostalgic, gentle, slightly wistful",
    "quiet": "quiet and calm, low energy",
    "surprised": "genuinely surprised, quick intake of breath",
    "energized": "energized and bright, forward momentum",
}

# Chatterbox (local GPU route) parameter mapping per emotion.
_CHATTERBOX = {
    "curious": (0.65, 0.5),
    "teasing": (0.7, 0.5),
    "warm": (0.5, 0.5),
    "soft": (0.4, 0.5),
    "hesitant": (0.45, 0.5),
    "resolved": (0.5, 0.5),
    "nostalgic": (0.45, 0.5),
    "quiet": (0.35, 0.5),
    "surprised": (0.75, 0.5),
    "energized": (0.8, 0.5),
}

_PACE = {  # target words per second of voiced speech
    "curious": 2.7, "teasing": 2.8, "warm": 2.5, "soft": 2.3,
    "hesitant": 2.1, "resolved": 2.5, "nostalgic": 2.3,
    "quiet": 2.2, "surprised": 3.0, "energized": 3.1,
}

_STOP = set("the a an and or but if of to in on at for with is it its "
            "i you he she we they me him her us them my your his our "
            "this that so do did does have has had be been am are was were".split())
_NEG = {"can't", "cannot", "never", "no", "not", "don't", "won't", "isn't", "didn't"}


def _words(line: str) -> list[str]:
    return re.findall(r"[A-Za-z']+", line)


def _stress_word(line: str, emotion: str) -> str:
    words = _words(line)
    if not words:
        return ""
    lower = [w.lower() for w in words]
    for w in lower:
        if w in _NEG:
            return w
    content = [w for w in lower if w not in _STOP]
    if not content:
        return lower[-1]
    if emotion == "energized":
        return content[0]
    return content[-1]


def direct_line(line: str, beat: str = "", speaker: str = "",
                engine: str | None = None, use: str = "commercial") -> dict:
    """Direct one dialogue line: emotion, stress, pauses, pace.

    The result always carries a structured voice-design spec
    (``voice_design``). When ``engine`` is given it also carries a
    license guard verdict for the intended ``use``
    (commercial/personal) — blocked engines warn and name a cleared
    alternative instead of silently producing unusable output.
    """
    text = (line or "").strip()
    emotion = _BEAT_EMOTION.get(beat, "warm")
    pauses = []
    if "..." in text or "…" in text:
        emotion = "hesitant"
        pauses.append({"at": "ellipsis", "seconds": 0.4})
    if text.endswith("?"):
        emotion = "curious" if emotion in ("warm", "curious") else emotion
    if text.endswith("!"):
        emotion = "energized"
    if re.search(r"\b(really|wait|what|wow)\b", text, re.I) and emotion == "warm":
        emotion = "surprised"
    words = _words(text)
    if len(words) >= 9 and not pauses:
        pauses.append({"at": "midpoint", "seconds": 0.3})
    stress = _stress_word(text, emotion)
    exg, cfg = _CHATTERBOX[emotion]
    out = {
        "line": text,
        "beat": beat,
        "speaker": speaker,
        "emotion": emotion,
        "emotion_text": _EMOTION_TEXT[emotion],
        "stress_word": stress,
        "pace_wps": _PACE[emotion],
        "pauses": pauses,
        "chatterbox": {"exaggeration": exg, "cfg_weight": cfg},
    }
    out["voice_design"] = voice_design_spec(out, speaker)
    if engine:
        out["license"] = license_guard(engine, use)
    return out


def voice_spec(direction: dict, speaker_profile: str = "") -> str:
    """Prompt-ready directed voice description for one line."""
    profile = speaker_profile or "young voice, early twenties, clear and natural"
    parts = [profile, direction["emotion_text"]]
    if direction.get("stress_word"):
        parts.append(f"stress on '{direction['stress_word']}'")
    for p in direction.get("pauses", []):
        if p["at"] == "ellipsis":
            parts.append("a short thinking pause at the ellipsis")
        else:
            parts.append("a brief breath pause mid-line")
    return "; ".join(parts)


def voice_plan(board: dict, dialogue: dict) -> str:
    """Markdown voice plan: per-line direction + take/QC protocol."""
    lines = [
        "## Voice direction (per line)",
        "",
        "Flat delivery comes from undirected prompts. Each line below "
        "carries a directed spec (emotion, stress word, pauses, pace); "
        "generate 3 takes per line and pick with `promptforge voice-qc` "
        "(gates: pitch movement >= 3.5 semitones, natural pauses, "
        "2.2-3.4 words/s). Sentence gaps in the edit: 0.6-0.9 s.",
        "",
    ]
    beats = {s.get("index"): s.get("beat", "") for s in board.get("shots", [])}
    if dialogue:
        for idx in sorted(dialogue):
            d = direct_line(dialogue[idx], beat=beats.get(idx, ""))
            lines.append(f"### Shot {idx}: \"{dialogue[idx]}\"")
            lines.append(f"- Direction: {d['emotion']} — {d['emotion_text']}; "
                         f"stress '{d['stress_word']}'; pace ~{d['pace_wps']} wps")
            lines.append(f"- Prompt spec: {voice_spec(d)}")
            lines.append(f"- Chatterbox (local GPU): exaggeration "
                         f"{d['chatterbox']['exaggeration']}, cfg_weight "
                         f"{d['chatterbox']['cfg_weight']}")
            lines.append("")
    else:
        lines.append("- No dialogue lines in this package.")
        lines.append("")
    lines += [
        "Routes: native synced speech (line + directed spec in the "
        "generation prompt) keeps lip-sync from the same source; the "
        "local-GPU route (Chatterbox clone of a synthetic reference "
        "voice + MuseTalk lip-sync) separates voice from picture and "
        "allows per-line emotion control. Verify either route with "
        "word-level transcription against the line.",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Engine markup: the same direction, rendered per engine
# ---------------------------------------------------------------------------

_DIA_NONVERBAL = {
    "surprised": ("(gasps) ", ""),
    "teasing": ("", " (laughs)"),
    "hesitant": ("(sighs) ", ""),
}


def engine_markup(direction: dict, speaker_profile: str = "") -> dict:
    """Render one directed line for each local engine.

    Dia takes a dialogue transcript with [S1]/[S2] tags and sparse
    nonverbal tags; Qwen3-TTS and CosyVoice take natural-language
    instructions. Chatterbox parameters already live in the direction.
    """
    line = direction["line"]
    pre, post = _DIA_NONVERBAL.get(direction["emotion"], ("", ""))
    dia = f"[S1] {pre}{line}{post}".strip()
    spec = direction.get("voice_design")
    if spec:
        rendered = spec["rendered"]
        return {"dia": dia, "qwen_instruct": rendered["qwen_instruct"],
                "cosyvoice_instruct": rendered["cosyvoice_instruct"],
                "chatterbox": direction["chatterbox"]}
    profile = speaker_profile or "young voice, early twenties, clear and natural"
    qwen = (f"{profile}. {direction['emotion_text'].capitalize()}. "
            f"Stress the word '{direction['stress_word']}'. "
            f"Speaking pace about {direction['pace_wps']} words per second.")
    cosy = (f"{direction['emotion']} tone, stress '{direction['stress_word']}', "
            f"pace {direction['pace_wps']} wps")
    return {"dia": dia, "qwen_instruct": qwen, "cosyvoice_instruct": cosy,
            "chatterbox": direction["chatterbox"]}


def direct_scene(turns, engine: str | None = None,
                 use: str = "commercial") -> dict:
    """Direct a whole dialogue scene.

    turns: list of (speaker, line) or (speaker, line, beat). Speaker
    changes get a reaction gap (0.6-0.9 s); same-speaker continuations
    get a breath gap (0.3 s). Returns per-turn directions, a Dia
    transcript ([S1]/[S2] by first-appearance order), and markdown.
    With ``engine`` set, the result carries a license guard verdict
    for the intended ``use`` and the markdown repeats any warning.
    """
    speakers = []
    out_turns = []
    for i, t in enumerate(turns):
        speaker, line = t[0], t[1]
        beat = t[2] if len(t) > 2 else ""
        if speaker not in speakers:
            speakers.append(speaker)
        d = direct_line(line, beat=beat, speaker=speaker)
        gap = 0.0
        if i > 0:
            gap = 0.75 if turns[i - 1][0] != speaker else 0.3
        out_turns.append({"speaker": speaker, "line": line,
                          "direction": d, "gap_before_s": gap})
    tag = {s: f"[S{min(i + 1, 2)}]" for i, s in enumerate(speakers)}
    dia_parts = []
    for t in out_turns:
        pre, post = _DIA_NONVERBAL.get(t["direction"]["emotion"], ("", ""))
        dia_parts.append(f"{tag[t['speaker']]} {pre}{t['line']}{post}".strip())
    dia_transcript = " ".join(dia_parts)
    lines = ["# Voice scene direction", ""]
    for t in out_turns:
        d = t["direction"]
        gap = f" (gap {t['gap_before_s']}s)" if t["gap_before_s"] else ""
        lines.append(f"- **{t['speaker']}**{gap}: \"{t['line']}\" — "
                     f"{d['emotion']}, stress '{d['stress_word']}', "
                     f"~{d['pace_wps']} wps")
    lines += ["", "## Dia transcript (dialogue-native engines)", "",
              dia_transcript, "",
              "Generate per-line takes (Chatterbox/Qwen3-TTS) with the "
              "gaps above, or the whole transcript in one Dia pass; "
              "rank takes with `promptforge voice-qc`.", ""]
    out = {"turns": out_turns, "dia_transcript": dia_transcript}
    if engine:
        guard = license_guard(engine, use)
        out["license"] = guard
        if guard["warning"]:
            lines += [f"**License warning:** {guard['warning']}", ""]
    out["markdown"] = "\n".join(lines)
    return out


# ---------------------------------------------------------------------------
# WAV analysis (pure stdlib)
# ---------------------------------------------------------------------------

def _read_wav_float(path: str):
    """Minimal RIFF reader for IEEE-float WAVs (format 3), which the stdlib
    wave module rejects. Chatterbox/Qwen3-TTS write float32 WAVs."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a WAV file")
    fmt = None
    pcm = None
    pos = 12
    while pos + 8 <= len(data):
        cid = data[pos:pos + 4]
        size = struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if cid == b"fmt ":
            fmt = struct.unpack("<HHIIHH", body[:16])
        elif cid == b"data":
            pcm = body
        pos += 8 + size + (size % 2)
    if fmt is None or pcm is None:
        raise ValueError("missing fmt/data chunk")
    audio_format, n_ch, sr, _rate, _align, bits = fmt
    if audio_format != 3 or bits != 32:
        raise ValueError(f"unsupported WAV format {audio_format}/{bits}")
    samples = list(struct.unpack(f"<{len(pcm) // 4}f", pcm))
    if n_ch > 1:
        samples = [sum(samples[i:i + n_ch]) / n_ch
                   for i in range(0, len(samples) - n_ch + 1, n_ch)]
    return samples, sr


def _read_wav(path: str):
    try:
        with wave.open(path, "rb") as w:
            n_ch, width, sr, n = (w.getnchannels(), w.getsampwidth(),
                                  w.getframerate(), w.getnframes())
            raw = w.readframes(n)
    except wave.Error:
        return _read_wav_float(path)
    if width == 2:
        samples = list(struct.unpack(f"<{len(raw)//2}h", raw))
        scale = 32768.0
    elif width == 1:
        samples = [b - 128 for b in raw]
        scale = 128.0
    elif width == 4:
        samples = list(struct.unpack(f"<{len(raw)//4}i", raw))
        scale = 2147483648.0
    elif width == 3:
        samples = []
        for i in range(0, len(raw) - 2, 3):
            v = raw[i] | (raw[i + 1] << 8) | (raw[i + 2] << 16)
            if v >= 1 << 23:
                v -= 1 << 24
            samples.append(v)
        scale = 8388608.0
    else:
        raise ValueError(f"unsupported sample width {width}")
    if n_ch > 1:
        samples = [sum(samples[i:i + n_ch]) / n_ch
                   for i in range(0, len(samples) - n_ch + 1, n_ch)]
    return [s / scale for s in samples], sr


def _downsample(x, sr, target=8000):
    if sr <= target:
        return x, sr
    step = sr / target
    out, pos = [], 0.0
    while int(pos) < len(x):
        out.append(x[int(pos)])
        pos += step
    return out, target


def _f0_track(x, sr):
    """Autocorrelation F0 per 40ms frame, 10ms hop. Returns (f0s, energies)."""
    frame = int(sr * 0.040)
    hop = int(sr * 0.010)
    min_lag = int(sr / 400)
    max_lag = int(sr / 60)
    f0s, energies = [], []
    hann = [0.5 - 0.5 * math.cos(2 * math.pi * i / (frame - 1)) for i in range(frame)]
    for start in range(0, max(1, len(x) - frame), hop):
        seg = [x[start + i] * hann[i] for i in range(frame)]
        energies.append(math.sqrt(sum(v * v for v in seg) / frame))
        c0 = sum(v * v for v in seg)
        if c0 <= 1e-12:
            f0s.append(0.0)
            continue
        best_lag, best = 0, 0.0
        hi = min(max_lag, frame - 1)
        for lag in range(min_lag, hi):
            c = 0.0
            for i in range(frame - lag):
                c += seg[i] * seg[i + lag]
            if c > best:
                best, best_lag = c, lag
        f0s.append(sr / best_lag if best_lag and best / c0 > 0.35 else 0.0)
    return f0s, energies


def _percentile(vals, q):
    if not vals:
        return 0.0
    s = sorted(vals)
    k = (len(s) - 1) * q
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def analyze_wav(path: str) -> dict:
    """Measure one take: pitch movement, pauses, rate, voiced fraction."""
    x, sr = _read_wav(path)
    dur = len(x) / sr if sr else 0.0
    xd, srd = _downsample(x, sr)
    f0, energy = _f0_track(xd, srd)
    hop_s = 0.010
    voiced_f0 = [v for v in f0 if v > 0]
    med = _percentile(voiced_f0, 0.5)
    p10, p90 = _percentile(voiced_f0, 0.10), _percentile(voiced_f0, 0.90)
    semis = 12 * math.log2(p90 / p10) if p10 > 0 and p90 > p10 else 0.0
    thr = _percentile(energy, 0.90) * 0.12 if energy else 0.0
    pauses, run = [], 0
    for e in energy:
        if e < thr:
            run += 1
        else:
            if run * hop_s >= 0.15:
                pauses.append(round(run * hop_s, 2))
            run = 0
    voiced_s = sum(1 for v in f0 if v > 0) * hop_s
    # loudness dynamics: dB spread of voiced-frame RMS (flat takes are
    # loudness-flat too, not just pitch-flat)
    voiced_e = [e for e, f in zip(energy, f0) if f > 0 and e > 0]
    if len(voiced_e) > 5:
        lo = _percentile(voiced_e, 0.10)
        hi = _percentile(voiced_e, 0.90)
        loud_dyn = 20 * math.log10(hi / lo) if lo > 0 else 0.0
    else:
        loud_dyn = 0.0
    # terminal rise: last voiced 300 ms vs the 300 ms before it
    rise = 1.0
    idx = [i for i, f in enumerate(f0) if f > 0]
    if len(idx) > 60:
        tail = [f0[i] for i in idx[-30:]]
        before = [f0[i] for i in idx[-60:-30]]
        mb = sum(before) / len(before)
        rise = (sum(tail) / len(tail)) / mb if mb > 0 else 1.0
    return {
        "path": path,
        "duration_s": round(dur, 2),
        "median_f0_hz": round(med, 1),
        "f0_range_semitones": round(semis, 2),
        "voiced_fraction": round(voiced_s / dur, 3) if dur else 0.0,
        "voiced_s": round(voiced_s, 2),
        "pauses_s": pauses,
        "pause_count": len(pauses),
        "loudness_dynamics_db": round(loud_dyn, 1),
        "terminal_rise": round(rise, 3),
    }


# Transcription verifies words only; it cannot tell a male voice from
# a female one or judge naturalness (a model once gave a female
# character a male voice and repeated the last line — only listening
# caught it). Machine checks words; ears check identity/naturalness.
_LISTEN_TEST_NOTE = (
    "Transcription verifies words only — it cannot judge speaker "
    "gender or naturalness. A human must listen to the take before it "
    "ships (机器查台词，人耳查像不像）。")


def gender_sanity(median_f0_hz: float, expected_gender: str,
                  age_band: str = "young adult") -> dict:
    """Sanity-check measured median F0 against the expected speaker
    gender/age pitch band (`_PITCH_RANGES`). Inside the band: match;
    within 15% outside an edge: borderline; beyond: mismatch. If the
    F0 sits inside the opposite gender's band, the reason says so."""
    gender = (expected_gender or "").strip().lower()
    if gender not in ("female", "male", "unspecified"):
        gender = "unspecified"
    band_name = (age_band or "young adult").strip().lower() or "young adult"
    try:
        f0 = float(median_f0_hz)
    except (TypeError, ValueError):
        f0 = 0.0
    band = _PITCH_RANGES.get((gender, band_name)) if gender != "unspecified" else None
    base = {"expected_gender": gender, "age_band": band_name,
            "median_f0_hz": f0,
            "expected_band_hz": list(band) if band else None}
    if gender == "unspecified":
        return {**base, "verdict": "unknown",
                "reason": ("no expected gender given; F0 alone cannot "
                           "confirm speaker identity")}
    if band is None:
        return {**base, "verdict": "unknown",
                "reason": f"unknown age band {band_name!r}; cannot check F0"}
    if f0 <= 0:
        return {**base, "verdict": "unknown",
                "reason": "no voiced F0 measured; cannot check speaker gender"}
    lo, hi = band
    opp_gender = "male" if gender == "female" else "female"
    opp = _PITCH_RANGES.get((opp_gender, band_name))
    opp_note = ""
    if opp and opp[0] <= f0 <= opp[1]:
        opp_note = (f"; median F0 sits inside the {opp_gender} band "
                    f"({opp[0]}-{opp[1]} Hz) — sounds {opp_gender}-range")
    if lo <= f0 <= hi:
        return {**base, "verdict": "match",
                "reason": (f"median F0 {f0:g} Hz is inside the expected "
                           f"{gender} {band_name} band ({lo}-{hi} Hz)")}
    if f0 < lo and f0 >= lo * 0.85:
        return {**base, "verdict": "borderline",
                "reason": (f"median F0 {f0:g} Hz is just below the expected "
                           f"{gender} {band_name} band ({lo}-{hi} Hz), "
                           f"within 15% of the edge{opp_note}")}
    if f0 > hi and f0 <= hi * 1.15:
        return {**base, "verdict": "borderline",
                "reason": (f"median F0 {f0:g} Hz is just above the expected "
                           f"{gender} {band_name} band ({lo}-{hi} Hz), "
                           f"within 15% of the edge{opp_note}")}
    return {**base, "verdict": "mismatch",
            "reason": (f"median F0 {f0:g} Hz is outside the expected "
                       f"{gender} {band_name} band ({lo}-{hi} Hz){opp_note}")}


def score_take(metrics: dict, line: str = "", expected_gender: str = "",
               age_band: str = "young adult") -> dict:
    """Naturalness score 0-100 with reasons. Flat pitch is the big sin.

    With ``expected_gender`` set, a gender/identity gate runs on the
    median F0: mismatch -40, borderline -10. Every result carries
    ``listen_test_required`` — transcription cannot judge identity."""
    score, reasons = 100.0, []
    semis = metrics["f0_range_semitones"]
    if semis < 2.0:
        score -= 45
        reasons.append(f"flat intonation ({semis} semitones; want >= 3.5)")
    elif semis < 3.5:
        score -= 22
        reasons.append(f"low pitch movement ({semis} semitones)")
    elif semis > 11:
        score -= 10
        reasons.append(f"pitch movement very wide ({semis} semitones)")
    else:
        reasons.append(f"healthy pitch movement ({semis} semitones)")
    words = len(_words(line)) if line else 0
    if words and metrics["voiced_s"] > 0:
        wps = words / metrics["voiced_s"]
        metrics["words_per_s"] = round(wps, 2)
        if wps < 1.8 or wps > 3.8:
            score -= 18
            reasons.append(f"speech rate off ({wps:.2f} wps; want 2.2-3.4)")
        elif wps < 2.2 or wps > 3.4:
            score -= 8
            reasons.append(f"speech rate borderline ({wps:.2f} wps)")
        else:
            reasons.append(f"natural pace ({wps:.2f} wps)")
        if words >= 9 and metrics["pause_count"] == 0:
            score -= 15
            reasons.append("long line with no breath pause")
    dyn = metrics.get("loudness_dynamics_db", 99)
    if dyn < 3.0:
        score -= 12
        reasons.append(f"loudness-flat delivery ({dyn} dB dynamics; want >= 4)")
    elif dyn < 4.0:
        score -= 6
        reasons.append(f"low loudness dynamics ({dyn} dB)")
    if line.strip().endswith("?") and metrics.get("terminal_rise", 1.0) < 1.03:
        score -= 10
        reasons.append("question without terminal pitch rise")
    long_pauses = [p for p in metrics["pauses_s"] if p > 1.2]
    if long_pauses:
        score -= 10
        reasons.append(f"over-long pause(s) {long_pauses}s")
    if metrics["voiced_fraction"] < 0.25:
        score -= 15
        reasons.append("mostly silence")
    gender_check = None
    if (expected_gender or "").strip():
        gender_check = gender_sanity(metrics.get("median_f0_hz", 0),
                                     expected_gender, age_band)
        verdict = gender_check["verdict"]
        g = gender_check["expected_gender"]
        f0 = gender_check["median_f0_hz"]
        band = gender_check["expected_band_hz"]
        if verdict == "mismatch":
            score -= 40
            opp_gender = "male" if g == "female" else "female"
            opp = _PITCH_RANGES.get((opp_gender, gender_check["age_band"]))
            if opp and opp[0] <= f0 <= opp[1]:
                reasons.append(
                    f"gender mismatch: expected {g} voice, median F0 "
                    f"{f0:g} Hz is in the {opp_gender} band — transcription "
                    "cannot catch this; listen before shipping")
            else:
                reasons.append(
                    f"gender mismatch: expected {g} voice "
                    f"({band[0]}-{band[1]} Hz), median F0 {f0:g} Hz falls "
                    "outside it — transcription cannot catch this; "
                    "listen before shipping")
        elif verdict == "borderline":
            score -= 10
            reasons.append(
                f"gender borderline: median F0 {f0:g} Hz is within 15% "
                f"outside the expected {g} band ({band[0]}-{band[1]} Hz) "
                "— listen to confirm identity before shipping")
        elif verdict == "match":
            reasons.append(
                f"gender check match: median F0 {f0:g} Hz inside the "
                f"expected {g} band ({band[0]}-{band[1]} Hz)")
        elif g in ("female", "male"):
            reasons.append(f"gender check unknown: {gender_check['reason']}")
    return {"score": max(0.0, round(score, 1)), "reasons": reasons,
            "gender_check": gender_check,
            "listen_test_required": True,
            "listen_test_note": _LISTEN_TEST_NOTE}


def score_takes(paths, line: str = "", expected_gender: str = "",
                age_band: str = "young adult") -> list[dict]:
    """Analyze and rank takes, best first."""
    out = []
    for p in paths:
        m = analyze_wav(p)
        s = score_take(m, line, expected_gender, age_band)
        out.append({**m, **s})
    out.sort(key=lambda r: -r["score"])
    return out


def takes_report(paths, line: str = "", expected_gender: str = "",
                 age_band: str = "young adult") -> str:
    rows = score_takes(paths, line, expected_gender, age_band)
    lines = [f"Voice QC — {len(rows)} take(s)" + (f" for: \"{line}\"" if line else ""), ""]
    for i, r in enumerate(rows):
        lines.append(f"{i + 1}. {r['path']} — score {r['score']}/100")
        lines.append(f"   F0 median {r['median_f0_hz']} Hz, movement "
                     f"{r['f0_range_semitones']} semitones, pauses "
                     f"{r['pauses_s'] or 'none'}, voiced {r['voiced_fraction']}")
        if (expected_gender or "").strip() and r.get("gender_check"):
            gc = r["gender_check"]
            band = (f"{gc['expected_band_hz'][0]}-{gc['expected_band_hz'][1]} Hz"
                    if gc["expected_band_hz"] else "n/a")
            lines.append(f"   Gender check: expected {gc['expected_gender']} "
                         f"({gc['age_band']}), median F0 "
                         f"{gc['median_f0_hz']:g} Hz, band {band} — "
                         f"{gc['verdict']}: {gc['reason']}")
        for reason in r["reasons"]:
            lines.append(f"   - {reason}")
    if rows:
        lines += ["", f"Pick: {rows[0]['path']}"]
    lines += ["", "Listen test required:", _LISTEN_TEST_NOTE]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Engine license registry + commercial-use guard
# ---------------------------------------------------------------------------
# Learned the hard way from the VoiceStudio round (2026-12-07): the
# viral "100% free" studio's default engine ships CC-BY-NC weights, so
# anything sold from it would breach the license. The registry makes
# the red line explicit before generation, not after delivery.
# commercial: "ok" (cleared), "caution" (custom terms — get written
# authorization), "blocked" (not cleared for paid/monetized output).

ENGINES = {
    "chatterbox": {
        "license": "MIT", "commercial": "ok",
        "note": "zero-shot clone + emotion exaggeration; our per-line main engine",
    },
    "qwen3-tts": {
        "license": "Apache-2.0", "commercial": "ok",
        "note": "voice design from text + Chinese/English; multilingual dubbing pick",
    },
    "cosyvoice3": {
        "license": "Apache-2.0", "commercial": "ok",
        "note": "strong Chinese instruct TTS",
    },
    "dia": {
        "license": "Apache-2.0", "commercial": "ok",
        "note": "dialogue-native: whole [S1]/[S2] scene in one pass",
    },
    "kokoro": {
        "license": "Apache-2.0", "commercial": "ok",
        "note": "small CPU-friendly TTS; synthetic reference-voice source",
    },
    "omnivoice": {
        "license": "CC-BY-NC 4.0 (weights; code Apache-2.0)",
        "commercial": "blocked",
        "note": "646-language zero-shot clone, but weights forbid commercial use",
        "alternative": "qwen3-tts",
    },
    "f5-tts": {
        "license": "CC-BY-NC (weights; code MIT)", "commercial": "blocked",
        "note": "fast clone, weights non-commercial",
        "alternative": "chatterbox",
    },
    "chattts": {
        "license": "AGPL-3.0", "commercial": "blocked",
        "note": "copyleft: cannot ship inside our distributed tooling",
        "alternative": "qwen3-tts",
    },
    "indextts": {
        "license": "custom (non-OSI)", "commercial": "caution",
        "note": "emotion/timbre disentangled + duration control; commercial terms need written authorization",
        "alternative": "chatterbox",
    },
}


def engine_names() -> list[str]:
    return sorted(ENGINES)


def license_guard(engine: str, use: str = "commercial") -> dict:
    """Verdict for generating with ``engine`` for the intended use.

    use: "commercial" (paid client work / monetized channels) or
    "personal". Blocked engines under commercial use return
    verdict="blocked" with an explicit warning and a cleared
    alternative; caution engines warn without blocking.
    """
    key = (engine or "").strip().lower()
    entry = ENGINES.get(key)
    use = use if use in ("commercial", "personal") else "commercial"
    if entry is None:
        return {"engine": key, "license": "unknown", "use": use,
                "verdict": "caution",
                "warning": (f"engine '{key}' is not in the license registry; "
                            "verify its weights license before commercial use"),
                "alternative": None}
    status = entry["commercial"]
    warning, alternative = "", entry.get("alternative")
    if status == "blocked" and use == "commercial":
        verdict = "blocked"
        warning = (f"{key} is licensed {entry['license']} — output is NOT "
                   f"cleared for commercial use (paid orders, monetized "
                   f"channels; {entry['note']}). Use {alternative} instead "
                   f"({ENGINES[alternative]['license']}).")
    elif status == "blocked":
        verdict = "caution"
        warning = (f"{key} is licensed {entry['license']} — fine for "
                   "personal projects, but do not sell or monetize "
                   "output made with it.")
        alternative = None
    elif status == "caution" and use == "commercial":
        verdict = "caution"
        warning = (f"{key} uses a {entry['license']} license — commercial "
                   f"use needs the rights holder's written authorization. "
                   f"Cleared alternative: {alternative} "
                   f"({ENGINES[alternative]['license']}).")
    else:
        verdict = "cleared"
        alternative = None
    return {"engine": key, "license": entry["license"], "use": use,
            "verdict": verdict, "warning": warning,
            "alternative": alternative}


def engines_report(use: str = "commercial") -> str:
    lines = [f"Voice engines — license registry (use: {use})", ""]
    for name in engine_names():
        g = license_guard(name, use)
        mark = {"cleared": "OK", "caution": "CAUTION", "blocked": "BLOCKED"}[g["verdict"]]
        lines.append(f"- {name}: {ENGINES[name]['license']} [{mark}] — "
                     f"{ENGINES[name]['note']}")
        if g["warning"]:
            lines.append(f"  ! {g['warning']}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Voice-design spec: engine-agnostic structured voice identity
# ---------------------------------------------------------------------------

_PITCH_RANGES = {  # (gender, age band) -> typical speaking F0 range, Hz
    ("female", "child"): (250, 400), ("female", "teen"): (200, 320),
    ("female", "young adult"): (170, 260), ("female", "adult"): (160, 240),
    ("female", "middle-aged"): (150, 220), ("female", "senior"): (140, 200),
    ("male", "child"): (250, 380), ("male", "teen"): (140, 220),
    ("male", "young adult"): (95, 160), ("male", "adult"): (90, 150),
    ("male", "middle-aged"): (85, 140), ("male", "senior"): (80, 130),
    ("unspecified", "child"): (240, 380), ("unspecified", "teen"): (160, 260),
    ("unspecified", "young adult"): (120, 220), ("unspecified", "adult"): (110, 200),
    ("unspecified", "middle-aged"): (105, 190), ("unspecified", "senior"): (100, 180),
}

_ACCENTS = ["british", "american", "australian", "canadian", "irish",
            "scottish", "indian", "southern", "new york", "mandarin",
            "cantonese", "japanese", "korean", "french", "german",
            "spanish", "italian", "russian", "brazilian"]


def _parse_profile(profile: str) -> dict:
    """Best-effort parse of free-text speaker profile into spec fields."""
    text = (profile or "").lower()
    if re.search(r"\b(woman|female|girl|lady|mother|grandmother|she|her|sister|daughter)\b", text):
        gender = "female"
    elif re.search(r"\b(man|male|boy|guy|father|grandfather|he|him|brother|son)\b", text):
        gender = "male"
    else:
        gender = "unspecified"
    band = "young adult"
    m = re.search(r"\b(\d{1,2})\s*(?:years?\s*old|yo)\b", text)
    decade = re.search(r"\b(?:in\s+(?:her|his|their)\s+)?(teens|twenties|thirties|forties|fifties|sixties|seventies|eighties)\b", text)
    if m:
        age = int(m.group(1))
        band = ("child" if age < 13 else "teen" if age < 20 else
                "young adult" if age < 30 else "adult" if age < 50 else
                "middle-aged" if age < 65 else "senior")
    elif decade:
        band = {"teens": "teen", "twenties": "young adult",
                "thirties": "adult", "forties": "adult",
                "fifties": "middle-aged", "sixties": "middle-aged",
                "seventies": "senior", "eighties": "senior"}[decade.group(1)]
    elif re.search(r"\b(child|kid|little)\b", text):
        band = "child"
    elif re.search(r"\b(teen|teenager|schoolgirl|schoolboy)\b", text):
        band = "teen"
    elif re.search(r"\b(elderly|senior|old|grandmother|grandfather)\b", text):
        band = "senior"
    elif re.search(r"\b(middle[- ]aged)\b", text):
        band = "middle-aged"
    elif re.search(r"\b(young|early twenties|college|student)\b", text):
        band = "young adult"
    accent = "neutral"
    for a in _ACCENTS:
        if a in text:
            accent = a
            break
    return {"gender_presentation": gender, "age_band": band, "accent": accent}


def voice_design_spec(direction: dict, speaker_profile: str = "") -> dict:
    """Engine-agnostic voice-design spec for one directed line.

    Structured identity (age band, gender presentation, pitch range,
    pace, accent, emotion arc) plus per-engine renderings, so the
    director's intent survives an engine switch without rewriting.
    """
    parsed = _parse_profile(speaker_profile or direction.get("speaker", ""))
    lo, hi = _PITCH_RANGES[(parsed["gender_presentation"], parsed["age_band"])]
    line = direction["line"]
    arc = [direction["emotion"]]
    if line.endswith("?") and direction["emotion"] != "curious":
        arc.append("curious")
    shape = ("rising at the end" if line.endswith("?") else
             "bright lift at the end" if line.endswith("!") else "settled close")
    profile_text = (f"{parsed['age_band']} {parsed['gender_presentation']} voice"
                    if parsed["gender_presentation"] != "unspecified"
                    else f"{parsed['age_band']} voice")
    if parsed["accent"] != "neutral":
        profile_text += f", {parsed['accent']} accent"
    qwen = (f"{profile_text.capitalize()}, pitch around {lo}-{hi} Hz. "
            f"{direction['emotion_text'].capitalize()}. "
            f"Stress the word '{direction['stress_word']}'. "
            f"Speaking pace about {direction['pace_wps']} words per second, "
            f"{shape}.")
    cosy = (f"{profile_text}, {direction['emotion']} tone, "
            f"stress '{direction['stress_word']}', "
            f"pace {direction['pace_wps']} wps, {shape}")
    dia_note = (f"Pair the [S1] transcript with a reference clip of a "
                f"{profile_text} (pitch {lo}-{hi} Hz); Dia takes voice "
                f"identity from audio, direction from the tags.")
    return {
        "age_band": parsed["age_band"],
        "gender_presentation": parsed["gender_presentation"],
        "pitch_range_hz": [lo, hi],
        "pace_wps": direction["pace_wps"],
        "accent": parsed["accent"],
        "emotion": direction["emotion"],
        "emotion_arc": arc,
        "arc_shape": shape,
        "stress_word": direction["stress_word"],
        "pauses": direction.get("pauses", []),
        "profile_text": profile_text,
        "rendered": {
            "qwen_instruct": qwen,
            "cosyvoice_instruct": cosy,
            "dia_voice_note": dia_note,
            "chatterbox": direction["chatterbox"],
        },
    }


# ---------------------------------------------------------------------------
# Reference-clip QC: is this recording fit to clone from?
# ---------------------------------------------------------------------------
# Clone quality is decided by the reference, not the engine: 3-15 s of
# clean single-speaker speech beats minutes of noisy audio. This
# checks the input the way voice-qc checks generated takes.

_REF_FRAME_S = 0.025


def _frame_rms(x, sr):
    n = max(1, int(sr * _REF_FRAME_S))
    return [math.sqrt(sum(v * v for v in x[i:i + n]) / max(1, len(x[i:i + n])))
            for i in range(0, len(x), n)]


def _db(v):
    return 20 * math.log10(v) if v > 0 else -120.0


def reference_qc(path: str) -> dict:
    """Grade a voice-cloning reference WAV: ready / fixable / unusable.

    Zero-dependency measurements: duration, silence ratio, clipped
    sample count, RMS/peak loudness, noise-floor SNR estimate, DC
    offset, and the best 3-15 s window (highest speech density,
    cleanest level). Speaker count cannot be verified without a
    model — that stays a manual check, stated in the notes.
    """
    x, sr = _read_wav(path)
    dur = len(x) / sr if sr else 0.0
    frames = _frame_rms(x, sr)
    peak = max((abs(v) for v in x), default=0.0)
    rms = math.sqrt(sum(v * v for v in x) / len(x)) if x else 0.0
    dc = sum(x) / len(x) if x else 0.0
    clipped = sum(1 for v in x if abs(v) >= 0.999)
    clip_ratio = clipped / len(x) if x else 0.0
    noise_floor = _percentile(frames, 0.10)
    speech_level = _percentile(frames, 0.90)
    snr_db = min(60.0, _db(speech_level / max(noise_floor, 1e-5)))
    thr = max(noise_floor * 3.16, speech_level * 0.08, 1e-4)
    voiced = [f > thr for f in frames]
    voiced_s = sum(voiced) * _REF_FRAME_S
    silence_ratio = 1.0 - (sum(voiced) / len(voiced)) if voiced else 1.0

    # best window: longest clean dense stretch, 3-15 s
    best = {"start_s": 0.0, "end_s": round(dur, 2),
            "voiced_density": round(1.0 - silence_ratio, 3)}
    if dur > 15.0:
        step = max(1, int(0.25 / _REF_FRAME_S))
        best_score = -1.0
        for length in (15, 12, 10, 8, 6, 5, 4, 3):
            span = int(length / _REF_FRAME_S)
            for i in range(0, len(frames) - span + 1, step):
                seg_v = voiced[i:i + span]
                density = sum(seg_v) / len(seg_v)
                seg = x[int(i * _REF_FRAME_S * sr):int((i + span) * _REF_FRAME_S * sr)]
                seg_clip = (sum(1 for v in seg if abs(v) >= 0.999) / len(seg)) if seg else 0.0
                score = density - 5.0 * seg_clip
                if score > best_score + 0.02:
                    best_score = score
                    best = {"start_s": round(i * _REF_FRAME_S, 2),
                            "end_s": round((i + span) * _REF_FRAME_S, 2),
                            "voiced_density": round(density, 3)}
    elif voiced and any(voiced):
        first = voiced.index(True)
        last = len(voiced) - 1 - voiced[::-1].index(True)
        best = {"start_s": round(first * _REF_FRAME_S, 2),
                "end_s": round((last + 1) * _REF_FRAME_S, 2),
                "voiced_density": round(
                    sum(voiced[first:last + 1]) / (last + 1 - first), 3)}

    # pitch sanity (first 60 s): a very wide range hints at multiple
    # speakers, music, or shouting — soft signal, never a hard fail
    f0_note = ""
    xd, srd = _downsample(x[: int(sr * 60)], sr)
    f0, _energy = _f0_track(xd, srd)
    voiced_f0 = [v for v in f0 if v > 0]
    med_f0 = _percentile(voiced_f0, 0.5)
    p10, p90 = _percentile(voiced_f0, 0.10), _percentile(voiced_f0, 0.90)
    f0_range = 12 * math.log2(p90 / p10) if p10 > 0 and p90 > p10 else 0.0
    if f0_range > 18:
        f0_note = (f"pitch range is very wide ({f0_range:.0f} semitones) — "
                   "check for multiple speakers, music, or shouting")

    fixes, hard = [], []
    if dur < 0.5 or voiced_s < 1.0:
        hard.append(f"only {voiced_s:.1f} s of speech detected; cloning "
                    "needs at least 3 s of clean speech (5-10 s ideal)")
    if clip_ratio > 0.02:
        hard.append(f"{clipped} clipped samples ({clip_ratio:.1%}) — the "
                    "recording is distorted; re-record with lower gain, "
                    "10-15 cm from the mic")
    if snr_db < 5:
        hard.append(f"signal-to-noise about {snr_db:.0f} dB — speech is "
                    "buried in noise; re-record in a quieter room, "
                    "closer to the mic")
    if voiced_s >= 1.0 and voiced_s < 3.0:
        fixes.append(f"speech is short ({voiced_s:.1f} s); record 5-10 s "
                     "of continuous speech for a stable clone")
    if 0.001 < clip_ratio <= 0.02:
        fixes.append(f"{clipped} clipped samples; lower the input gain "
                     "or move back from the mic and re-record")
    if 5 <= snr_db < 15:
        fixes.append(f"signal-to-noise about {snr_db:.0f} dB (want >= 15); "
                     "quieter room or closer mic placement")
    if silence_ratio > 0.55 and dur > 3.0:
        fixes.append(f"{silence_ratio:.0%} silence; trim to the best "
                     f"window {best['start_s']}-{best['end_s']} s")
    if _db(peak) < -18:
        fixes.append(f"recording is quiet (peak {_db(peak):.0f} dBFS); "
                     "record hotter or normalize to about -3 dBFS peak")
    if abs(dc) > 0.01:
        fixes.append(f"DC offset {dc:+.3f}; apply a high-pass filter or "
                     "DC removal before cloning")

    if hard:
        verdict = "unusable"
        fixes = hard + fixes
    elif fixes:
        verdict = "fixable"
    else:
        verdict = "ready"
    notes = ["single-speaker check is manual: stdlib analysis cannot "
             "count speakers reliably — confirm one voice, no music "
             "or TV in the background, and only clone voices you have "
             "permission to use"]
    if f0_note:
        notes.append(f0_note)
    return {
        "path": path,
        "duration_s": round(dur, 2),
        "voiced_s": round(voiced_s, 2),
        "silence_ratio": round(silence_ratio, 3),
        "clipped_samples": clipped,
        "clip_ratio": round(clip_ratio, 5),
        "peak_dbfs": round(_db(peak), 1),
        "rms_dbfs": round(_db(rms), 1),
        "snr_db_estimate": round(snr_db, 1),
        "dc_offset": round(dc, 4),
        "median_f0_hz": round(med_f0, 1),
        "best_window": best,
        "verdict": verdict,
        "fixes": fixes,
        "notes": notes,
    }


def reference_report(path: str) -> str:
    r = reference_qc(path)
    lines = [f"Reference QC — {r['path']}: {r['verdict'].upper()}",
             f"Duration {r['duration_s']} s, speech {r['voiced_s']} s, "
             f"silence {r['silence_ratio']:.0%}",
             f"Peak {r['peak_dbfs']} dBFS, RMS {r['rms_dbfs']} dBFS, "
             f"SNR ~{r['snr_db_estimate']} dB, clipped samples "
             f"{r['clipped_samples']}",
             f"Best window: {r['best_window']['start_s']}-"
             f"{r['best_window']['end_s']} s "
             f"(speech density {r['best_window']['voiced_density']:.0%})"]
    for fix in r["fixes"]:
        lines.append(f"- fix: {fix}")
    for note in r["notes"]:
        lines.append(f"- note: {note}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Dub plan: fit translated lines into the original timing windows
# ---------------------------------------------------------------------------
# Planning only — no audio. Given diarized segments (speaker, window,
# translated text), compute the pace each line needs, whether it
# fits, and which cleared engine should speak it.

_QC_GATES = [
    "whisper word check: transcript must match the line word-for-word",
    "mouth-window check: speech energy inside the window, "
    "non-speakers' mouths closed",
    "pace gate: 2.2-3.4 words/s of voiced speech",
    "take gate: voice-qc score >= 70 (pitch movement >= 3.5 semitones)",
]


def _cjk_count(text: str) -> int:
    return sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff"
               or "\u3040" <= ch <= "\u30ff" or "\uac00" <= ch <= "\ud7a3")


def _effective_words(text: str) -> float:
    """Word-time units: Latin words + CJK chars at ~1.8 chars/word."""
    return len(_words(text)) + _cjk_count(text) / 1.8


def _suggest_engine(target_lang: str, speakers: int) -> str:
    lang = (target_lang or "").lower()
    if lang.startswith(("zh", "ja", "ko")):
        return "qwen3-tts"
    if speakers > 1:
        return "dia"
    return "chatterbox"


def dub_plan(segments, engine: str | None = None,
             use: str = "commercial") -> dict:
    """Plan a dubbing pass over timed segments.

    segments: [{speaker, start_s, end_s, text, target_lang}]. Per
    line: required pace (words/s and chars/s), pause budget, fit
    verdict (fits / tight / overfull with a concrete trim), engine
    suggestion under the license guard, and the QC gates the take
    must pass. Pure arithmetic — generation stays with the engines.
    """
    speakers = {s.get("speaker", "") for s in segments}
    lines_out, counts = [], {"fits": 0, "tight": 0, "overfull": 0}
    for i, seg in enumerate(segments):
        start, end = float(seg["start_s"]), float(seg["end_s"])
        window = max(0.1, end - start)
        text = (seg.get("text") or "").strip()
        words = _effective_words(text)
        chars = len(re.sub(r"\s", "", text))
        pause_budget = min(0.2 + 0.3 * int(words // 9), window * 0.25)
        speech_s = max(0.1, window - pause_budget)
        req_wps = words / speech_s
        req_cps = chars / window
        if req_wps <= 3.2:
            verdict, advice = "fits", ""
            if req_wps < 1.6 and words > 0:
                advice = ("roomy window: add a breath pause or let the "
                          "line breathe at ~2.2 wps instead of stretching")
        elif req_wps <= 3.8:
            verdict = "tight"
            advice = ("fits only at a brisk pace; trim 1-2 filler words "
                      "or shorten the pauses to keep it natural")
        else:
            verdict = "overfull"
            max_words = int(3.2 * speech_s)
            cut = max(1, math.ceil(words - max_words))
            advice = (f"cut about {cut} word(s) (keep <= {max_words} "
                      f"word-units) or split the line across the next "
                      "window; do not speed past 3.8 wps")
        counts[verdict] += 1
        chosen = engine or _suggest_engine(seg.get("target_lang", ""),
                                           len(speakers))
        guard = license_guard(chosen, use)
        if guard["verdict"] == "blocked" and guard["alternative"]:
            chosen = guard["alternative"]
        lines_out.append({
            "index": i,
            "speaker": seg.get("speaker", ""),
            "window_s": [round(start, 2), round(end, 2)],
            "window_length_s": round(window, 2),
            "text": text,
            "target_lang": seg.get("target_lang", ""),
            "words": round(words, 1),
            "chars": chars,
            "pause_budget_s": round(pause_budget, 2),
            "required_wps": round(req_wps, 2),
            "required_cps": round(req_cps, 1),
            "verdict": verdict,
            "advice": advice,
            "engine": chosen,
            "license": guard,
            "qc_gates": list(_QC_GATES),
        })
    summary = {
        "segments": len(lines_out),
        "speakers": sorted(speakers),
        "fits": counts["fits"], "tight": counts["tight"],
        "overfull": counts["overfull"],
        "use": use,
        "ready_to_generate": counts["overfull"] == 0,
    }
    if len(speakers) > 1 and not engine:
        summary["scene_note"] = ("multi-speaker scene: Dia can generate "
                                 "the whole exchange in one pass "
                                 "(direct_scene transcript); per-line "
                                 "engines above remain the fallback")
    return {"lines": lines_out, "summary": summary}
