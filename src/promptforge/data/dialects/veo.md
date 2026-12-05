# Veo dialect — Google Veo 3.1

Original summary of the model's documented input surface, written for
PromptForge's validation layer (`src/promptforge/dialects.py`). Facts are
from Google's official documentation (Google Cloud's Veo 3.1 model page
and the Vertex AI `VideoGenerationModelParams` API reference, checked
2026-12-05). Structure learned from public documentation; wording is our
own.

## Input limits

| Input | Limit |
|---|---|
| Output duration | 4 s, 6 s or 8 s per generation (discrete values, not a range) |
| Output aspect ratios | 16:9, 9:16 only |
| Reference (asset) images | ≤ 3, preserving one subject's appearance |
| Reference-to-video duration | 8 s only |
| Output resolutions | 720p, 1080p, 4K (model/surface dependent) |
| Frame rate | 24 fps |

## Negative-prompt rules (the dialect's key difference)

- Veo takes exclusions through the separate **`negativePrompt`
  parameter** ("things that shouldn't appear in the generated videos"),
  not as a "Negative:" section inside the positive prompt text.
- Keep the negative list concrete and short — the API reference's own
  examples are single quality terms ("low quality", "deformed").

## Prompt guidance the documentation supports

- Duration, aspect ratio and resolution are **parameters**, set outside
  the prompt; asking for them in prose does not change the container.
- Veo generates native audio with the picture, so dialogue and sound
  cues belong in the prompt itself.
- Reference images carry identity: describe the subject in plain
  language and let the (≤ 3) asset images hold the appearance.

## What PromptForge validates for this target

- Planned duration ∈ {4, 6, 8} s per generation (longer work must be
  split into per-shot generations, then extended/stitched).
- Aspect ratio ∈ {16:9, 9:16}.
- Negative/guardrail content found inside a positive prompt produces a
  warning to move it to the `negativePrompt` parameter.
