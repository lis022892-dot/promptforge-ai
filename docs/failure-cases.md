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

**Bad prompt** (lint: **2/18**)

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
  - camera imperfections kept (focus/exposure/grain)
  - style exclusions listed
  - action cut points stated (non-final beats)
  - negatives named as elements, not instructions
  - explicit end state + chained start state
  - no empty aesthetic filler words

**Fix** — There is nothing to patch line-by-line — no camera, no beats, no rules. `promptforge fix-prompt` rebuilds it with the
five-stage machinery; the fixed prompt scores **18/18**:

```text
Widescreen 16:9.
Core theme: gritty realism | battle-worn world | mythic scale.
Character & scene: the character described in the idea, with natural skin and lived-in clothing. Small true details kept: mud on the boots, a torn cloak hem, scratches and old scars on the skin. The environment is specific and physical — surfaces, weather and light behave realistically.
Action signature: centre of gravity: low and grounded — weight carried in the hips, knees soft, never bolt-upright; force sequence: ground first: feet -> hips -> torso -> limbs; power never starts in the arms or the head; speed curve: gather slow, release fast, settle soft — speed always curves, never constant; dominant side: right side leads; left side checks and balances; breath pattern: breath drives the motion — inhale on the gather, exhale on the release, never held mid-action; settle habit: every action settles the same way: exhale, shoulders drop, weight sinks back to centre, gaze lifts last.
Prop lock @P01: the signature prop — one prop, one anchor; its position changes only inside a shot, on camera, and every shot opens with the prop exactly where the previous shot left it.
Atmosphere & quality: simulated IMAX film camera + Panavision C-series lens (35mm focal, f/4 aperture). Low-saturation film grade, fine film grain, motivated practical lighting.
Colour palette: low-saturation palette, warm highlights and cool shadows, skin tones kept natural, one accent colour only.
Camera rules: one single continuous shot, handheld — extremely subtle, breath-like camera float throughout; one slow move only, no fast pans. Camera imperfections kept in, not polished out: gentle focus breathing, slight exposure drift, soft highlight roll-off.
Storyboard:
  0-3s: Start snapshot SNAP-00 (alive at rest, already breathing). video of a swordsman — establish the scene and the character in one clear image; small true details visible: mud on the boots, a torn cloak hem, scratches and old scars on the skin. Cut point: the establishing action is cut at 40% of the movement, inside the 33-50% window — end snapshot SNAP-01 holds this exact state; the next beat opens from SNAP-01 at a different viewpoint and completes the action.
  3-7s: Start state: continuous from SNAP-01 — the establishing action resumes at 40% from a closer viewpoint, same posture, same momentum, same breath. the character pushes forward against wind and debris, fabric snapping; the physical world reacts (fabric, water, dust, light) in believable ways. Cut point: the action is cut at 35% of the movement, mid-gesture — end snapshot SNAP-02 holds this exact state; the next beat opens from SNAP-02 at the answering viewpoint and completes it.
  7-10s: Start state: continuous from SNAP-02 — the action completes from the answering viewpoint, then resolves and settles into its end state. Ending: no dialogue, no explosion, no light burst — just the figure standing small against the vast landscape, cloak settling; the camera holds on the final frame, end snapshot SNAP-03.
Audio: production audio only — the real sounds of the scene. No score, no dialogue unless scripted.
Subtitles & language: no burned-in subtitles, no on-screen text; spoken lines, if any, in the scene's natural language.
Style exclusions: not video-game cutscene, not fantasy book illustration, not plastic CGI render.
Quality: high-resolution capture, 24 fps motion cadence, fine film grain, clean highlight roll-off, no plastic CGI sheen.
Constraints: one single generation, 10 seconds, 16:9 frame; no cuts inside a beat.
Guardrails: original characters only, no logos, no readable text anywhere (signs and screens stay blurred shapes of color).
```

## Case 2 — Aspect ratio never declared

**Bad prompt** (lint: **13/18**)

```text
Shot on an IMAX film camera with a Panavision lens, 35mm at f/4. Mud, scratches and a torn hem on worn boots. 0-3s: the gate opens; 3-8s: handheld, breath-like float, one slow push-in. Ending: no dialogue, just the empty street at dawn. Audio: production audio only, no score. Guardrails: no readable text, no logos.
```

