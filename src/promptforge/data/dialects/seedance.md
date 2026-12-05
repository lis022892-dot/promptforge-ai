# Seedance dialect — ByteDance Seedance 2.0

Original summary of the model's documented input surface, written for
PromptForge's validation layer (`src/promptforge/dialects.py`). Facts are
from ByteDance's official Seedance 2.0 documentation as republished by
BytePlus ModelArk (Dreamina Seedance 2.0 series tutorial + prompt guide,
checked 2026-12-05) and the official prompt-optimizer skill file ByteDance
publishes for the model. Structure learned from public documentation;
wording is our own.

## Input limits

| Input | Limit |
|---|---|
| Reference images | ≤ 9 (jpeg/png/webp/bmp/tiff/gif, ≤ 30 MB each) |
| Reference videos | ≤ 3 (mp4/mov, ≤ 50 MB each, combined duration 2–15 s) |
| Reference audio | ≤ 3 (mp3/wav, ≤ 15 MB each, combined duration ≤ 15 s) |
| Total files | ≤ 12 across all types |
| Output duration | 4–15 s per generation (selectable) |
| Output aspect ratios | 21:9, 16:9, 4:3, 1:1, 3:4, 9:16, 9:21 |

## Reference syntax (the dialect's core grammar)

- Assets are referenced **by type and index**: `@Image 1`, `@Video 1`,
  `@Audio 1` (the official guide also writes them without `@`: `Image 1`).
  Asset IDs / file names cannot be used inside the prompt text.
- **Every reference must be given a role** — the model extracts only what
  the prompt names. Patterns:
  - `@Image 1 as the first frame` / `@Image 2 as the last frame`
  - `@Image 1's character as the subject`
  - `scene references @Image 3`
  - `reference @Video 1's camera movement` / `…action choreography`
  - `BGM references @Audio 1`
- People are bound to a reference with `Subject 1 @Image 1` style phrasing.

## Prompt structure the documentation asks for

1. Subject / character definition first (spatial layer: what is in frame).
2. A **numbered shot list** (`Shot 1 / Shot 2 / …`) rather than timestamps
   (temporal layer: how it changes). One generation covers 4–15 s, so a
   shot list must fit that window.
3. Style and constraint phrases at the end.

## Negative / guardrail rules

- There is no separate negative-prompt field in the documented prompt
  surface: exclusions are phrased **inline, positively where possible**
  (e.g. "empty street, no crowd") or as short "no …" phrases in the
  closing constraint block.
- The API rejects reference images/videos containing real human faces —
  plan reference assets accordingly (illustrated / AI-generated non-real
  subjects are the documented workaround class).

## What PromptForge validates for this target

- Total planned duration ≤ 15 s per generation (longer boards must be
  split into per-shot generations).
- Aspect ratio ∈ {21:9, 16:9, 4:3, 1:1, 3:4, 9:16, 9:21}.
- Prompts that mention reference assets are reminded to assign each
  asset a role with the `@Type N` syntax.
