"""Minimal MCP server (stdio, JSON-RPC 2.0) — zero dependencies.

Tools any MCP client (Claude Code, Cursor, Gemini CLI, ...) can call:
`make_storyboard`, `storyboard_srt`, `make_character_sheet`, `check_skill`.
Run:  python -m promptforge.mcp_server
"""
from __future__ import annotations

import json
import sys

from .character import character_to_markdown, make_character_sheet
from .core import make_storyboard, to_markdown
from .exporters import to_srt
from .skillcheck import check_skill

TOOLS = [
    {
        "name": "make_storyboard",
        "description": "Turn a one-line idea into a shot-by-shot AI video storyboard (Markdown).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "idea": {"type": "string"},
                "total_seconds": {"type": "integer", "default": 25},
                "shots": {"type": "integer", "default": 5},
                "platform": {"type": "string", "default": "short", "enum": ["short", "douyin", "tiktok", "youtube", "bilibili", "square"]},
            },
            "required": ["idea"],
        },
    },
    {
        "name": "storyboard_srt",
        "description": "Generate a storyboard and return its voiceover lines as an SRT subtitle file.",
        "inputSchema": {
            "type": "object",
            "properties": {"idea": {"type": "string"}, "total_seconds": {"type": "integer", "default": 25}, "shots": {"type": "integer", "default": 5}},
            "required": ["idea"],
        },
    },
    {
        "name": "make_character_sheet",
        "description": "Build a character consistency lock sheet (turnaround + expression prompts) for AI video.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "appearance": {"type": "string"},
                "outfit": {"type": "string"},
                "palette": {"type": "string", "default": "warm pastel"},
                "personality": {"type": "string", "default": "gentle and curious"},
            },
            "required": ["name", "appearance", "outfit"],
        },
    },
    {
        "name": "check_skill",
        "description": "Validate an Agent Skill folder, scan for secrets / risky patterns, return a 0-100 safety score. Read-only.",
        "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    },
]


def handle(req: dict) -> dict | None:
    method, rid = req.get("method"), req.get("id")
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "promptforge-ai", "version": "0.2.0"}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        name = req["params"]["name"]
        args = req["params"].get("arguments", {})
        if name == "make_storyboard":
            text = to_markdown(make_storyboard(args["idea"], args.get("total_seconds", 25), args.get("shots", 5), args.get("platform", "short")))
        elif name == "storyboard_srt":
            text = to_srt(make_storyboard(args["idea"], args.get("total_seconds", 25), args.get("shots", 5)))
        elif name == "make_character_sheet":
            text = character_to_markdown(make_character_sheet(args["name"], args["appearance"], args["outfit"], args.get("palette", "warm pastel"), args.get("personality", "gentle and curious")))
        elif name == "check_skill":
            text = json.dumps(check_skill(args["path"]), ensure_ascii=False, indent=2)
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": f"unknown tool {name}"}}
        result = {"content": [{"type": "text", "text": text}]}
    elif method and method.startswith("notifications/"):
        return None
    else:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            resp = handle(json.loads(line))
        except Exception as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32603, "message": str(exc)}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