**What the checker caught** — missing lint items:

  - aspect ratio declared
  - camera imperfections kept (focus/exposure/grain)
  - style exclusions listed
  - action cut points stated (non-final beats)
  - explicit end state + chained start state

**Fix** — Thirteen of eighteen items pass and the prompt still fails in production: without a declared aspect the model picks one for you (the five-stage template defaults to a declared frame for a reason). `promptforge fix-prompt` rebuilds it with the
five-stage machinery; the fixed prompt scores **18/18**:

```text
Widescreen 16:9.
Core theme: gritty realism | battle-worn world | mythic scale.
Character & scene: the character described in the idea, with natural skin and lived-in clothing. Small true details kept: mud on the boots, a torn cloak hem, scratches and old scars on the skin. The environment is specific and physical — surfaces, weather and light behave realistically.
Action signature: centre of gravity: low and grounded — weight carried in the hips, knees soft, never bolt-upright; force sequence: ground first: feet -> hips -> torso -> limbs; power never starts in the arms or the head; speed curve: gather slow, release fast, settle soft — speed always curves, never constant; dominant side: right side leads; left side checks and balances; breath pattern: breath drives the motion — inhale on the gather, exhale on the release, never held mid-action; settle habit: every action settles the same way: exhale, shoulders drop, weight sinks back to centre, gaze lifts last.
Prop lock @P01: the signature prop — one prop, one anchor; its position changes only inside a shot, on camera, and every shot opens with the prop exactly where the previous shot left it.
Atmosphere & quality: simulated IMAX film camera + Panavision C-series lens (35mm focal, f/4 aperture). Low-saturation film grade, fine film grain, motivated practical lighting.
Colour palette: low-saturation palette, warm highlights and cool shadows, skin tones kept natural, one accent colour only.
Camera rules: one single continuous shot, handheld — extremely subtle, breath-like camera float throughout; one slow move only, no fast pans. Camera imperfections kept in, not polished out: gentle focus breathing, slight exposure drift, soft highlight roll-off.
Storyboard:
  0-3s: Start snapshot SNAP-00 (alive at rest, already breathing). Shot on an IMAX film camera with a Panavision lens, 35mm at f/4. Mud, scratches and a torn hem on worn boots. 0-3s: the gate opens; 3-8s: handheld, breath-like float, one slow push-in. Ending: no dialogue, just the empty street at dawn. Audio: production audio only, no score. Guardrails: no readable text, no logos. — establish the scene and the character in one clear image; small true details visible: mud on the boots, a torn cloak hem, scratches and old scars on the skin. Cut point: the establishing action is cut at 40% of the movement, inside the 33-50% window — end snapshot SNAP-01 holds this exact state; the next beat opens from SNAP-01 at a different viewpoint and completes the action.
  3-7s: Start state: continuous from SNAP-01 — the establishing action resumes at 40% from a closer viewpoint, same posture, same momentum, same breath. the character pushes forward against wind and debris, fabric snapping; the physical world reacts (fabric, water, dust, light) in believable ways. Cut point: the action is cut at 35% of the movement, mid-gesture — end snapshot SNAP-02 holds this exact state; the next beat opens from SNAP-02 at the answering viewpoint and completes it.
  7-10s: Start state: continuous from SNAP-02 — the action completes from the answering viewpoint, then resolves and settles into its end state. Ending: no dialogue, no explosion, no light burst — just the figure standing small against the vast landscape, cloak settling; the camera holds on the final frame, end snapshot SNAP-03.
Audio: production audio only — the real sounds of the scene. No score, no dialogue unless scripted.
Subtitles & language: no burned-in subtitles, no on-screen text; spoken lines, if any, in the scene's natural language.
Style exclusions: not video-game cutscene, not fantasy book illustration, not plastic CGI render.
Quality: high-resolution capture, 24 fps motion cadence, fine film grain, clean highlight roll-off, no plastic CGI sheen.
Constraints: one single generation, 10 seconds, 16:9 frame; no cuts inside a beat.
Guardrails: original characters only, no logos, no readable text anywhere (signs and screens stay blurred shapes of color).
```

## Case 3 — No camera body, no lens, no focal length

**Bad prompt** (lint: **10/18**)

```text
Widescreen 16:9 cinematic. The hero has mud and scratches on worn boots and a torn cloak. 0-3s: the gate opens; 3-8s: handheld, breath-like float. Ending: no dialogue, just the empty street. Audio: production audio only, no score. Guardrails: no readable text, no logos.
```

