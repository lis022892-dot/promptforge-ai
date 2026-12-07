# fix-prompt example — a naive prompt, rebuilt

- Model: any text-to-video model · Aspect: 16:9 · Lint: 2/18 → 18/18

## Input （原稿）

```text
epic cinematic 4K video of a swordsman, stunning, amazing quality
```

Command: `promptforge fix-prompt "epic cinematic 4K video of a swordsman, stunning, amazing quality"`

## Output （成品）

```text
fix-prompt: 2/18 -> 18/18 (genre: epic, aspect: 16:9, camera: imax)

Before — missing:
  [ ] real camera body named
  [ ] lens named
  [ ] focal length + aperture
  [ ] imperfections described
  [ ] per-second / per-shot beats
  [ ] camera movement rule
  [ ] empty / quiet ending
  [ ] audio rule
  [ ] no-readable-text guardrail
  [ ] aspect ratio declared
  [ ] camera imperfections kept (focus/exposure/grain)
  [ ] style exclusions listed
  [ ] action cut points stated (non-final beats)
  [ ] negatives named as elements, not instructions
  [ ] explicit end state + chained start state
  [ ] no empty aesthetic filler words

After — still missing:
  (nothing missing)

--- fixed prompt ---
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

## Why it works （拆解）

- **Nothing is patched, everything is rebuilt** — the naive line has no camera, no beats and no rules to repair, so fix-prompt re-runs it through the same five-stage machinery as `cinematic` and scores both sides with the same lint; the lift (2 → 18) is measured, not promised.
- **Genre is detected, not assumed** — "swordsman" lands in the epic pack (its flaws bank and quiet ending come from the pack data file).
- **The fixed prompt carries the v1.1 structure** — named-element negatives, camera imperfections, a style-exclusion list, an explicit end state, 50% action cut points on the non-final beats, the composition-anchor rule (the subject keeps its own shape) and the material-motion rule (moving matter moves; fast-cut stills ≤0.6s).
