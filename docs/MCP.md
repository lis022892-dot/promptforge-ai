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
| `make_storyboard` | `idea`, optional `total_seconds`, `shots`, `platform`, `provider`, `model` | Storyboard in Markdown |
| `storyboard_srt` | `idea`, optional `total_seconds`, `shots`, `provider`, `model` | SRT subtitle text |
| `make_character_sheet` | `name`, `appearance`, `outfit`, optional `palette`, `personality` | Character sheet in Markdown |
| `check_skill` | `path` | JSON safety report with score and grade (read-only) |
| `preview_storyboard` | `idea`, optional `total_seconds`, `shots`, `platform`, `provider`, `model` | The storyboard as one self-contained HTML preview page (v0.6) |
| `fix_prompt` | `prompt`, optional `genre`, `duration`, `aspect`, `camera` | Before/after lint scores plus the rebuilt five-stage cinematic prompt (v0.6) |
| `qc_storyboard` | `board_json`, optional `observations_json` | Per-shot snapshot frame-QC checklist, or the scored four-level verdict (ready / post_fix / regenerate_segment / reject) when observations are given (v1.3) |
| `narrative_check` | `board_json` or `board` | N1–N5 narrative beat rules over a storyboard: spine completeness, single turn at 40–75% with a value flip, dead-shot + opening/final mirror check, hook gate, causality & payoff discipline — 0–100 score over four dimensions, findings with severities, metrics, stranger-retell sentence (v1.7) |
| `make_subtitles` | `transcript_json`, optional `format` (`srt`/`json`), `max_chars`, `max_seconds`, `speaker_labels` | Regrouped subtitle cues from WhisperX/Whisper word timings (v1.3) |
| `make_shot_card` | `idea`, optional `genre`, `character`, `defects` (2–3 of light/lens/medium/focus/air), `action`, `dialogue`, `aspect`, `format` (`text`/`json`) | Compositor shot-card prompt: character lock → light list → imperfection list → blocking (v1.3) |
| `share_card` | `idea`, optional `total_seconds`, `shots`, `platform`, `provider`, `model` | The storyboard as a 1200×630 share-card HTML page (v1.3) |
| `auto_package` | `idea`, optional `model` (`generic`/`seedance`/`kling`/`veo`/`sora`), `seconds`, `aspect`, `genre`, `style` (`live`/`anime`) | A complete production package as text: MANIFEST (every score + known limit) plus every per-shot prompt, lint-checked to 18/18 |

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
