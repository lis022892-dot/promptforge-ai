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


def direct_line(line: str, beat: str = "", speaker: str = "") -> dict:
    """Direct one dialogue line: emotion, stress, pauses, pace."""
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
    return {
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
    profile = speaker_profile or "young voice, early twenties, clear and natural"
    qwen = (f"{profile}. {direction['emotion_text'].capitalize()}. "
            f"Stress the word '{direction['stress_word']}'. "
            f"Speaking pace about {direction['pace_wps']} words per second.")
    cosy = (f"{direction['emotion']} tone, stress '{direction['stress_word']}', "
            f"pace {direction['pace_wps']} wps")
    return {"dia": dia, "qwen_instruct": qwen, "cosyvoice_instruct": cosy,
            "chatterbox": direction["chatterbox"]}


def direct_scene(turns) -> dict:
    """Direct a whole dialogue scene.

    turns: list of (speaker, line) or (speaker, line, beat). Speaker
    changes get a reaction gap (0.6-0.9 s); same-speaker continuations
    get a breath gap (0.3 s). Returns per-turn directions, a Dia
    transcript ([S1]/[S2] by first-appearance order), and markdown.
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
    return {"turns": out_turns, "dia_transcript": dia_transcript,
            "markdown": "\n".join(lines)}


# ---------------------------------------------------------------------------
# WAV analysis (pure stdlib)
# ---------------------------------------------------------------------------

def _read_wav(path: str):
    with wave.open(path, "rb") as w:
        n_ch, width, sr, n = (w.getnchannels(), w.getsampwidth(),
                              w.getframerate(), w.getnframes())
        raw = w.readframes(n)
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


def score_take(metrics: dict, line: str = "") -> dict:
    """Naturalness score 0-100 with reasons. Flat pitch is the big sin."""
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
    return {"score": max(0.0, round(score, 1)), "reasons": reasons}


def score_takes(paths, line: str = "") -> list[dict]:
    """Analyze and rank takes, best first."""
    out = []
    for p in paths:
        m = analyze_wav(p)
        s = score_take(m, line)
        out.append({**m, **s})
    out.sort(key=lambda r: -r["score"])
    return out


def takes_report(paths, line: str = "") -> str:
    rows = score_takes(paths, line)
    lines = [f"Voice QC — {len(rows)} take(s)" + (f" for: \"{line}\"" if line else ""), ""]
    for i, r in enumerate(rows):
        lines.append(f"{i + 1}. {r['path']} — score {r['score']}/100")
        lines.append(f"   F0 median {r['median_f0_hz']} Hz, movement "
                     f"{r['f0_range_semitones']} semitones, pauses "
                     f"{r['pauses_s'] or 'none'}, voiced {r['voiced_fraction']}")
        for reason in r["reasons"]:
            lines.append(f"   - {reason}")
    if rows:
        lines += ["", f"Pick: {rows[0]['path']}"]
    return "\n".join(lines)
