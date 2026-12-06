# PromptForge Cookbook

Eight end-to-end recipes. Every command is complete and runnable as shown — no placeholders except the idea text, which you replace with your own. Everything runs offline unless a recipe says otherwise.

## 1. A 30-second vertical short, start to finish

```bash
# 1) Storyboard tuned for vertical short platforms (9:16, hook in the first second)
promptforge storyboard "a street cat steals a fish and outruns the whole market" \
  --seconds 30 --shots 6 --platform douyin

# 2) The same plan as an SRT subtitle file, ready for your editor
promptforge storyboard "a street cat steals a fish and outruns the whole market" \
  --seconds 30 --shots 6 --platform douyin --format srt > captions.srt

# 3) A shareable one-page preview of the plan (see recipe 7)
promptforge preview "a street cat steals a fish and outruns the whole market" \
  --seconds 30 --shots 6 --platform douyin -o plan.html
```

## 2. Keep a character from drifting between shots

```bash
# 1) Build the consistency sheet once: lock prompt + 6 turnaround + 6 expression prompts
promptforge character "Mooncurl" "cream-yellow lamb, two moon curls on head" \
  "mint moon pajamas, orange scarf"

# 2) Paste the sheet's lock prompt verbatim into every shot prompt of your storyboard.
#    The v1.1 lock is three-part: a @C01 token, an item-by-item inherit list,
#    a do-not-inherit list (the reference's background/pose/framing/lighting),
#    and a cross-shot clause for head turns, looking down and speaking.
promptforge storyboard "Mooncurl and Starry Sakura watch meteors on a hill" --seconds 25 --shots 5
# The storyboard's own "Consistency lock" line tells you the same rule in
# asset ids: lock @C01 (character), @S01 (scene) and @P01 (prop) in shot 1,
# reuse the same ids verbatim afterwards.
```

## 3. Enhance a storyboard with Grok

```bash
# 1) Get a key at https://console.x.ai and export it — env only, never in a file
export XAI_API_KEY="xai-..."

# 2) Grok rewrites every shot's visual prompt and voiceover line; structure stays local
promptforge storyboard "a funny cat chef" --provider grok

# 3) No key in the environment? The same command falls back to local generation
#    with a clear notice on stderr — nothing breaks, nothing is sent anywhere.
```

## 4. Vet an Agent Skill before you install it

```bash
# Read-only: validates SKILL.md frontmatter, scans for hard-coded keys,
# destructive commands, pipe-to-shell installs and prompt-injection phrases.
promptforge check-skill ~/.claude/skills/some-skill-you-downloaded --format text
# Score: 82/100 (grade B) — ISSUES FOUND ...

# Three-in-one (v1.1): score + issues + a concrete fix per issue, one output
promptforge check-skill ./my-skill --full --format text

# Machine-readable for CI: SARIF plugs straight into GitHub code scanning
promptforge check-skill ./my-skill --format sarif > results.sarif

# Try it on the bundled demo skill first
promptforge check-skill examples/demo-skill
```

## 5. Let `auto` pick whichever provider key you have

```bash
# Set any subset of these; the first key found wins, in this fixed priority:
#   grok -> openai -> claude -> gemini -> deepseek -> openrouter -> custom
export OPENAI_API_KEY="sk-..."          # or XAI_API_KEY / ANTHROPIC_API_KEY / GEMINI_API_KEY / ...
promptforge storyboard "a robot learns to fold paper cranes" --provider auto

# Pin a model explicitly (beats PROMPTFORGE_<PROVIDER>_MODEL, which beats the default)
promptforge storyboard "a robot learns to fold paper cranes" --provider auto --model grok-4.7
```

## 6. Call PromptForge from an MCP client

```json
{
  "mcpServers": {
    "promptforge": { "command": "promptforge", "args": ["mcp"] }
  }
}
```

Add that to your MCP client's config (Claude Code, Cursor, Gemini CLI, …), restart the client, then ask it to call the tools directly: `make_storyboard`, `storyboard_srt`, `make_character_sheet`, `check_skill`, `preview_storyboard` (returns the recipe-7 HTML page), `fix_prompt` (recipe 8 as a tool). Provider enhancement works here too — pass `"provider": "grok"` to `make_storyboard` with `XAI_API_KEY` set in the server's environment. Full details: [docs/MCP.md](MCP.md).

