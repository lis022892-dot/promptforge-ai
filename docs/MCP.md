# MCP Server

PromptForge ships a zero-dependency MCP server on stdio (JSON-RPC 2.0).

## Run

```bash
promptforge mcp
# or
python -m promptforge.mcp_server
# or, once the PyPI release is live:
uvx promptforge-video mcp
```

> **It looks hung — it isn't.** A stdio MCP server prints nothing and
> waits for the client to speak JSON-RPC on stdin. Started by hand in a
> terminal it will sit there silently; that is the correct behaviour.
> Stop it with Ctrl-C. To poke it manually, see *Debugging with the
> Inspector* below.

## Install by host

All hosts take the same server (`command: promptforge`, `args: ["mcp"]`,
or `uvx promptforge-video` once published); only the file and shape differ.

### Claude Code

```bash
claude mcp add promptforge -- promptforge mcp
```

### Claude Desktop

`claude_desktop_config.json` (macOS: `~/Library/Application Support/Claude/`,
Windows: `%APPDATA%\Claude\`):

```json
{
  "mcpServers": {
    "promptforge": { "command": "promptforge", "args": ["mcp"] }
  }
}
```

### Cursor

`.cursor/mcp.json` in the project (or `~/.cursor/mcp.json` globally) —
same `mcpServers` JSON as Claude Desktop above.

### VS Code (Copilot)

`.vscode/mcp.json` — note the top-level key is `servers`, not
`mcpServers`:

```json
{
  "servers": {
    "promptforge": { "command": "promptforge", "args": ["mcp"], "type": "stdio" }
  }
}
```

### Gemini CLI / other stdio clients

Same `mcpServers` JSON as Claude Desktop, in the client's own config
file. Any client that speaks MCP over stdio works.

### Passing provider keys to the server

Provider keys are read from the **server process's** environment. In
JSON configs, add an `env` block next to `command`/`args`, e.g.
`"env": { "XAI_API_KEY": "…" }` — or export the variables before
launching the host. Never commit a config file containing a real key.

## Debugging with the Inspector

The official MCP Inspector gives the server a web UI (tool list, call
forms, raw JSON-RPC):

```bash
npx @modelcontextprotocol/inspector promptforge mcp
# from a source checkout instead:
npx @modelcontextprotocol/inspector python -m promptforge.mcp_server
```

Open the printed local URL, confirm all twelve tools appear under
*Tools*, and call `make_storyboard` with `{"idea": "a funny cat chef"}`
as a smoke test. Request/response JSON is visible in the Inspector's
history panel — the fastest way to see exactly what a host sends.

## Registry metadata (`server.json`)

The repository root carries a `server.json` written against the
official MCP Registry schema
(`https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json`):
name `io.github.lis022892-dot/promptforge`, a PyPI package entry
(`promptforge-video`, `uvx`, stdio, `mcp` argument) and the optional
provider key variables, all marked secret. Its shape is pinned by
`tests/test_skill_pack.py`, and it passes the official tool's local
check (`mcp-publisher validate` → "server.json is valid").

**Submission status: prepared, not yet submitted.** The PyPI
prerequisite is done — `promptforge-video` is live on PyPI, and the
README carries the registry's ownership marker
(`mcp-name: io.github.lis022892-dot/promptforge`; note the registry
reads the marker from the *published* package, so it takes effect with
the first release whose README contains it). The one remaining step is
the maintainer's own GitHub login:

```bash
brew install mcp-publisher   # or the release binary
mcp-publisher login github
mcp-publisher publish        # reads ./server.json
```

## Tools

| Tool | Input | Returns |
|------|-------|---------|
| `make_storyboard` | `idea`, optional `total_seconds`, `shots`, `platform`, `provider`, `model`, `reference` (casebook case, v1.9) | Storyboard in Markdown |
| `storyboard_srt` | `idea`, optional `total_seconds`, `shots`, `provider`, `model`, `reference` | SRT subtitle text |
| `make_character_sheet` | `name`, `appearance`, `outfit`, optional `palette`, `personality` | Character sheet in Markdown |
| `portrait_lock` | `name`, optional `medium`, `spec_json`, `version` | Exhaustively locked portrait JSON prompt (every model-randomizable variable pinned, absences as `none`, de-slop negatives, guidance 4 / steps 28) + de-slop audit (v2.0) |
| `build_ugc_matrix` | `demo_json`, `hooks_json`, `faces_json`, optional `budget_total_usd` | UGC hook×demo matrix: per-video two-shot boards (one face per hook, shared demo), budget-guard cost + per-video cost, 定妆→试样→铺量 gates (v2.0) |
| `check_skill` | `path` | JSON safety report with score and grade (read-only) |
| `preview_storyboard` | `idea`, optional `total_seconds`, `shots`, `platform`, `provider`, `model`, `reference`, `grid` (6/9), `review_json` | The storyboard as one self-contained HTML preview page (v0.6); with `grid`, the print-ready panel grid with review badges (v1.9) |
| `fix_prompt` | `prompt`, optional `genre`, `duration`, `aspect`, `camera` | Before/after lint scores plus the rebuilt five-stage cinematic prompt (v0.6) |
| `qc_storyboard` | `board_json`, optional `observations_json` | Per-shot snapshot frame-QC checklist, or the scored four-level verdict (ready / post_fix / regenerate_segment / reject) when observations are given (v1.3) |
| `narrative_check` | `board_json` or `board` | N1–N5 narrative beat rules over a storyboard: spine completeness, single turn at 40–75% with a value flip, dead-shot + opening/final mirror check, hook gate, causality & payoff discipline — 0–100 score over four dimensions, findings with severities, metrics, stranger-retell sentence (v1.7) |
| `make_subtitles` | `transcript_json`, optional `format` (`srt`/`json`), `max_chars`, `max_seconds`, `speaker_labels` | Regrouped subtitle cues from WhisperX/Whisper word timings (v1.3) |
| `make_shot_card` | `idea`, optional `genre`, `character`, `defects` (2–3 of light/lens/medium/focus/air), `action`, `dialogue`, `aspect`, `format` (`text`/`json`), `reference` | Compositor shot-card prompt: character lock → light list → imperfection list → blocking (v1.3) |
| `share_card` | `idea`, optional `total_seconds`, `shots`, `platform`, `provider`, `model`, `reference` | The storyboard as a 1200×630 share-card HTML page (v1.3) |
| `auto_package` | `idea`, optional `model` (`generic`/`seedance`/`kling`/`veo`/`sora`), `seconds`, `aspect`, `genre`, `style` (`live`/`anime`), `reference`, `dry_run_gate` | A complete production package as text: MANIFEST (every score + known limit) plus every per-shot prompt, lint-checked to 18/18; with `dry_run_gate`, a blocked dry run withholds the shot prompts (v1.9) |
| `estimate_budget` | `board_json` or `board`, optional `backend`, `attempts`, `images_per_shot`, `total_usd`, `threshold_usd`, `mode` | Budget-guard estimate: per-shot line items with retry buffer, low–high range, sample cost, guard verdict vs cap + approval threshold (v1.8) |
| `list_backends` | optional `kind` (`video`/`image`/`tts`/`music`/`stock`/`render`) | Backend registry: capabilities, dialect bindings, planning cost models with stated price basis, license notes (v1.8) |
| `pipeline_info` | optional `name` | Pipeline preset list, or one preset plus its validation report (artifact chain, backends, gates) (v1.8) |
| `check_assets` | `ledger_json` or `ledger`, optional `board_json` or `board` | Asset license ledger validation + summary; stock/licensed/public-domain assets without provenance block publishing (v1.8). With a board, also the asset reference-chain check: unregistered `@ID` mentions are errors (v1.9) |
| `route_genre` | `goal` （起号练手/带货/分成/接单/连载）, optional `monetization` | Six-school goal routing: ranked schools + genres with prompt-length budget bands, reference dependence, mechanism, monetization and red lines (v2.0) |
| `camera_moves` | optional `genre`, `emotion`, `moves[]`, `category` | Camera-move library: 29 moves with headings/speeds/cautions, genre+emotion suggestions, motion-seam check (30-degree rule, reversal bridge advice), lighting/emotion/composition taxonomy names (v2.0) |
| `motion_spec` | optional `personality`, `easing`, `emotion`, `genre`, `spec`, `board` | Motion design system (v2.1): four personalities (duration band, signature easing, overshoot), easing/spring tables, emotion-to-motion map, Disney-quantified lint (linear-spatial ban, stagger ≤500 ms, overshoot budgets, secondary/anticipation/follow-through, 1/3 rule, exit ratio), personality application to a board. Parameter system after LottieFiles' motion-design skill (MIT) |
| `realism_check` | `idea`, optional `prompt`, `style`, `compact` | Realism layer (v2.4): detect the real-world process pack (makeup/cooking/drinks/crafts/instrument/sports/gardening/painting), return its staging block (preparation, tool loading, contact pattern, gradual build, check-and-adjust, material behaviour), and score a prompt for fake tells with repair sentences |
| `resume_plan` | `state_path` | Segment checkpoint status + resume plan: segments to run, blocked segments, next segment (v1.8) |
| `list_cases` | optional `genre` | Casebook technique library summaries `{id, title, genres, tags}` (v1.9) |
| `get_case` | `case_id` (exact id or free text) | One case in full: technique dimensions, evidence, applies_when/avoid_when (v1.9) |
| `dry_run_check` | `board_json` or `board`, optional `prompts`, `target`, `strict`, `ledger_json` | Compilation dry run verdict `{ok, findings, scores, summary, formatted}` — any error means do not generate (v1.9) |

## Protocol notes

- Implements `initialize`, `tools/list`, `tools/call`; notifications are accepted and ignored.
- Bad input returns a JSON-RPC error object; the server stays alive.
- No file writes. `check_skill` only reads the folder it is given.
- Network access happens *only* when a caller passes a non-local `"provider"`
  to `make_storyboard` / `storyboard_srt` / `preview_storyboard` — one of `grok`, `openai`, `claude`,
  `gemini`, `deepseek`, `openrouter`, `custom`, or `auto` (first configured
  key wins; priority grok → openai → claude → gemini → deepseek → openrouter
  → custom). The server then calls that provider's API using the API key from
  its own environment (e.g. `XAI_API_KEY`, `OPENAI_API_KEY`,
  `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`). Without a key (or on any API error)
  it falls back to local generation, and the Markdown result carries a note
  saying so.
