# Sora dialect — OpenAI Sora 2 / Sora 2 Pro

Original summary of the model's documented input surface, written for
PromptForge's validation layer (`src/promptforge/dialects.py`). Facts are
from OpenAI's official Sora 2 prompting guide (OpenAI Cookbook, updated
March 2026). Structure learned from public documentation; wording is our
own.

## Input limits

| Input | Limit |
|---|---|
| Output duration (`seconds` API parameter) | 4, 8, 12, 16 or 20 s (discrete values; default 4) |
| Output size, `sora-2` | 1280×720 (16:9) or 720×1280 (9:16) |
| Output size, `sora-2-pro` | additionally 1792×1024, 1024×1792, 1920×1080, 1080×1920 (still 16:9 / 9:16 shapes) |
| Uploaded characters per generation | ≤ 2 (via the Characters API) |
| Extension | ≤ 20 s per extension step, ≤ 6 steps (≤ 120 s total) |

## Prompt structure the guide asks for

1. A prose description of the shot — camera framing, depth of field,
   action described in beats, lighting and palette.
2. Optional labelled blocks after the prose (`Cinematography:`,
   `Actions:`, `Dialogue:`) — dialogue gets its **own block**, separate
   from the visual description, because Sora generates speech with the
   picture.
3. **One camera setup and one subject action per shot block**; keep
   shot blocks distinct when a prompt covers a sequence.
4. Name a small palette (the guide works with three to five colours).

## Container rules (the dialect's key difference)

- Model, size and length are **API parameters only**: prose like "make
  it longer" or "in 4K" changes nothing. Set `seconds` and `size`
  explicitly.
- There is **no separate negative-prompt parameter** in the documented
  surface: steer by describing what *should* be on screen, positively.
- Shorter clips follow instructions more reliably — the guide itself
  suggests stitching two 4 s clips rather than forcing one 8 s clip
  when a shot misbehaves.
- Remix discipline: change one thing at a time between iterations.

## What PromptForge validates for this target

- Planned duration ∈ {4, 8, 12, 16, 20} s per generation.
- Aspect ratio ∈ {16:9, 9:16}.
