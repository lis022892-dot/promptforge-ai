# fix-prompt example

Input (a naive prompt):

```text
epic cinematic 4K video of a swordsman, stunning, amazing quality
```

Command:

```bash
promptforge fix-prompt "epic cinematic 4K video of a swordsman, stunning, amazing quality"
```

Real output:

```text
fix-prompt: 0/10 -> 10/10 (genre: epic, aspect: 16:9, camera: imax)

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

After — still missing:
  (nothing missing)

--- fixed prompt ---
Widescreen 16:9 cinematic.
Core theme: gritty epic realism | battle-worn world | mythic scale.
Character & scene: the character described in the idea, with natural skin texture, visible pores, and lived-in clothing. Imperfections kept, not airbrushed: mud on the boots, a torn cloak hem, scratches and old scars on the skin. The environment is specific and physical — surfaces, weather and light behave realistically.
Atmosphere & quality: simulated IMAX film camera + Panavision C-series lens (35mm focal, f/4 aperture). Low-saturation cinematic grade, fine film grain, motivated practical lighting.
Camera rules: one single continuous shot, handheld — extremely subtle, breath-like camera float throughout; one slow move only, no fast pans.
Storyboard:
  0-3s: epic cinematic 4K video of a swordsman, stunning, amazing quality — establish the scene and the character in one clear image; small true details visible: mud on the boots, a torn cloak hem, scratches and old scars on the skin.
  3-7s: the character pushes forward against wind and debris, fabric snapping; the physical world reacts (fabric, water, dust, light) in believable ways.
  7-10s: the action resolves and settles. Ending: no dialogue, no explosion, no light burst — just the figure standing small against the vast landscape, cloak settling.
Audio: production audio only — the real sounds of the scene. No score, no dialogue unless scripted.
Guardrails: original characters only, no logos, no readable text anywhere (signs and screens stay blurred shapes of color).
```
