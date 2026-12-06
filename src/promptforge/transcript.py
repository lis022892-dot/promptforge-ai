"""Word-level transcript contracts — consume WhisperX-style JSON.

WhisperX (BSD-2-Clause) is an external, optional upstream: it turns
audio into word-level timestamps via forced alignment plus optional
speaker diarization. PromptForge never imports it (zero-dependency
rule); this module only defines the *data contract* for its output
and turns word timings into production-ready subtitle cues.

Accepted input shapes (sniffed in this order):

1. WhisperX JSON — ``{"segments": [{"text", "start", "end",
   "words": [{"word", "start", "end", "score", "speaker"?}],
   "speaker"?, "avg_logprob"?}], "word_segments": [...],
   "language": "en"}``. ``score`` is the alignment confidence;
   a *missing* score means "not aligned", not zero.
2. Plain Whisper word JSON — same shape, words without ``score``
   (timings trusted one notch less, flagged ``timing_source``).
3. Segment-only JSON — ``{"segments": [{"start", "end", "text"}]}``
   (faster-whisper / whisper.cpp): each segment becomes one cue.

Words whose timestamps are missing (WhisperX cannot align tokens
like "2014." or "£13.60") are linearly interpolated between their
timed neighbours and flagged ``timing_source="interpolated"`` so
downstream cut points never trust them blindly.

Cue regrouping replaces "one Whisper segment = one subtitle":
hard breaks at speaker changes, sentence-ending punctuation and
silences over ``gap`` seconds; soft limits on characters, duration
and reading speed (characters per second), breaking at commas or
conjunctions first. CJK text joins without spaces and uses tighter
defaults when ``language`` says so.

Everything is local and deterministic: no network, no model.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

_CJK_RE = re.compile(r"[一-鿿぀-ヿ가-힣]")
_SENTENCE_END = re.compile(r"[.!?。！？…]+[\"'”’)]?$")
_SOFT_BREAK = re.compile(r"[,，、;；:：]$|\b(and|but|or|so|because|then|而|但|所以|然后|而且)$", re.I)

LOW_CONFIDENCE = 0.4
RELIABLE = 0.7


@dataclass
class Word:
    text: str
    start: float
    end: float
    score: float | None = None
    speaker: str | None = None
    timing_source: str = "aligned"  # aligned | whisper | interpolated | segment

    @property
    def reliable(self) -> bool:
        """A word whose timing may anchor a cut point: aligned by
        WhisperX at decent confidence, or plain-Whisper timed.
        Interpolated words and low scores are text-only."""
        if self.timing_source == "interpolated":
            return False
        return self.score is None or self.score >= LOW_CONFIDENCE


@dataclass
class Cue:
    index: int
    start: float
    end: float
    text: str
    speaker: str | None = None
    words: list[Word] = field(default_factory=list)

    @property
    def seconds(self) -> float:
        return round(max(0.0, self.end - self.start), 3)

    @property
    def low_confidence(self) -> bool:
        return bool(self.words) and any(not w.reliable for w in self.words)


@dataclass
class Transcript:
    words: list[Word]
    language: str | None = None
    source: str = "segment"  # whisperx | whisper-words | segment
    segments: list[dict] = field(default_factory=list)


def _is_sentence_end(text: str) -> bool:
    """Sentence-ending punctuation counts only after a word with
    letters: a bare numeric token like "2014." (the classic
    unalignable WhisperX token) must not split a cue."""
    t = text.strip()
    if not _SENTENCE_END.search(t):
        return False
    stem = re.sub(r"[.!?。！？…\"'”’)]+$", "", t)
    return bool(re.search(r"[A-Za-z一-鿿぀-ヿ가-힣]", stem))


def _join_words(words: list[Word]) -> str:
    out = ""
    for w in words:
        t = w.text.strip()
        if not t:
            continue
        if not out:
            out = t
        elif _CJK_RE.search(out[-1]) or _CJK_RE.search(t[0]):
            out += t
        else:
            out += " " + t
    return out


def _interpolate(words: list[Word], seg_start: float, seg_end: float) -> None:
    """Fill missing word times by linear interpolation between the
    nearest timed neighbours (segment bounds at the edges)."""
    timed = [i for i, w in enumerate(words) if w.start is not None]
    for i, w in enumerate(words):
        if w.start is not None:
            continue
        prev_i = max((j for j in timed if j < i), default=None)
        next_i = min((j for j in timed if j > i), default=None)
        lo_t = words[prev_i].end if prev_i is not None else seg_start
        hi_t = words[next_i].start if next_i is not None else seg_end
        lo_i = prev_i if prev_i is not None else -1
        hi_i = next_i if next_i is not None else len(words)
        missing = hi_i - lo_i - 1  # untimed words between the anchors
        step = (hi_t - lo_t) / missing if missing else 0.0
        slot = i - lo_i - 1  # this word's slice among the untimed run
        w.start = round(lo_t + step * slot, 3)
        w.end = round(w.start + step, 3)
        w.timing_source = "interpolated"


def parse_transcript_json(text: str) -> Transcript:
    """Parse WhisperX / Whisper word JSON / segment JSON into the
    internal word model. Raises ValueError on unusable input."""
    try:
        data = json.loads(text)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"not JSON: {exc}") from None
    if not isinstance(data, dict) or not isinstance(data.get("segments"), list):
        raise ValueError("expected an object with a 'segments' list")
    segments = data["segments"]
    if not segments:
        raise ValueError("no segments found")

    has_words = any(isinstance(s.get("words"), list) and s["words"] for s in segments)
    has_score = any(
        isinstance(w, dict) and "score" in w
        for s in segments for w in (s.get("words") or [])
    )
    source = "whisperx" if has_score else ("whisper-words" if has_words else "segment")

    words: list[Word] = []
    seg_meta: list[dict] = []
    for seg in segments:
        try:
            s_start, s_end = float(seg["start"]), float(seg["end"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("every segment needs numeric start/end") from None
        seg_speaker = seg.get("speaker")
        seg_meta.append({"start": s_start, "end": s_end,
                         "text": str(seg.get("text", "")).strip(),
                         "speaker": seg_speaker,
                         "avg_logprob": seg.get("avg_logprob")})
        raw_words = seg.get("words") or []
        if not raw_words:
            txt = str(seg.get("text", "")).strip()
            if txt:
                words.append(Word(txt, s_start, s_end, speaker=seg_speaker,
                                  timing_source="segment"))
            continue
        seg_words: list[Word] = []
        for raw in raw_words:
            if not isinstance(raw, dict):
                continue
            txt = str(raw.get("word", "")).strip()
            if not txt:
                continue
            start = raw.get("start")
            end = raw.get("end")
            seg_words.append(Word(
                text=txt,
                start=float(start) if start is not None else None,  # type: ignore[arg-type]
                end=float(end) if end is not None else None,  # type: ignore[arg-type]
                score=float(raw["score"]) if raw.get("score") is not None else None,
                speaker=raw.get("speaker") or seg_speaker,
                timing_source="aligned" if has_score else "whisper",
            ))
        _interpolate(seg_words, s_start, s_end)
        for w in seg_words:  # end may still be missing if only start was set
            if w.end is None:
                w.end = w.start
        words.extend(seg_words)

    words.sort(key=lambda w: (w.start, w.end))
    if not words:
        raise ValueError("no words or segment text found")
    return Transcript(words=words, language=data.get("language"),
                      source=source, segments=seg_meta)


def regroup_cues(words: list[Word], *, max_chars: int = 42,
                 max_seconds: float = 7.0, min_seconds: float = 0.8,
                 gap: float = 0.6, max_cps: float = 20.0) -> list[Cue]:
    """Group timed words into subtitle cues.

    Hard breaks: speaker change, sentence-ending punctuation,
    silence longer than ``gap``. Soft limits: ``max_chars``,
    ``max_seconds`` and reading speed ``max_cps`` — when a soft
    limit would break, prefer breaking after a comma/conjunction.
    Cues shorter than ``min_seconds`` are extended (never into the
    next cue's start)."""
    if not words:
        return []
    groups: list[list[Word]] = []
    current: list[Word] = []

    def flush() -> None:
        nonlocal current
        if current:
            groups.append(current)
            current = []

    def would_overflow(candidate: list[Word]) -> bool:
        text = _join_words(candidate)
        dur = candidate[-1].end - candidate[0].start
        if len(text) > max_chars or dur > max_seconds:
            return True
        # Reading speed is the softest limit: never let it shred a
        # cue into one/two-word fragments — a fast two-word cue is
        # extended to min_seconds instead.
        return dur > 0 and len(text) / dur > max_cps and len(candidate) >= 3

    for i, w in enumerate(words):
        if current:
            prev = current[-1]
            hard = (
                (w.speaker or None) != (prev.speaker or None)
                or w.start - prev.end > gap
                or _is_sentence_end(prev.text)
                # segment-only input: each pseudo-word already is a
                # segment, so it ends its own cue
                or prev.timing_source == "segment"
            )
            if hard:
                flush()
            elif would_overflow(current + [w]):
                # prefer a soft break point inside the current group
                split_at = None
                for j in range(len(current) - 1, 0, -1):
                    if _SOFT_BREAK.search(current[j].text.strip()):
                        split_at = j + 1
                        break
                if split_at:
                    groups.append(current[:split_at])
                    current = current[split_at:]
                else:
                    flush()
        current.append(w)
    flush()

    cues: list[Cue] = []
    for n, group in enumerate(groups, 1):
        start, end = group[0].start, group[-1].end
        if end - start < min_seconds:
            next_start = groups[n][0].start if n < len(groups) else None
            end = start + min_seconds
            if next_start is not None:
                end = min(end, next_start)
            end = max(end, group[-1].end)
        cues.append(Cue(index=n, start=round(start, 3), end=round(end, 3),
                        text=_join_words(group),
                        speaker=group[0].speaker, words=list(group)))
    return cues


def _ts(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def cues_to_srt(cues: list[Cue], *, speaker_labels: bool = False) -> str:
    blocks = []
    for cue in cues:
        text = cue.text
        if speaker_labels and cue.speaker:
            text = f"[{cue.speaker}] {text}"
        blocks.append(f"{cue.index}\n{_ts(cue.start)} --> {_ts(cue.end)}\n{text}\n")
    return "\n".join(blocks)


def cues_to_dict(cues: list[Cue], transcript: Transcript) -> dict:
    return {
        "format": "promptforge.subtitles/1",
        "source": transcript.source,
        "language": transcript.language,
        "cues": [
            {"index": c.index, "start": c.start, "end": c.end,
             # Millisecond fields mirror the Remotion Caption shape
             # (text/startMs/endMs/confidence) so cues drop straight
             # into a code-video caption track.
             "startMs": int(round(c.start * 1000)),
             "endMs": int(round(c.end * 1000)),
             "confidence": (round(sum(w.score for w in c.words if w.score is not None)
                                   / max(1, sum(1 for w in c.words if w.score is not None)), 3)
                            if any(w.score is not None for w in c.words) else None),
             "text": c.text, "speaker": c.speaker,
             "low_confidence": c.low_confidence,
             "words": [{"word": w.text, "start": w.start, "end": w.end,
                        "score": w.score, "speaker": w.speaker,
                        "timing_source": w.timing_source} for w in c.words]}
            for c in cues
        ],
    }


def speaker_change_points(words: list[Word], *, min_gap: float = 0.3) -> list[dict]:
    """Candidate cut points where the speaker changes after a pause
    of at least ``min_gap`` seconds — the strongest natural seams
    for clip planning. Each point snaps to the incoming word's
    start minus a 0.15s audio pad."""
    points = []
    for prev, w in zip(words, words[1:]):
        if (w.speaker or None) != (prev.speaker or None) and w.start - prev.end >= min_gap:
            points.append({
                "at": round(w.start - 0.15, 3),
                "word_start": w.start,
                "from_speaker": prev.speaker,
                "to_speaker": w.speaker,
                "gap": round(w.start - prev.end, 3),
                "reliable": prev.reliable and w.reliable,
            })
    return points
