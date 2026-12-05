# Failure → fix case library
Real failure modes, real scores. Every number below was produced by
running `lint-prompt`, `fix-prompt` and the dialect validator on the
exact text quoted — nothing is hand-written. The same patterns are
pinned as regression cases in [`evals/cases.json`](../evals/cases.json),
so the suite fails if a future change stops catching them. Use this
file the way the ai-shortfilm-prompts project uses its evals/failure
gallery: read the bad prompt, see precisely which rule fired, then
read the repaired version.

## Case 1 — The naive one-liner

**Bad prompt** (lint: **0/10**)

```text
epic cinematic 4K video of a swordsman
```

**What the checker caught** — missing lint items:

  - real camera body named
  - lens named
  - focal length + aperture
  - imperfections described
  - per-second / per-shot beats
  - camera movement rule
  - empty / quiet ending
  - audio rule
  - no-readable-text guardrail
  - aspect ratio declared

**Fix** — There is nothing to patch line-by-line — no camera, no beats, no rules. `promptforge fix-prompt` rebuilds it with the
five-stage machinery; the fixed prompt scores **10/10**:

```text
Widescreen 16:9 cinematic.
Core theme: gritty epic realism | battle-worn world | mythic scale.
Character & scene: the character described in the idea, with natural skin texture, visible pores, and lived-in clothing. Imperfections kept, not airbrushed: mud on the boots, a torn cloak hem, scratches and old scars on the skin. The environment is specific and physical — surfaces, weather and light behave realistically.
Atmosphere & quality: simulated IMAX film camera + Panavision C-series lens (35mm focal, f/4 aperture). Low-saturation cinematic grade, fine film grain, motivated practical lighting.
Camera rules: one single continuous shot, handheld — extremely subtle, breath-like camera float throughout; one slow move only, no fast pans.
Storyboard:
  0-3s: epic cinematic 4K video of a swordsman — establish the scene and the character in one clear image; small true details visible: mud on the boots, a torn cloak hem, scratches and old scars on the skin.
  3-7s: the character pushes forward against wind and debris, fabric snapping; the physical world reacts (fabric, water, dust, light) in believable ways.
  7-10s: the action resolves and settles. Ending: no dialogue, no explosion, no light burst — just the figure standing small against the vast landscape, cloak settling.
Audio: production audio only — the real sounds of the scene. No score, no dialogue unless scripted.
Guardrails: original characters only, no logos, no readable text anywhere (signs and screens stay blurred shapes of color).
```

## Case 2 — Aspect ratio never declared

**Bad prompt** (lint: **9/10**)

```text
Shot on an IMAX film camera with a Panavision lens, 35mm at f/4. Mud, scratches and a torn hem on worn boots. 0-3s: the gate opens; 3-8s: handheld, breath-like float, one slow push-in. Ending: no dialogue, just the empty street at dawn. Audio: production audio only, no score. Guardrails: no readable text, no logos.
```

**What the checker caught** — missing lint items:

  - aspect ratio declared

**Fix** — Nine of ten items pass and the prompt still fails in production: without a declared aspect the model picks one for you (the five-stage template defaults to a declared frame for a reason). `promptforge fix-prompt` rebuilds it with the
five-stage machinery; the fixed prompt scores **10/10**:

```text
Widescreen 16:9 cinematic.
Core theme: gritty epic realism | battle-worn world | mythic scale.
Character & scene: the character described in the idea, with natural skin texture, visible pores, and lived-in clothing. Imperfections kept, not airbrushed: mud on the boots, a torn cloak hem, scratches and old scars on the skin. The environment is specific and physical — surfaces, weather and light behave realistically.
Atmosphere & quality: simulated IMAX film camera + Panavision C-series lens (35mm focal, f/4 aperture). Low-saturation cinematic grade, fine film grain, motivated practical lighting.
Camera rules: one single continuous shot, handheld — extremely subtle, breath-like camera float throughout; one slow move only, no fast pans.
Storyboard:
  0-3s: Shot on an IMAX film camera with a Panavision lens, 35mm at f/4. Mud, scratches and a torn hem on worn boots. 0-3s: the gate opens; 3-8s: handheld, breath-like float, one slow push-in. Ending: no dialogue, just the empty street at dawn. Audio: production audio only, no score. Guardrails: no readable text, no logos. — establish the scene and the character in one clear image; small true details visible: mud on the boots, a torn cloak hem, scratches and old scars on the skin.
  3-7s: the character pushes forward against wind and debris, fabric snapping; the physical world reacts (fabric, water, dust, light) in believable ways.
  7-10s: the action resolves and settles. Ending: no dialogue, no explosion, no light burst — just the figure standing small against the vast landscape, cloak settling.
Audio: production audio only — the real sounds of the scene. No score, no dialogue unless scripted.
Guardrails: original characters only, no logos, no readable text anywhere (signs and screens stay blurred shapes of color).
```

## Case 3 — No camera body, no lens, no focal length

**Bad prompt** (lint: **7/10**)

```text
Widescreen 16:9 cinematic. The hero has mud and scratches on worn boots and a torn cloak. 0-3s: the gate opens; 3-8s: handheld, breath-like float. Ending: no dialogue, just the empty street. Audio: production audio only, no score. Guardrails: no readable text, no logos.
```

**What the checker caught** — missing lint items:

  - real camera body named
  - lens named
  - focal length + aperture

**Fix** — "Cinematic" is not a camera. The fix anchors a real body + lens + focal/aperture, which is what makes the render look photographed instead of generated. `promptforge fix-prompt` rebuilds it with the
five-stage machinery; the fixed prompt scores **10/10**:

