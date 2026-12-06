# Frame QC: a cat chef in a rainy Tokyo alley

## Extract the frames first
Run these per generated clip (rename shotN.mp4 to your files), then judge the checks below against the PNGs:
- Shot 1: `ffmpeg -y -i shot1.mp4 -frames:v 1 shot1-first.png` · `ffmpeg -y -ss 6.65 -i shot1.mp4 -frames:v 1 shot1-last.png`
- Shot 2: `ffmpeg -y -i shot2.mp4 -frames:v 1 shot2-first.png` · `ffmpeg -y -ss 6.65 -i shot2.mp4 -frames:v 1 shot2-last.png`
- Shot 3: `ffmpeg -y -i shot3.mp4 -frames:v 1 shot3-first.png` · `ffmpeg -y -ss 6.55 -i shot3.mp4 -frames:v 1 shot3-last.png`

## Shot 1
- [ ] **first_frame** (SNAP-00): Compare the clip's FIRST frame with snapshot SNAP-00: it must already be mid-action, not a frozen neutral pose.
  - expect: posture: alive at rest — weight shifting softly from foot to foot, chest rising, nothing posed; motion: the first movement is already beginning; there is no still frame and no neutral pose; gaze: gaze settles onto the action's target as the movement starts; breath & fabric: a fresh inhale; hair and loose fabric still, then stirring as the body commits
- [ ] **last_frame** (SNAP-01): Compare the clip's LAST frame with snapshot SNAP-01: the action (the hook action) must be cut at 50% — unfinished, momentum carrying into the next shot.
  - expect: posture: caught mid-hook — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling toward camera-left at a gathering walk, still speeding up — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- [ ] **identity** (SNAP-01): Locked assets present and unchanged: @C01 (a cat chef in a rainy Tokyo alley), @S01 (general setting — clean composition, consistent characters, soft window light), @P01 (signature prop introduced in the hook beat, tied to: a cat chef in a rainy Tokyo alley). Same face/outfit/palette as the lock; no duplicates, no feature averaging.
  - expect: Lock @C01 (character), @S01 (scene) and @P01 (prop) in shot 1 and reuse the same asset ids verbatim in every later prompt.
- [ ] **guardrails** (SNAP-01): No readable text or logos anywhere (signs/screens stay blurred colour shapes); hands have five fingers and no extra limbs; frame is 16:9; no watermark, no flicker.
  - expect: no interpenetration or clipping through objects; no morphing or deformation of face, hands or body; no skin smoothing or beauty-filter look; no extra fingers, limbs or duplicated people; no readable text, logos or watermarks; no flicker, aspect-ratio drift or style change mid-shot; no slow fade-in — the first frame must already read
- [ ] **voiceover**: The spoken/narrated line matches the planned voiceover and fits the shot's seconds without rushing.
  - expect: [Hook] Narration for: a cat chef in a rainy Tokyo alley
## Shot 2
- [ ] **first_frame** (SNAP-01): Compare the clip's FIRST frame with snapshot SNAP-01: it must already be mid-action, not a frozen neutral pose.
  - expect: posture: caught mid-hook — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling toward camera-left at a gathering walk, still speeding up — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- [ ] **last_frame** (SNAP-02): Compare the clip's LAST frame with snapshot SNAP-02: the action (the setup action) must be cut at 50% — unfinished, momentum carrying into the next shot.
  - expect: posture: caught mid-setup — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling across the frame at a quickening stride — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- [!] **identity** (SNAP-02): Locked assets present and unchanged: @C01 (a cat chef in a rainy Tokyo alley), @S01 (general setting — clean composition, consistent characters, soft window light). Same face/outfit/palette as the lock; no duplicates, no feature averaging.
  - expect: Lock @C01 (character), @S01 (scene) and @P01 (prop) in shot 1 and reuse the same asset ids verbatim in every later prompt.
  - observed: apron changed colour at the seam
