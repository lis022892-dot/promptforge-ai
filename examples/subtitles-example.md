# Example: WhisperX word timings → subtitle cues (`promptforge subtitles`)

## Input （原稿）

[`whisperx-sample.json`](whisperx-sample.json) — WhisperX-style
output for a two-line narration: word-level `start`/`end` from
forced alignment, an alignment `score` per word, and `SPEAKER_00`
diarization labels. PromptForge never runs WhisperX itself; it
only consumes this JSON contract.

```bash
promptforge subtitles examples/whisperx-sample.json
```

## Output （成品）

```srt
1
00:00:00,000 --> 00:00:02,300
He made thirty one thousand dollars,

2
00:00:02,900 --> 00:00:05,000
with twenty five faceless videos.

3
00:00:05,800 --> 00:00:06,600
No face.

4
00:00:06,800 --> 00:00:07,600
No camera.
```

## Breakdown （为什么）

- **Cues are regrouped, not copied.** The input has two Whisper
  segments; the output has four cues. Cue 1 breaks at the comma
  because the full sentence would exceed 42 characters; cues 3–4
  break at sentence ends. Hard breaks (speaker change, sentence
  end, silence > 0.6 s) always win; character/duration/reading
  -speed limits are soft and prefer comma/conjunction break
  points.
- **Word timings survive.** `--format json` keeps every word's
  start/end/score/speaker inside its cue, so a downstream editor
  can build karaoke highlights or snap clip boundaries to word
  starts. Words WhisperX could not align (no `score`, e.g. a bare
  "2014.") are interpolated between neighbours and flagged
  `timing_source: "interpolated"` — visible, never silently
  trusted. Cues containing low-confidence words are marked
  `low_confidence`.
- **Segment-only JSON still works.** Plain Whisper /
  faster-whisper `{"segments": [...]}` input degrades gracefully:
  each segment becomes one cue.

Swappable slots: `--max-chars 20` for CJK subtitles,
`--speaker-labels` to prefix `[SPEAKER_00]`, `--gap` for how
long a silence must be to force a break. Common pitfall: feeding
the SRT back into an editor that re-times it — keep the JSON
form as the source of truth and render SRT last.
