# MCP Server

PromptForge ships a zero-dependency MCP server on stdio (JSON-RPC 2.0).

## Run

```bash
promptforge mcp
# or
python -m promptforge.mcp_server
```

## Client config

```json
{
  "mcpServers": {
    "promptforge": { "command": "promptforge", "args": ["mcp"] }
  }
}
```

Works with any MCP client (Claude Code, Cursor, Gemini CLI, Copilot, …).

## Tools

| Tool | Input | Returns |
|------|-------|---------|
| `make_storyboard` | `idea`, optional `total_seconds`, `shots`, `platform`, `provider`, `model` | Storyboard in Markdown |
| `storyboard_srt` | `idea`, optional `total_seconds`, `shots`, `provider`, `model` | SRT subtitle text |
| `make_character_sheet` | `name`, `appearance`, `outfit`, optional `palette`, `personality` | Character sheet in Markdown |
| `check_skill` | `path` | JSON safety report with score and grade (read-only) |
| `preview_storyboard` | `idea`, optional `total_seconds`, `shots`, `platform`, `provider`, `model` | The storyboard as one self-contained HTML preview page (v0.6) |
| `fix_prompt` | `prompt`, optional `genre`, `duration`, `aspect`, `camera` | Before/after lint scores plus the rebuilt five-stage cinematic prompt (v0.6) |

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
