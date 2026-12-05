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

# 2) Paste the sheet's lock prompt verbatim into every shot prompt of your storyboard
promptforge storyboard "Mooncurl and Starry Sakura watch meteors on a hill" --seconds 25 --shots 5
# The storyboard's own "Consistency lock" line tells you the same rule: lock
# character, outfit, palette and lighting in shot 1, reuse verbatim afterwards.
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

## 8. Rescue a naive prompt in one command

```bash
# Score it first (a file path, exit code 1 below 8/10)
echo "epic cinematic 4K video of a swordsman, stunning, amazing quality" > naive.txt
promptforge lint-prompt naive.txt        # score: 0/10

# Then rebuild it with the same five-stage machinery as `promptforge cinematic`
promptforge fix-prompt "epic cinematic 4K video of a swordsman, stunning, amazing quality"
# fix-prompt: 0/10 -> 10/10 (genre: epic, aspect: 16:9, camera: imax) + the full fixed prompt

# Genre and camera are auto-detected / defaulted; override when you know better
promptforge fix-prompt "a chef plates a dish in a tiny kitchen" --genre product --camera alexa
```

The full before/after report from a real run: [examples/fix-prompt-example.md](../examples/fix-prompt-example.md).