**What the checker caught** — missing lint items:

  - real camera body named
  - lens named
  - focal length + aperture
  - camera imperfections kept (focus/exposure/grain)
  - style exclusions listed
  - action cut points stated (non-final beats)
  - explicit end state + chained start state
  - no empty aesthetic filler words

**Fix** — "Cinematic" is not a camera. The fix anchors a real body + lens + focal/aperture, which is what makes the render look photographed instead of generated. `promptforge fix-prompt` rebuilds it with the
five-stage machinery; the fixed prompt scores **18/18**:

```text
Widescreen 16:9.
Core theme: gritty realism | battle-worn world | mythic scale.
Character & scene: the character described in the idea, with natural skin and lived-in clothing. Small true details kept: mud on the boots, a torn cloak hem, scratches and old scars on the skin. The environment is specific and physical — surfaces, weather and light behave realistically.
Action signature: centre of gravity: low and grounded — weight carried in the hips, knees soft, never bolt-upright; force sequence: ground first: feet -> hips -> torso -> limbs; power never starts in the arms or the head; speed curve: gather slow, release fast, settle soft — speed always curves, never constant; dominant side: right side leads; left side checks and balances; breath pattern: breath drives the motion — inhale on the gather, exhale on the release, never held mid-action; settle habit: every action settles the same way: exhale, shoulders drop, weight sinks back to centre, gaze lifts last.
Prop lock @P01: the signature prop — one prop, one anchor; its position changes only inside a shot, on camera, and every shot opens with the prop exactly where the previous shot left it.
Atmosphere & quality: simulated IMAX film camera + Panavision C-series lens (35mm focal, f/4 aperture). Low-saturation film grade, fine film grain, motivated practical lighting.
Colour palette: low-saturation palette, warm highlights and cool shadows, skin tones kept natural, one accent colour only.
Camera rules: one single continuous shot, handheld — extremely subtle, breath-like camera float throughout; one slow move only, no fast pans. Camera imperfections kept in, not polished out: gentle focus breathing, slight exposure drift, soft highlight roll-off.
Storyboard:
  0-3s: Start snapshot SNAP-00 (alive at rest, already breathing). Widescreen 16:9 . The hero has mud and scratches on worn boots and a torn cloak. 0-3s: the gate opens; 3-8s: handheld, breath-like float. Ending: no dialogue, just the empty street. Audio: production audio only, no score. Guardrails: no readable text, no logos. — establish the scene and the character in one clear image; small true details visible: mud on the boots, a torn cloak hem, scratches and old scars on the skin. Cut point: the establishing action is cut at 40% of the movement, inside the 33-50% window — end snapshot SNAP-01 holds this exact state; the next beat opens from SNAP-01 at a different viewpoint and completes the action.
  3-7s: Start state: continuous from SNAP-01 — the establishing action resumes at 40% from a closer viewpoint, same posture, same momentum, same breath. the character pushes forward against wind and debris, fabric snapping; the physical world reacts (fabric, water, dust, light) in believable ways. Cut point: the action is cut at 35% of the movement, mid-gesture — end snapshot SNAP-02 holds this exact state; the next beat opens from SNAP-02 at the answering viewpoint and completes it.
  7-10s: Start state: continuous from SNAP-02 — the action completes from the answering viewpoint, then resolves and settles into its end state. Ending: no dialogue, no explosion, no light burst — just the figure standing small against the vast landscape, cloak settling; the camera holds on the final frame, end snapshot SNAP-03.
Audio: production audio only — the real sounds of the scene. No score, no dialogue unless scripted.
Subtitles & language: no burned-in subtitles, no on-screen text; spoken lines, if any, in the scene's natural language.
Style exclusions: not video-game cutscene, not fantasy book illustration, not plastic CGI render.
Quality: high-resolution capture, 24 fps motion cadence, fine film grain, clean highlight roll-off, no plastic CGI sheen.
Constraints: one single generation, 10 seconds, 16:9 frame; no cuts inside a beat.
Guardrails: original characters only, no logos, no readable text anywhere (signs and screens stay blurred shapes of color).
```

## Case 4 — Readable-text guardrail missing (signs will garble)

**Bad prompt** (lint: **12/18**)