## 7. Turn a storyboard into a shareable HTML page

```bash
# From an idea, in one step — the page is fully self-contained (inline CSS,
# no external resources), so it opens offline and can be sent as a single file
promptforge preview "a lone swordsman in the rain at night" -o swordsman.html

# Or from a storyboard JSON you already exported
promptforge storyboard "a lone swordsman in the rain at night" --format json > board.json
promptforge preview --from-json board.json -o swordsman.html
```

A ready-made sample lives at [examples/preview-example.html](../examples/preview-example.html).

Posting the plan instead of sending it? `--share-card` renders the
same storyboard as a fixed 1200×630 poster page (title, stats, shot
timeline, longest-shot spotlight) — screenshot it and post it:

```bash
promptforge preview "a lone swordsman in the rain at night" --share-card -o card.html
```

## 8. Rescue a naive prompt in one command

```bash
# Score it first (a file path, exit code 1 below 13/16)
echo "epic cinematic 4K video of a swordsman, stunning, amazing quality" > naive.txt
promptforge lint-prompt naive.txt        # score: 0/16

# Then rebuild it with the same five-stage machinery as `promptforge cinematic`
promptforge fix-prompt "epic cinematic 4K video of a swordsman, stunning, amazing quality"
# fix-prompt: 0/16 -> 16/16 (genre: epic, aspect: 16:9, camera: imax) + the full fixed prompt

# Genre and camera are auto-detected / defaulted; override when you know better
promptforge fix-prompt "a chef plates a dish in a tiny kitchen" --genre product --camera alexa
```

The full before/after report from a real run: [examples/fix-prompt-example.md](../examples/fix-prompt-example.md).

## 9. Stitch a long video: the half-action cut

*This recipe encodes a rule from real production practice (summarised by a working creator, not invented by this project): when you join AI-generated clips, never let an action finish inside one clip and start again in the next — the join always shows. Instead:*

1. **Cut the action at 50%.** End the clip while the movement is still unfinished — a punch halfway out, a door halfway open, a turn halfway turned.
2. **Open the next clip from a different viewpoint** — and have that viewpoint *complete the same action*. The punch that left frame at 50% lands in the next shot, seen from the receiver's side.
3. The viewer's eye follows the motion, not the cut, so the splice disappears.

PromptForge writes this into its plans directly (v1.1):

```bash
# Every storyboard shot carries a cut_point {action, progress_pct,
# next_viewpoint, resume_point}; the board's tail frame is the last
# shot's cut point — the contract the next segment must open with.
promptforge storyboard "a boxer throws a punch in a crowded gym" --seconds 25 --shots 5

# In a series, batch chains it for you: segment N+1's opening
# description is generated from segment N's cut-point fields
# ("open mid-action: the button action resumes at 50% — first frame
# from the opening viewpoint of the next segment …").
promptforge batch series.md -o series-out/

# Cinematic prompts state the same rule per beat ("Cut point: the
# action is cut at 50% … the next beat opens from the answering
# viewpoint and completes it"); only the final beat resolves and
# freezes. lint-prompt checks for it.
promptforge cinematic "a duel at dawn" --self-check   # 16/16
```

Rule of thumb when generating by hand: if a clip ends on a *completed* action and a *static* frame, expect a visible seam; if it ends mid-motion and the next clip opens mid-motion from a new angle, expect the seam to vanish.

## 10. Keep the motion alive: action signature + the state chain

*Why do stitched AI clips so often feel like a mannequin show — every clip starting from the same still, neutral pose, moving at one flat speed, stopping dead at the end? Because each generation, left alone, **resets**: it invents a fresh start state, a fresh way of moving, and a full stop. Thirty seconds in, the character has been re-born six times. Two PromptForge mechanisms exist to kill the reset (both v1.1, both from real production practice):*

**1. The action signature — the *way* of moving is part of the character.**
A face can stay pixel-identical while the movement drifts, and viewers still read a different person. So the character sheet locks movement the way it locks the face:

```bash
promptforge character "Mira" "long black hair, round face" "red coat and black boots" \
  --dominant-side left
# -> identity_lock.action_signature: centre of gravity, force sequence
#    (ground -> hips -> torso -> limbs), speed curve (gather slow,
#    release fast, settle soft), dominant side, breath pattern,
#    settle habit — rendered into the lock prompt, so it is pasted
#    into every shot with the face.
```

