# Muse dialect — Meta Muse Video

Original summary of the model's measured behaviour, written for
PromptForge's validation layer (`src/promptforge/dialects.py`).
Unlike the other sheets (vendor documentation), these facts come
from a practitioner measurement study: 205 viral Muse prompts
(apimodels/muse-video-prompts, CC-BY-4.0) plus 8 real MP4s run
through ffprobe and cut detection (LiEvancool, X Article
《拆完 205 条 Muse 爆款｜6 大视频流派》, 2026-12). Wording is
our own; treat the numbers as measured evidence, not vendor
guarantees.

## Hard ceiling (measured)

| Input | Limit |
|---|---|
| Output resolution | 720p (720×1280 vertical / 1280×720 horizontal) |
| Frame rate | 24fps |
| Single generation | ~10s per segment |
| Audio input | none accepted; audio is always emitted |

Spec claims beyond the ceiling are silently ignored: a viral
prompt opening with "15s, ultra-HD 4K, 30fps" produced a real
720×1280, 24fps, 10.11s file. 19.5% of the studied library
claims 11–180s durations. Dead spec words dilute the effective
instructions — delete them (`cinematic.spec_honesty_warnings`,
`fix_spec_honesty`).

## Reference images

- 36.1% of viral prompts require reference images; multi-shot
  beat-cut prompts: 96.8%. A prompt that says "按照第二张图"
  without the images attached cannot reproduce — text-only
  copies fail ~9 times in 10.
- **Reference filenames must be ASCII.** Non-ASCII names trigger
  an upstream HTTP 400 on upload (`core.validate_ref_filenames`).
- Multi-shot identity work: lock with a full-body three-view
  plus a face close-up before generating.

## Action density

Cap 2–3 natural actions per 10s segment. Measured failure: 5
strong actions in 10s → the model self-cuts at ~6.8s and a
stranger face drifts in. Long static-detail prompts applied to
motion genres starve the action (weight goes to the face).

## Prompt length is school-specific

Measured medians （字）: boyfriend POV 401, dance/selfie-vlog
~800, fashion portrait 2,124, fantasy CG 2,538, long scripts
3,758. PromptForge encodes per-genre bands in `schools.py`
(`GENRE_BUDGETS`) and warns far outside the band.

## Sound layer

Audio is always emitted. Sensory/ASMR pieces must write the
sound as the protagonist (concrete environmental sounds and
their rhythm); an unspecified sound layer becomes a cheap
mismatched BGM.

## Multi-act discipline (>10s pieces)

1. Split into ≤10s acts; never one long generation.
2. Repeat the subject paragraph (appearance, costume, props)
   verbatim in every act.
3. Chain via the previous act's last frame /
   `resume_from_snapshot_id`.
4. Carry one strong visual symbol (costume/prop) across acts.

Cross-segment face-lock is weak even with strong lock wording.
Strict same-face close-up drama routes to Seedance-class models
with strong character references.

## UGC commerce rules

- Write prompts in English for ordinary Western faces; Chinese
  prompts produce over-polished model faces.
- First frame: neutral, relaxed expression. A frowning first
  frame animates into crying.
- Split A-roll (talking) / B-roll (product); 7–9s per line.
- Product static on the table; complex handling moves to a
  silent ~4s B-roll so packaging text stays readable.

## Chinese dialogue

Long Mandarin dialogue drifts toward a Taiwan accent. For
mainland dialogue: generate silent, dub and lip-sync in post.

## When not to use Muse

- Strict same-face multi-segment close-up drama → Seedance 2.0/2.5
  multi-reference, or Google Flow character entities.
- Native 4K/60fps brand work → Muse for creative mock-ups only.
- Complex hand close-ups with multi-character packaging →
  static product B-roll + Muse talking-head A-roll.
