# Changelog

## 0.6.0 — 2026-12-05

- **New: `promptforge preview`** (`src/promptforge/preview.py`) — renders a storyboard as **one self-contained HTML page**: shot cards with beat, timestamps, camera, full visual/negative prompts, English voiceover and beat notes, plus genre/platform/aspect chips and the consistency lock. Inline CSS only — no external resources, no scripts — so the file opens offline and can be shared as-is. Input is either a fresh idea (same `--seconds/--shots/--platform/--provider/--model` options as `storyboard`) or an existing storyboard JSON via `--from-json`; output goes to `-o file` or stdout. This ships the roadmap's long-standing "HTML storyboard preview page" item.
- **New: `promptforge fix-prompt`** (`src/promptforge/fixprompt.py`) — rebuilds a naive video prompt into a five-stage cinematic prompt by reusing the *same* machinery as `cinematic` (genre packs, camera anchoring, imperfection banks, handheld rule, beats, guardrails) and scores both sides with the *same* `lint_prompt`, so the comparison is honest: the bundled example goes **0/10 → 10/10**. Genre auto-detects from the prompt text (override with `--genre`); aspect defaults to 9:16 when the prompt says vertical/9:16, else 16:9. Input is a text argument or `--file`.
- **MCP: 4 → 6 tools** — new `preview_storyboard` (returns the HTML page) and `fix_prompt` (returns the before/after report). The original four tools are unchanged.
- **Examples library** (`examples/`) — four new files, all real CLI output (commands listed in `examples/README.md`): a complete storyboard, a complete cinematic prompt with its 10/10 self-check, the matching HTML preview page, and a fix-prompt before/after report.
- **Cookbook** (`docs/COOKBOOK.md`) — eight end-to-end recipes with complete commands: vertical-short workflow, character consistency, Grok enhancement, Skill vetting, `auto` provider mode, MCP client setup, HTML sharing pages, and one-command prompt rescue. Linked from the README and the usage guide, which also gains preview/fix sections.
- **Roadmap doc** (`docs/ROADMAP.md`) — the forward backlog in one place: v0.7 candidates (`compare` command, PyPI release preparation, MCP Registry submission materials), v0.8 candidates (real provider output gallery, more genre packs, batch/project-file mode) and long-term exploration (Web UI, video-generation API evaluation), with the items that need maintainer keys or decisions marked as such.
- **Tests**: 51 → 65, including HTML structure/field/escaping/self-containment tests, JSON round-trip and rejection, CLI preview from idea and from JSON, fix-prompt score lift (naive ≤3 → fixed ≥9), genre auto-detect/override, aspect detection, and MCP coverage for the two new tools plus the original four.

## 0.5.0 — 2026-12-05

- **Multi-provider LLM enhancement** (new, `src/promptforge/providers.py`): the v0.3.0 Grok-only client is generalised into one provider layer. New providers, each verified against the vendor's official docs: **OpenAI** (`https://api.openai.com/v1/chat/completions`, Bearer `OPENAI_API_KEY`, default `gpt-6.2-astra`), **Claude** (Anthropic Messages API `https://api.anthropic.com/v1/messages`, `x-api-key` + `anthropic-version: 2023-06-01`, native `system`/`max_tokens` format and `content[]` reply parsing, default `claude-opus-5-5`), **Gemini** (`https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`, `x-goog-api-key` from `GEMINI_API_KEY` or `GOOGLE_API_KEY`, native `contents/parts` format and `candidates[]` reply parsing, default `gemini-4-carbon`), **DeepSeek** (OpenAI-compatible `https://api.deepseek.com/chat/completions`, default `deepseek-chat`), **OpenRouter** (OpenAI-compatible `https://openrouter.ai/api/v1/chat/completions`, default `openai/gpt-4o`), and **custom** (any OpenAI-compatible endpoint via `PROMPTFORGE_CUSTOM_BASE_URL` / `PROMPTFORGE_CUSTOM_API_KEY` / `PROMPTFORGE_CUSTOM_MODEL`). Grok behaviour is unchanged; `promptforge.grok` remains as a backward-compatible shim.
- **`--provider auto`**: picks the first provider with credentials in the environment, in the fixed priority **grok → openai → claude → gemini → deepseek → openrouter → custom**; with no key anywhere it is plain local generation. Per-provider model overrides follow one pattern: `--model`, then `PROMPTFORGE_<PROVIDER>_MODEL`, then the built-in default.
- **CLI / MCP**: `storyboard --provider` now accepts `{local,grok,openai,claude,gemini,deepseek,openrouter,custom,auto}`; MCP `make_storyboard` / `storyboard_srt` accept the same provider list (defaults unchanged). Board JSON now carries a generic `enhanced: true|false` flag (`grok_enhanced` is still set for Grok, for compatibility).
- **Key safety (unchanged, now enforced for all providers)**: keys are read only from environment variables, never hard-coded, written to a file, or printed; server error details are scrubbed of the key before they can reach a notice. Tests assert a fake key never appears in any notice — including when a mock server echoes the key back in its error message.
- **Fallback (unchanged)**: no key, HTTP error, network error or unusable reply → local offline storyboard plus a clear notice, for every provider.
- **Docs**: README gains a multi-provider comparison table, an `auto` / `custom` guide, and keeps the "Building with Grok" chapter; USAGE and MCP guides updated. Note: no real API keys were available during development, so every provider is covered by mocked-network tests only — no live API call has been made.
- **Tests**: 29 → 51, including per-provider request construction (URL / auth header / model / body), Anthropic and Gemini native-format request *and* response parsing, no-key and error fallbacks for every provider, key-leak assertions, and `auto` priority tests.
- Also in this release line: the skill checker's SARIF tool version now follows the package `__version__` instead of a hard-coded string.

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
