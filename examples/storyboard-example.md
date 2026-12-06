# Storyboard example — from one line to a shootable plan

- Model: any (offline plan) · Aspect: 9:16 · Genre: general

## Input （原稿）

```text
a lone swordsman in the rain at night, neon reflections on wet stone
```

Command: `promptforge storyboard "a lone swordsman in the rain at night, neon reflections on wet stone" --seconds 25 --shots 5`

## Output （成品）

```markdown
# Storyboard: a lone swordsman in the rain at night, neon reflections on w

- Genre: **general** | Platform: **short** (9:16) | Total: **25s**
- Platform note: Vertical short platform: hook in first 1s, keep faces centre-safe, captions on.
- Music: fitting background music, balanced mix
- Consistency lock: Lock @C01 (character), @S01 (scene) and @P01 (prop) in shot 1 and reuse the same asset ids verbatim in every later prompt.

## Assets

- C01 (character): a lone swordsman in the rain at night, neon reflections on wet stone
- S01 (scene): general setting — clean composition, consistent characters, soft window light
- P01 (prop): signature prop introduced in the hook beat, tied to: a lone swordsman in the rain at night, neon reflections on w

| # | Beat | Time | Camera |
|---|------|------|--------|
| 1 | Hook | 0.0–5.0s | establishing wide shot |
| 2 | Setup | 5.0–10.0s | medium shot |
| 3 | Build | 10.0–15.0s | close-up |
| 4 | Turn | 15.0–20.0s | establishing wide shot |
| 5 | Escalation | 20.0–25s | medium shot |

## Shot 1 — Hook (5.0s)
- Camera: establishing wide shot
- Assets: C01, S01, P01
- Prompt: `a lone swordsman in the rain at night, neon reflections on wet stone, beat: hook, clean composition, consistent characters, soft window light, establishing wide shot, consistent character design, fine surface detail`
- Negative: `extra fingers, deformed hands, face changing between shots, flicker, watermark, text artifacts, low quality`
- Voiceover (EN): [Hook] Narration for: a lone swordsman in the rain at night, neon reflections on w
- Note: Open on the strongest visual moment. No slow intro.
- Start state: posture: alive at rest — weight shifting softly from foot to foot, chest rising, nothing posed; motion: the first movement is already beginning; there is no still frame and no neutral pose; gaze: gaze settles onto the action's target as the movement starts; breath & fabric: a fresh inhale; hair and loose fabric still, then stirring as the body commits
- End state: posture: caught mid-hook — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling toward camera-left at a gathering walk, still speeding up — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- Cut point: the hook action — cut at 50%; next viewpoint: medium shot — the answering viewpoint; resume: the hook action resumes at 50% from the new viewpoint and completes there

## Shot 2 — Setup (5.0s)
- Camera: medium shot
- Assets: C01, S01
- Prompt: `a lone swordsman in the rain at night, neon reflections on wet stone, beat: setup, clean composition, consistent characters, soft window light, medium shot, consistent character design, fine surface detail`
- Negative: `extra fingers, deformed hands, face changing between shots, flicker, watermark, text artifacts, low quality`
- Voiceover (EN): [Setup] Narration for: a lone swordsman in the rain at night, neon reflections on w
- Note: Show who / where / what, in one clear image.
- Start state: posture: caught mid-hook — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling toward camera-left at a gathering walk, still speeding up — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- End state: posture: caught mid-setup — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling across the frame at a quickening stride — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- Cut point: the setup action — cut at 50%; next viewpoint: close-up — the answering viewpoint; resume: the setup action resumes at 50% from the new viewpoint and completes there

## Shot 3 — Build (5.0s)
- Camera: close-up
- Assets: C01, S01
- Prompt: `a lone swordsman in the rain at night, neon reflections on wet stone, beat: build, clean composition, consistent characters, soft window light, close-up, consistent character design, fine surface detail`
- Negative: `extra fingers, deformed hands, face changing between shots, flicker, watermark, text artifacts, low quality`
- Voiceover (EN): [Build] Narration for: a lone swordsman in the rain at night, neon reflections on w
- Note: Add context, a second detail, or a step forward.
- Start state: posture: caught mid-setup — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling across the frame at a quickening stride — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- End state: posture: caught mid-build — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling toward the camera at full committed speed — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- Cut point: the build action — cut at 50%; next viewpoint: establishing wide shot — the answering viewpoint; resume: the build action resumes at 50% from the new viewpoint and completes there

## Shot 4 — Turn (5.0s)
- Camera: establishing wide shot
- Assets: C01, S01
- Prompt: `a lone swordsman in the rain at night, neon reflections on wet stone, beat: turn, clean composition, consistent characters, soft window light, establishing wide shot, consistent character design, fine surface detail`
- Negative: `extra fingers, deformed hands, face changing between shots, flicker, watermark, text artifacts, low quality`
- Voiceover (EN): [Turn] Narration for: a lone swordsman in the rain at night, neon reflections on w
- Note: Something changes: a discovery, a joke, a problem.
- Start state: posture: caught mid-build — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling toward the camera at full committed speed — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- End state: posture: caught mid-turn — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling away from the camera at a decelerating glide — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- Cut point: the turn action — cut at 50%; next viewpoint: medium shot — the answering viewpoint; resume: the turn action resumes at 50% from the new viewpoint and completes there

## Shot 5 — Escalation (5.0s)
- Camera: medium shot
- Assets: C01, S01
- Prompt: `a lone swordsman in the rain at night, neon reflections on wet stone, beat: escalation, clean composition, consistent characters, soft window light, medium shot, consistent character design, fine surface detail`
- Negative: `extra fingers, deformed hands, face changing between shots, flicker, watermark, text artifacts, low quality`
- Voiceover (EN): [Escalation] Narration for: a lone swordsman in the rain at night, neon reflections on w
- Note: Raise the stakes or the emotion.
- Start state: posture: caught mid-turn — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling away from the camera at a decelerating glide — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- End state: posture: caught mid-escalation — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling in a slow arc at a held, trembling near-stillness — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- Cut point: the escalation action — cut at 50%; next viewpoint: the opening viewpoint of the next segment — a different angle on the same action; resume: the next segment opens mid-action and completes the escalation action from its opening viewpoint

## Tail frame (action cut point)

- Action: the escalation action
- Cut at: 50%
- Next viewpoint: the opening viewpoint of the next segment — a different angle on the same action
- Resume: the next segment opens mid-action and completes the escalation action from its opening viewpoint

Tail frame (action cut point): the final frame of shot 5 cuts the escalation action at 50% — a lone swordsman in the rain at night, neon reflections on wet stone mid-action in the general setting (clean composition, consistent characters, soft window light); pose frozen mid-movement, light steady. Next segment: open from the opening viewpoint of the next segment — a different angle on the same action; the next segment opens mid-action and completes the escalation action from its opening viewpoint. Extend from this frame, do not restart the scene.
```

## Why it works （拆解）

- **Asset ids first (C01/S01/P01)** — the character, scene and prop are numbered once and referenced by every shot, so five separate generations still describe the same assets; C01 is the same id the `character` sheet locks as @C01.
- **Every shot ends mid-action** — each shot's cut point cuts its action at 50% and hands it to the next shot's viewpoint to complete; that is what makes five clips edit into one continuous motion instead of five restarts.
- **States chain, nothing resets** — every shot records a full end state (posture, motion direction/speed, gaze, breath & fabric) and the next shot's start state *is* that end state, verbatim; even shot 1 opens on a breathing character, never a frozen statue. That is the difference between a character who is alive for 30 seconds and one who is re-invented every 5.
- **The tail frame is a cut point, not a poster** — the board ends with the action, progress and next viewpoint the *next* segment must open with, which is exactly what `batch` injects when it chains segments.

Slots you can swap: the idea line (subject), `--platform` (aspect + platform note), `--seconds/--shots` (pacing). Common pitfall: regenerating one shot with a reworded prompt instead of the same asset ids — the face drifts first.
