# fix-prompt example — a naive prompt, rebuilt

- Model: any text-to-video model · Aspect: 16:9 · Lint: 0/16 → 16/16

## Input （原稿）

```text
epic cinematic 4K video of a swordsman, stunning, amazing quality
```

Command: `promptforge fix-prompt "epic cinematic 4K video of a swordsman, stunning, amazing quality"`

## Output （成品）

```text
fix-prompt: 0/16 -> 16/16 (genre: epic, aspect: 16:9, camera: imax)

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
Atmosphere & quality: simulated IMAX film camera + Panavision C-series lens (35mm focal, f/4 aperture). Low-saturation film grade, fine film grain, motivated practical lighting.
Colour palette: low-saturation palette, warm highlights and cool shadows, skin tones kept natural, one accent colour only.
Camera rules: one single continuous shot, handheld — extremely subtle, breath-like camera float throughout; one slow move only, no fast pans. Camera imperfections kept in, not polished out: gentle focus breathing, slight exposure drift, soft highlight roll-off.
Storyboard:
  0-3s: video of a swordsman — establish the scene and the character in one clear image; small true details visible: mud on the boots, a torn cloak hem, scratches and old scars on the skin. Cut point: the establishing action is cut at 50%, mid-movement — the next beat opens from a different viewpoint and completes the action.
  3-7s: Start state: continuous — the establishing action resumes at 50% from a closer viewpoint, same posture, same momentum, same breath. the character pushes forward against wind and debris, fabric snapping; the physical world reacts (fabric, water, dust, light) in believable ways. Cut point: the action is cut at 50%, mid-gesture — the next beat opens from the answering viewpoint and completes it.
  7-10s: Start state: the action completes from the answering viewpoint, then resolves and settles into its end state. Ending: no dialogue, no explosion, no light burst — just the figure standing small against the vast landscape, cloak settling; the camera holds on the final frame.
Audio: production audio only — the real sounds of the scene. No score, no dialogue unless scripted.
Subtitles & language: no burned-in subtitles, no on-screen text; spoken lines, if any, in the scene's natural language.
Style exclusions: not video-game cutscene, not fantasy book illustration, not plastic CGI render.
Quality: high-resolution capture, 24 fps motion cadence, fine film grain, clean highlight roll-off, no plastic CGI sheen.
Constraints: one single generation, 10 seconds, 16:9 frame; no cuts inside a beat.
Guardrails: original characters only, no logos, no readable text anywhere (signs and screens stay blurred shapes of color).
```

## Why it works （拆解）

- **Nothing is patched, everything is rebuilt** — the naive line has no camera, no beats and no rules to repair, so fix-prompt re-runs it through the same five-stage machinery as `cinematic` and scores both sides with the same lint; the lift (0 → 16) is measured, not promised.
- **Genre is detected, not assumed** — "swordsman" lands in the epic pack (its flaws bank and quiet ending come from the pack data file).
- **The fixed prompt carries the v1.1 structure** — named-element negatives, camera imperfections, a style-exclusion list, an explicit end state, and 50% action cut points on the non-final beats.
