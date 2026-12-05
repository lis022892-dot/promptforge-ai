# Kling dialect — Kuaishou Kling (3.0 / O3 surfaces)

Original summary of the model's documented input surface, written for
PromptForge's validation layer (`src/promptforge/dialects.py`). Facts are
from Kling's official prompt guides and the published Kling API/input
schemas (Kling 3.0 and Kling O3 reference-to-video schemas as exposed by
official partner nodes/endpoints, checked 2026-12-05). Structure learned
from public documentation; wording is our own.

## Input limits

| Input | Limit |
|---|---|
| Prompt length | ≤ 2,500 characters (O3 schema cap; older nodes cap at 500) |
| Duration per generation | 3–15 s (Kling 3.0 line; 5 s / 10 s presets on the classic surface) |
| Aspect ratios | 16:9, 9:16, 1:1 only |
| Reference images (reference-to-video) | ≤ 4 combined with elements (O3 standard) |
| Start image (image-to-video) | 1; optional end frame on supported surfaces |

## Prompt formula Kling publishes

Subject → subject's action/motion → scene → (camera language, lighting,
atmosphere when they matter). Practical rules from the guides:

- **One clear action per shot** — motion consistency degrades when a shot
  stacks several simultaneous concepts.
- Keep prompts concrete and comparatively short; Kling's own guidance
  leans to roughly 50–100 words for a shot, with quality dropping when
  prompts bloat.
- Video models are weak at counting: exact quantities in prose drift.

## Negative-prompt rules (the dialect's key difference)

- Negatives go in the **separate `negative_prompt` field**, not in the
  main prompt text. Inline "no …" lists inside the positive prompt are
  the most common Kling prompting mistake.
- The baseline negative set Kling's guides work with: distorted faces,
  extra limbs, warped hands, blur, watermark, text overlay — plus
  "no subtitles, no background music" when those matter.
- Keep the negative list short (about a dozen terms); stacking long
  negative lists degrades the positive motion instructions.

## What PromptForge validates for this target

- Total planned duration ≤ 15 s per generation.
- Aspect ratio ∈ {16:9, 9:16, 1:1}.
- Any single prompt ≤ 2,500 characters.
- Negative/guardrail content found inside a positive prompt produces a
  warning to move it to the `negative_prompt` field.