**2. The start/end state chain — no shot starts from zero.**
Every storyboard shot records a full `end_state` at its cut point — posture, motion direction *and* speed, gaze point, breath & fabric dynamics — and the next shot's `start_state` **is** that end state, verbatim. Only the viewpoint changes (recipe 9's half-action cut is where the hand-off happens). Shot 1 doesn't start from a statue either: it opens on a breathing character whose first movement has already begun.

```bash
promptforge storyboard "a duel at dawn" --seconds 30 --shots 6 --format json
# shots[i].start_state == shots[i-1].end_state, for every i — the
# chain is enforced by validate_state_chain() and repaired
# automatically in batch mode; across a batch, segment N+1's first
# shot starts in segment N's final end state, so second 31 continues
# second 30's movement instead of restarting it.
```

Rule of thumb: if a clip *begins* at rest and *ends* at rest, it will feel like a puppet being wound up and put down. If it begins mid-breath and ends mid-action, the character stays alive across the whole piece.

## 11. Frame-check your generations before you stitch (snapshots + QC)

*Recipe 10 keeps the motion alive on paper; this recipe verifies the
generator actually obeyed. Every shot boundary is a named snapshot
(`SNAP-00` opening, `SNAP-01`… at the cut points), so "does shot 2
continue shot 1?" becomes a frame comparison with a yes/no answer.*

```bash
promptforge storyboard "a duel at dawn" --seconds 30 --shots 6 --format json > board.json
# generate the six clips, extract each clip's first + last frame, then:
promptforge qc board.json
# -> per-shot checklist: first frame vs SNAP-NN start state, last frame
#    vs end snapshot + 50% cut, identity assets, continuity, guardrails,
#    voiceover
echo '{"shots": {"3": {"continuity": "fail"}}}' > obs.json
promptforge qc board.json --observations obs.json
# -> verdict: regenerate_segment · regenerate shots: [3] · exit 1
```

Reshoot only the listed shots, restating their start/end snapshots
in the prompt ("start from SNAP-02 exactly — same posture, same
momentum, same breath; end at SNAP-03 with the action cut at 50%").
Unfilled checks stay `unchecked`: the verdict only turns `ready`
when every check has been judged. Full walkthrough:
[examples/qc-example.md](../examples/qc-example.md).

## 12. Word-timed subtitles from a WhisperX transcript

*Hand-estimated subtitle timing drifts; word-level forced alignment
doesn't. Run WhisperX (external tool) over your narration audio,
then let PromptForge regroup its word timings into cues that
respect speakers, sentences, silences and reading speed.*

```bash
promptforge subtitles transcript.json --speaker-labels -o subs.srt
promptforge subtitles transcript.json --format json > cues.json
# cues.json keeps every word's start/end/score — snap clip
# boundaries to word starts (start = first word − 0.15s pad,
# end = last word + 0.25s) and treat speaker changes after a
# pause as your strongest cut points.
```

Words the aligner could not place arrive flagged
`timing_source: "interpolated"`; never anchor a cut on them.
CJK narration: `--max-chars 20 --max-cps 9`. Worked example:
[examples/subtitles-example.md](../examples/subtitles-example.md).

## 13. Make one shot look photographed, not rendered (shot cards)

*AI images look fake because they are too perfect: no light spills,
no flare, everything sharp, air without distance. The fix is a
shot card — name every light first, then write the imperfections
those lights cause. No point source, no flare, no bokeh.*

```bash
# 1) Build the card: lock -> lights -> defects -> blocking
promptforge shotcard "a swordsman in the rain" --genre noir

# 2) Want a specific effect? Place its light first
promptforge shotcard --quickref
# film halation: place neon signs, warning lights, street lamps -> write "..."

# 3) Reuse a character sheet's @C01 lock, pick your own defects
promptforge character "Lily" "long black ponytail" "cream cardigan" --format json > lily.json
promptforge shotcard "a campus greeting" --genre romance \
  --character-json lily.json --defects focus,light
```

Capture clean; add grain (per-frame, stronger in shadows),
halation and a whisper of vignette in post — model-generated grain
comes out smeared and static. Hunting for a reference look first?
[PROMPT-SOURCES.md](PROMPT-SOURCES.md) maps 16 prompt libraries;
extract structure, rewrite in your own words, lint before use.