- [ ] **continuity** (SNAP-01): Play shot 1's last second into this shot's first second: SNAP-01 must equal shot 1's SNAP-01 — same posture, motion direction/speed, gaze and breath; only the viewpoint changes (close-up — the answering viewpoint).
  - expect: resume: the hook action resumes at 50% from the new viewpoint and completes there
- [!] **guardrails** (SNAP-02): No readable text or logos anywhere (signs/screens stay blurred colour shapes); hands have five fingers and no extra limbs; frame is 16:9; no watermark, no flicker.
  - expect: no interpenetration or clipping through objects; no morphing or deformation of face, hands or body; no skin smoothing or beauty-filter look; no extra fingers, limbs or duplicated people; no readable text, logos or watermarks; no flicker, aspect-ratio drift or style change mid-shot
  - observed: readable neon sign in shot 2
- [ ] **voiceover**: The spoken/narrated line matches the planned voiceover and fits the shot's seconds without rushing.
  - expect: [Setup] Narration for: a cat chef in a rainy Tokyo alley
## Shot 3
- [ ] **first_frame** (SNAP-02): Compare the clip's FIRST frame with snapshot SNAP-02: it must already be mid-action, not a frozen neutral pose.
  - expect: posture: caught mid-setup — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling across the frame at a quickening stride — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- [ ] **last_frame** (SNAP-03): Compare the clip's LAST frame with snapshot SNAP-03: the action (the build action) must be cut at 50% — unfinished, momentum carrying into the next shot.
  - expect: posture: caught mid-build — weight shifted onto the leading foot, torso turned three-quarter, limbs between positions, nothing at rest; motion: travelling toward the camera at full committed speed — momentum unfinished at the cut; gaze: gaze locked on where the action is heading, not on the camera; the eyes lead the body by a fraction of a second; breath & fabric: mid-exhale at the cut; hair and loose fabric still swinging with the movement, not yet settled; cut at 50%
- [ ] **identity** (SNAP-03): Locked assets present and unchanged: @C01 (a cat chef in a rainy Tokyo alley), @S01 (general setting — clean composition, consistent characters, soft window light). Same face/outfit/palette as the lock; no duplicates, no feature averaging.
  - expect: Lock @C01 (character), @S01 (scene) and @P01 (prop) in shot 1 and reuse the same asset ids verbatim in every later prompt.
- [ ] **continuity** (SNAP-02): Play shot 2's last second into this shot's first second: SNAP-02 must equal shot 2's SNAP-02 — same posture, motion direction/speed, gaze and breath; only the viewpoint changes (the opening viewpoint of the next segment — a different angle on the same action).
  - expect: resume: the setup action resumes at 50% from the new viewpoint and completes there
- [ ] **guardrails** (SNAP-03): No readable text or logos anywhere (signs/screens stay blurred colour shapes); hands have five fingers and no extra limbs; frame is 16:9; no watermark, no flicker.
  - expect: no interpenetration or clipping through objects; no morphing or deformation of face, hands or body; no skin smoothing or beauty-filter look; no extra fingers, limbs or duplicated people; no readable text, logos or watermarks; no flicker, aspect-ratio drift or style change mid-shot
- [ ] **voiceover**: The spoken/narrated line matches the planned voiceover and fits the shot's seconds without rushing.
  - expect: [Build] Narration for: a cat chef in a rainy Tokyo alley

## Verdict

- pass 0 · fail 2 · na 0 · unchecked 15
- pass rate (judged): 0.0
- regenerate shots: [2]
- post-fix shots: [2]
- verdict: **regenerate_segment**

## Not verified by frame QC — human final check
Frame stills cannot judge these; do not claim the clip is clean until a person has checked them:
- audio quality, loudness and music balance (listen, don't look)
- lip-sync accuracy on dialogue shots
- motion smoothness between frames (judder, sudden speed changes)
- subtle morphing inside fast motion that stills cannot show
