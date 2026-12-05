# Usage Guide

## 1. Storyboards

```bash
promptforge storyboard "一只小羊在海边看日落的治愈日常" --seconds 25 --shots 5
promptforge storyboard "new product ad for a smart lamp" --platform youtube --seconds 60 --shots 8
promptforge storyboard "a horror ghost story" --format srt     # subtitle file for your editor
promptforge storyboard "how to bake bread" --format csv        # shot list for a spreadsheet / editor
promptforge storyboard "travel vlog in Kyoto" --format json    # machine-readable
```

- **Genres auto-detected** (EN + 中文): healing 治愈, comedy 搞笑, epic 史诗, romance 爱情,
  product 产品/广告, education 教程/科普, travel 旅行, horror 恐怖, kids 儿童, tech 科技.
- **Platforms**: `short` / `douyin` / `tiktok` (9:16), `youtube` / `bilibili` (16:9), `square` (1:1).
  Each preset sets the aspect ratio and a platform-specific production note.
- **Beats**: shots follow Hook → Setup → Build → Turn → Escalation → Detail → Reaction →
  Payoff → Callback → Button, truncated to the shot count you ask for.

Workflow that works well in practice:

1. Generate the character sheet first (below) and lock your character.
2. Generate the storyboard; paste the lock prompt into every shot prompt.
3. Generate each shot in your video tool, checking eyes / outfit / signature accessory per frame.
4. Export SRT from the same storyboard and drop it into your editor for captions.

### Optional: enhance a storyboard with Grok (xAI)

```bash
export XAI_API_KEY="xai-..."   # get a key at https://console.x.ai — env var only, never commit it
promptforge storyboard "a funny cat chef" --provider grok
promptforge storyboard "a funny cat chef" --provider grok --model grok-4.7 --format json
```

- Calls xAI's OpenAI-compatible API (`https://api.x.ai/v1/chat/completions`) using only the
  standard library. Default model `grok-4.7`; override with `--model` or `PROMPTFORGE_GROK_MODEL`.
- Grok rewrites each shot's visual prompt and English voiceover line (and the music
  direction); shot count, beats, camera moves and timestamps stay exactly as generated locally.
- **Fallback**: no `XAI_API_KEY`, or any API error → the local offline storyboard is
  returned and a notice is printed to stderr. The key never appears in output or errors.
- The board JSON then carries `provider: "grok"`, `model`, and `grok_enhanced: true|false`.

## 2. Character sheets

```bash
promptforge character "Mooncurl" "cream-yellow lamb, two moon curls on head, one ear up one ear down" "mint moon-print pajamas and an orange scarf" --personality "gentle and curious"
```

You get: a copy-paste lock prompt, 6 turnaround prompts (front / three-quarter / side /
back / full body / close-up) and 6 expression prompts, plus a Do / Don't checklist.

## 3. Skill checking

```bash
promptforge check-skill examples/demo-skill                 # JSON report with score
promptforge check-skill ~/.claude/skills/some-skill --format text
promptforge check-skill ./a-skill --format sarif > report.sarif   # for GitHub code scanning
```

Scoring: start at 100, −25 per error (secrets, missing SKILL.md, bad frontmatter),
−8 per warning (risky commands, injection phrases). Grades: A ≥ 90, B ≥ 75, C ≥ 60, D ≥ 40, else F.
Exit code is 0 only when there are no errors, so it drops straight into CI.

## 4. MCP server

See [MCP.md](MCP.md).
