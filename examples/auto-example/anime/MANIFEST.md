# Production package manifest

- Idea: a boy rides a bicycle carrying a girl along the sea in Japan
- Genre: travel · Style: anime · Model target: generic · 30s · 16:9 · 3 shots
- Beauty close-up: shot 2 (generated at close framing, 85mm f/1.4, never a post crop)
- Dialogue shots: none (production audio only)
- Grade: fresh — neutral daylight white balance (6500K); clean blue-white palette; no warm yellow cast; protect skin tones
- Character lock @C01: a boy rides a bicycle carrying a girl along the sea in Japan
- Prop lock @P01: the signature prop (state chain: rest -> pick-up -> put-back)
- Force sequence: ground — ground first: feet -> hips -> torso -> limbs; power never starts in the arms or the head

## Files

| File | Purpose |
|---|---|
| LEARN.md | self-review: repairs, weak shots, next-time suggestions |
| MANIFEST.md | this file: parameters, scores, warnings, known limits |
| audio-plan.md | dialogue route, production-audio rules, subtitle contract |
| edit-decisions.json | edit contract: cuts, seams, sound bridges, loudness, grade |
| manifest.json | machine-readable manifest (input for `promptforge learn`) |
| preview.html | self-contained storyboard preview page |
| qc-checklist.md | four-level QC: technical veto, aesthetic ranking, seam acceptance |
| share-card.html | 1200x630 share card (screenshot and post) |
| shotcards.md | per-shot compositor cards: character lock -> lights -> defects -> blocking |
| shots/shot-01.txt | generation prompt for this shot (lint-checked) |
| shots/shot-02.txt | generation prompt for this shot (lint-checked) |
| shots/shot-03.txt | generation prompt for this shot (lint-checked) |
| storyboard.json | machine-readable storyboard (state chain, cut points, SNAP chain) |
| storyboard.md | human-readable storyboard |

## Per-shot scores

| Shot | Beat | Lint | Repair rounds | Tier-0 aesthetic | Vividness |
|---|---|---|---|---|---|
| 1 | Hook | 16/16 | 0 | 100/100 | 100/100 |
| 2 (close-up) | Turn | 16/16 | 0 | 100/100 | 100/100 |
| 3 | Payoff | 16/16 | 0 | 100/100 | 100/100 |

## Smoothness contract

- Motion direction between adjacent shots within 30 degrees; no reverse hard cuts
- Cuts land 0.3-0.5s after the action climax with 0.3s of tail residue; 50% action cut points carry motion across seams
- Interpolation only within segments, never across seams; speed changes capped at ±10%
- J/L sound bridges (J 0.2-0.5s, L 0.3-1.0s) over a continuous ambience bed; seam loudness jump <= 1 LU
- Verified after editing with PySceneDetect (deviation <= 2 frames)

## Known limits (read before generating)

- These prompts are plans, not footage: generation quality depends on the model; run the QC checklist on every take.
- Tier-0 aesthetic scores are a zero-dependency screen (light direction, colour relation, eye trace, composition, concrete details). Pure aesthetic predictors predict human choice at ~57%, so the score screens out empty prompts; it does not certify a beautiful frame.
- Dialogue lines marked as placeholders must be edited before generation; native synced speech is verified afterwards by word-level transcription, not assumed.
- Identity lock (@C01) reduces drift but no text prompt guarantees cross-shot identity on every model; the capability card names the routing target for strict face-lock work.

## Next step

Generate each `shots/shot-NN.txt` on the target model, then score the results with `promptforge qc storyboard.json`.
