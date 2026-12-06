---
name: promptforge
description: Builds AI short-video storyboards, five-stage cinematic prompts, character consistency sheets and HTML preview pages from one-line ideas, validates prompts against Seedance/Kling model limits, and safety-checks other Agent Skills before installation. Use when the user wants a video storyboard or shot list, a film-grade video prompt, a prompt scored or fixed, a character sheet, or a safety report on a skill folder.
license: MIT
metadata:
  version: 1.1.0
  homepage: https://github.com/lis022892-dot/promptforge-ai
---

# PromptForge — AI video planning toolkit

PromptForge is a local-first, zero-dependency Python CLI (with an MCP
server) for AI video work. Everything runs offline with no API key;
optional provider keys in the environment enhance storyboards via an
LLM. Prefer the CLI commands below; if the `promptforge` command is not
installed, run the same subcommands as `python -m promptforge.cli …`
from a checkout of the repository.

## When to use which command

| User wants | Run |
|---|---|
| A shot-by-shot plan for a video | `promptforge storyboard "<idea>" --seconds 25 --shots 5` |
| A whole series of videos at once | `promptforge batch project.json -o out/ --cinematic` (JSON or Markdown manifest; per-item storyboards + index page) |
| One polished prompt to paste into a video model | `promptforge cinematic "<idea>" --genre epic --camera imax --self-check` |
| A structured JSON prompt (Veo-style workflows) | `promptforge cinematic "<idea>" --format json` (add `--shot N` for a single shot only) |
| A prompt checked / rescued | `promptforge lint-prompt <file>` / `promptforge fix-prompt "<naive prompt>"` |
| Storyboard vs cinematic, side by side | `promptforge compare "<idea>"` |
| A character that must not drift between shots | `promptforge character "<name>" "<appearance>" "<outfit>"` |
| A shareable storyboard page | `promptforge preview "<idea>" -o board.html` |
| To vet a skill before installing it | `promptforge check-skill <folder>` (add `--full` for score + issues + a fix per issue in one output) |

## Key options

- `--platform short|douyin|tiktok|youtube|bilibili|square` on
  `storyboard` / `preview` sets aspect and pacing (9:16 vertical for the
  short platforms, 16:9 for youtube/bilibili, 1:1 for square).
- `--format md|json|srt|csv` on `storyboard` for downstream tools.
- `--model-target seedance|kling|veo|sora` on `storyboard` / `cinematic`
  validates the result against that model's documented limits
  (duration window — Veo and Sora have discrete allowed lengths —
  aspect ratios, Kling's prompt cap and separate negative field,
  Veo's `negativePrompt` parameter, Seedance's `@Image 1` reference
  roles). Warnings go to stderr; the output itself is never silently
  rewritten. Heed the warnings before submitting the prompt to the
  model.
- `promptforge eval` runs the declarative regression suite
  (`evals/cases.json`) over every generator and reports a pass rate;
  use it after changing generator code to prove nothing regressed.
- `--provider grok|openai|claude|gemini|deepseek|openrouter|custom|auto`
  enhances a storyboard with that provider's model **only if** its API
  key is already present in the environment (`XAI_API_KEY`,
  `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, …). Never ask
  the user to paste a key into chat, never write a key to a file, and
  never pass a key as a command-line argument. With no key, the tool
  falls back to local generation and says so — that is normal, not an
  error.

## MCP alternative

If the PromptForge MCP server is configured in the host, the same work
is available as tools: `make_storyboard`, `storyboard_srt`,
`make_character_sheet`, `check_skill`, `preview_storyboard`,
`fix_prompt`. Use the tools when present; use the CLI otherwise.

## Working rules

- Treat `check-skill` output as a gate: a score below 60 or any
  `error`-level issue means do not install that skill until the user has
  seen the report.
- `lint-prompt` scores out of 15; below 12, offer `fix-prompt` instead of
  hand-editing the prompt.
- Generated prompts use original characters only and carry a
  no-readable-text guardrail by design — do not strip it.
- All commands are deterministic offline except a provider call the
  user has configured; results can be shown to the user verbatim.