```text
Widescreen 16:9 cinematic.
Core theme: gritty epic realism | battle-worn world | mythic scale.
Character & scene: the character described in the idea, with natural skin texture, visible pores, and lived-in clothing. Imperfections kept, not airbrushed: mud on the boots, a torn cloak hem, scratches and old scars on the skin. The environment is specific and physical — surfaces, weather and light behave realistically.
Atmosphere & quality: simulated IMAX film camera + Panavision C-series lens (35mm focal, f/4 aperture). Low-saturation cinematic grade, fine film grain, motivated practical lighting.
Camera rules: one single continuous shot, handheld — extremely subtle, breath-like camera float throughout; one slow move only, no fast pans.
Storyboard:
  0-3s: Widescreen 16:9 cinematic. The hero has mud and scratches on worn boots and a torn cloak. 0-3s: the gate opens; 3-8s: handheld, breath-like float. Ending: no dialogue, just the empty street. Audio: production audio only, no score. Guardrails: no readable text, no logos. — establish the scene and the character in one clear image; small true details visible: mud on the boots, a torn cloak hem, scratches and old scars on the skin.
  3-7s: the character pushes forward against wind and debris, fabric snapping; the physical world reacts (fabric, water, dust, light) in believable ways.
  7-10s: the action resolves and settles. Ending: no dialogue, no explosion, no light burst — just the figure standing small against the vast landscape, cloak settling.
Audio: production audio only — the real sounds of the scene. No score, no dialogue unless scripted.
Guardrails: original characters only, no logos, no readable text anywhere (signs and screens stay blurred shapes of color).
```

## Case 4 — Readable-text guardrail missing (signs will garble)

**Bad prompt** (lint: **9/10**)

```text
Widescreen 16:9 cinematic. Shot on an IMAX film camera with a Panavision lens, 35mm at f/4. Mud, scratches and a torn hem on worn boots. 0-3s: the gate opens; 3-8s: handheld, breath-like float, one slow push-in. Ending: no dialogue, just the empty street at dawn. Audio: production audio only, no score. The shop signs glow red and gold behind him.
```

**What the checker caught** — missing lint items:

  - no-readable-text guardrail

**Fix** — The prompt even *invites* signage into frame without the guardrail that keeps lettering as blurred colour shapes. `promptforge fix-prompt` rebuilds it with the
five-stage machinery; the fixed prompt scores **10/10**:

```text
Widescreen 16:9 cinematic.
Core theme: gritty epic realism | battle-worn world | mythic scale.
Character & scene: the character described in the idea, with natural skin texture, visible pores, and lived-in clothing. Imperfections kept, not airbrushed: mud on the boots, a torn cloak hem, scratches and old scars on the skin. The environment is specific and physical — surfaces, weather and light behave realistically.
Atmosphere & quality: simulated IMAX film camera + Panavision C-series lens (35mm focal, f/4 aperture). Low-saturation cinematic grade, fine film grain, motivated practical lighting.
Camera rules: one single continuous shot, handheld — extremely subtle, breath-like camera float throughout; one slow move only, no fast pans.
Storyboard:
  0-3s: Widescreen 16:9 cinematic. Shot on an IMAX film camera with a Panavision lens, 35mm at f/4. Mud, scratches and a torn hem on worn boots. 0-3s: the gate opens; 3-8s: handheld, breath-like float, one slow push-in. Ending: no dialogue, just the empty street at dawn. Audio: production audio only, no score. The shop signs glow red and gold behind him. — establish the scene and the character in one clear image; small true details visible: mud on the boots, a torn cloak hem, scratches and old scars on the skin.
  3-7s: the character pushes forward against wind and debris, fabric snapping; the physical world reacts (fabric, water, dust, light) in believable ways.
  7-10s: the action resolves and settles. Ending: no dialogue, no explosion, no light burst — just the figure standing small against the vast landscape, cloak settling.
Audio: production audio only — the real sounds of the scene. No score, no dialogue unless scripted.
Guardrails: original characters only, no logos, no readable text anywhere (signs and screens stay blurred shapes of color).
```

## Case 5 — Negatives buried in the prompt body (Kling)

**Bad prompt** — lint scores it on prose, but the Kling dialect validator
(`--model-target kling`) rejects where the negatives live:

```text
A cat walks across a roof at dusk, city lights below.
Negative: blur, watermark, extra fingers
```

**What the validator caught**:

  - Kling 3.0 / O3 (Kuaishou): this prompt carries an inline negative/guardrail section — Kling 3.0 / O3 (Kuaishou) expects negatives in the separate negative_prompt field; move that section out of the positive prompt.

**Fix** — move the negatives out of the positive prompt and pass them
in Kling's separate `negative_prompt` field (`blur, watermark, extra
fingers`). The cleaned positive prompt validates with **0 warnings**:

```text
A cat walks across a roof at dusk, city lights below.
```

## Case 6 — Longer than the model can generate (Veo)

**Bad plan** — a 25 s storyboard submitted to Veo 3.1 as one generation
(`--model-target veo`, duration 25):

**What the validator caught**:

  - Veo 3.1 (Google): planned duration 25s exceeds the 8s single-generation maximum — split it into per-shot generations of ≤8s each.

**Fix** — duration is a parameter, not prose: generate at a documented
Veo length (4/6/8 s) per shot and stitch, or split the board shot by
shot (`promptforge storyboard` already emits one prompt per shot). The
same prompt at 8 s validates with **0 warnings**.
