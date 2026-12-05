# Changelog

## 0.4.0 — 2026-12-05

- **New: cinematic 5-stage prompt builder** (`promptforge cinematic`) —
  generates model-ready video prompts in the five-stage structure used by
  top AI-short-film creators: core-theme tags, character & scene with
  deliberate imperfections, real camera/lens anchoring (IMAX + Panavision,
  ARRI Alexa 65, anamorphic, 16mm), breath-like handheld camera rules,
  per-second storyboard beats, an empty ending, production-audio-only
  rule and no-readable-text guardrails. Ten genre packs.
- **New: `promptforge lint-prompt`** — scores any video prompt against a
  10-item cinematic checklist (camera body, lens, focal/aperture,
  imperfections, beats, camera rule, quiet ending, audio rule,
  guardrails, aspect). Generated prompts self-check at 10/10; a naive
  "epic cinematic 4K" prompt scores 3/10.
- 29 tests.


## 0.3.0 — 2026-12-05

- **Grok / xAI provider** (new, `src/promptforge/grok.py`): optional storyboard enhancement with a Grok model via xAI's OpenAI-compatible API (`https://api.x.ai/v1`, `/chat/completions`), implemented with the standard library only (`urllib`) — still zero dependencies. Default model `grok-4.7` (per the official xAI docs), overridable via `--model` or `PROMPTFORGE_GROK_MODEL`.
- **Key safety**: the API key is read only from the `XAI_API_KEY` environment variable; it is never hard-coded, written to a file, or included in any notice or error message.
- **Fallback**: with `--provider grok` but no key, or on any API/network error, generation falls back to the local offline storyboard and prints a clear notice (stderr on the CLI, a note in MCP Markdown output).
- **CLI**: `storyboard` gains `--provider {local,grok}` and `--model`.
- **MCP**: `make_storyboard` and `storyboard_srt` accept optional `provider` / `model` arguments (defaults unchanged, fully backward compatible); server version now reports the package version.
- **Docs**: new "Building with Grok" README section (setup, examples, fallback behaviour); the roadmap's "Optional OpenAI-compatible endpoint" item is now shipped as the Grok/xAI integration; usage guide updated.
- **Tests**: 13 → 22, including mocked-network Grok tests (request construction with the env key, no-key fallback, HTTP-error fallback without key leakage, network-error fallback, unusable-reply fallback).

## 0.2.0 — 2026-12-05

- **Genres**: 4 → 10 (added product, education, travel, horror, kids, tech), bilingual EN/中文 detection.
- **Platforms**: presets for short / douyin / tiktok / youtube / bilibili / square with aspect ratios and production notes.
- **Beats**: extended from 5 to 10 story beats; shots now carry start/end timestamps.
- **Character sheets** (new): consistency lock prompt, 6 turnaround prompts, 6 expression prompts, Do/Don't checklist. CLI `character` + MCP tool `make_character_sheet`.
- **Exporters** (new): SRT subtitles and CSV shot lists from any storyboard. CLI `--format srt|csv`, MCP tool `storyboard_srt`.
- **Skill checker**: more secret patterns (GitHub PAT, Google API key, Slack token, JWT), more risk patterns (base64 decode pipe, chmod 777, sudo, shell=True, eval/exec, hidden-behaviour instructions), a 0–100 safety score with A–F grade, text report, and SARIF output for GitHub code scanning.
- **Docs**: full usage guide, MCP guide, contributing guide, security policy.
- **Tests**: 6 → 13.

## 0.1.0 — 2026-12-05

- Initial release: storyboard generator (4 genres), Agent Skill validator, MCP server with 2 tools, CLI, CI, MIT license.