```text
Widescreen 16:9 cinematic. Shot on an IMAX film camera with a Panavision lens, 35mm at f/4. Mud, scratches and a torn hem on worn boots. 0-3s: the gate opens; 3-8s: handheld, breath-like float, one slow push-in. Ending: no dialogue, just the empty street at dawn. Audio: production audio only, no score. The shop signs glow red and gold behind him.
```

**What the checker caught** — missing lint items:

  - no-readable-text guardrail
  - camera imperfections kept (focus/exposure/grain)
  - style exclusions listed
  - action cut points stated (non-final beats)
  - explicit end state + chained start state
  - no empty aesthetic filler words

**Fix** — The prompt even *invites* signage into frame without the guardrail that keeps lettering as blurred colour shapes. `promptforge fix-prompt` rebuilds it with the
five-stage machinery; the fixed prompt scores **18/18**:

```text
Widescreen 16:9.
Core theme: gritty realism | battle-worn world | mythic scale.
Character & scene: the character described in the idea, with natural skin and lived-in clothing. Small true details kept: mud on the boots, a torn cloak hem, scratches and old scars on the skin. The environment is specific and physical — surfaces, weather and light behave realistically.
Action signature: centre of gravity: low and grounded — weight carried in the hips, knees soft, never bolt-upright; force sequence: ground first: feet -> hips -> torso -> limbs; power never starts in the arms or the head; speed curve: gather slow, release fast, settle soft — speed always curves, never constant; dominant side: right side leads; left side checks and balances; breath pattern: breath drives the motion — inhale on the gather, exhale on the release, never held mid-action; settle habit: every action settles the same way: exhale, shoulders drop, weight sinks back to centre, gaze lifts last.
Prop lock @P01: the signature prop — one prop, one anchor; its position changes only inside a shot, on camera, and every shot opens with the prop exactly where the previous shot left it.
Atmosphere & quality: simulated IMAX film camera + Panavision C-series lens (35mm focal, f/4 aperture). Low-saturation film grade, fine film grain, motivated practical lighting.
Colour palette: low-saturation palette, warm highlights and cool shadows, skin tones kept natural, one accent colour only.
Camera rules: one single continuous shot, handheld — extremely subtle, breath-like camera float throughout; one slow move only, no fast pans. Camera imperfections kept in, not polished out: gentle focus breathing, slight exposure drift, soft highlight roll-off.
Storyboard:
  0-3s: Start snapshot SNAP-00 (alive at rest, already breathing). Widescreen 16:9 . Shot on an IMAX film camera with a Panavision lens, 35mm at f/4. Mud, scratches and a torn hem on worn boots. 0-3s: the gate opens; 3-8s: handheld, breath-like float, one slow push-in. Ending: no dialogue, just the empty street at dawn. Audio: production audio only, no score. The shop signs glow red and gold behind him. — establish the scene and the character in one clear image; small true details visible: mud on the boots, a torn cloak hem, scratches and old scars on the skin. Cut point: the establishing action is cut at 40% of the movement, inside the 33-50% window — end snapshot SNAP-01 holds this exact state; the next beat opens from SNAP-01 at a different viewpoint and completes the action.
  3-7s: Start state: continuous from SNAP-01 — the establishing action resumes at 40% from a closer viewpoint, same posture, same momentum, same breath. the character pushes forward against wind and debris, fabric snapping; the physical world reacts (fabric, water, dust, light) in believable ways. Cut point: the action is cut at 35% of the movement, mid-gesture — end snapshot SNAP-02 holds this exact state; the next beat opens from SNAP-02 at the answering viewpoint and completes it.
  7-10s: Start state: continuous from SNAP-02 — the action completes from the answering viewpoint, then resolves and settles into its end state. Ending: no dialogue, no explosion, no light burst — just the figure standing small against the vast landscape, cloak settling; the camera holds on the final frame, end snapshot SNAP-03.
Audio: production audio only — the real sounds of the scene. No score, no dialogue unless scripted.
Subtitles & language: no burned-in subtitles, no on-screen text; spoken lines, if any, in the scene's natural language.
Style exclusions: not video-game cutscene, not fantasy book illustration, not plastic CGI render.
Quality: high-resolution capture, 24 fps motion cadence, fine film grain, clean highlight roll-off, no plastic CGI sheen.
Constraints: one single generation, 10 seconds, 16:9 frame; no cuts inside a beat.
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
