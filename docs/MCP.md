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
| `make_storyboard` | `idea`, optional `total_seconds`, `shots`, `platform` | Storyboard in Markdown |
| `storyboard_srt` | `idea`, optional `total_seconds`, `shots` | SRT subtitle text |
| `make_character_sheet` | `name`, `appearance`, `outfit`, optional `palette`, `personality` | Character sheet in Markdown |
| `check_skill` | `path` | JSON safety report with score and grade (read-only) |

## Protocol notes

- Implements `initialize`, `tools/list`, `tools/call`; notifications are accepted and ignored.
- Bad input returns a JSON-RPC error object; the server stays alive.
- No network access, no file writes. `check_skill` only reads the folder it is given.
