"""The repo's own distribution artefacts: server.json (MCP Registry
schema), skills/promptforge/SKILL.md (Agent Skills spec) and the
.claude-plugin manifests. These tests pin the documented constraints so
a version bump or edit cannot silently break submittability."""
import json
import re
from pathlib import Path

from promptforge import __version__

ROOT = Path(__file__).resolve().parent.parent


def _frontmatter(text: str) -> dict:
    assert text.startswith("---\n")
    block = text[4:text.index("\n---", 4)]
    out = {}
    for line in block.splitlines():
        if re.match(r"^[a-z-]+:", line):
            k, _, v = line.partition(":")
            out[k.strip()] = v.strip()
    return out


def test_server_json_matches_official_schema_constraints():
    data = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    assert data["$schema"].startswith("https://static.modelcontextprotocol.io/schemas/")
    # name: reverse-DNS, exactly one slash
    assert re.fullmatch(r"[a-zA-Z0-9.-]+/[a-zA-Z0-9._-]+", data["name"])
    assert data["name"] == "io.github.lis022892-dot/promptforge"
    assert 1 <= len(data["description"]) <= 100  # registry hard cap
    assert data["version"] == __version__
    assert data["repository"] == {
        "url": "https://github.com/lis022892-dot/promptforge-ai", "source": "github"}
    pkg = data["packages"][0]
    assert pkg["registryType"] == "pypi" and pkg["identifier"] == "promptforge-video"
    assert pkg["version"] == __version__ and pkg["transport"] == {"type": "stdio"}
    assert pkg["runtimeHint"] == "uvx"
    assert [a["value"] for a in pkg["packageArguments"]] == ["mcp"]
    secret_names = {e["name"] for e in pkg["environmentVariables"]}
    assert {"XAI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"} <= secret_names
    assert all(e["isSecret"] for e in pkg["environmentVariables"])
    # no key material anywhere in the file
    assert not re.search(r"(sk-|xai-)[A-Za-z0-9]{10,}", json.dumps(data))


def test_readme_carries_mcp_registry_ownership_marker():
    # The MCP Registry verifies PyPI package ownership via an
    # `mcp-name: <server name>` line in the *published* package README
    # (official quickstart, troubleshooting table). Pin it so a README
    # rewrite cannot silently drop it before the next release.
    data = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"mcp-name: {data['name']}" in readme


def test_skill_md_follows_agent_skills_spec():
    skill_dir = ROOT / "skills" / "promptforge"
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    fm = _frontmatter(text)
    assert fm["name"] == "promptforge" == skill_dir.name
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", fm["name"]) and len(fm["name"]) <= 64
    assert 1 <= len(fm["description"]) <= 1024
    assert "storyboard" in fm["description"]
    body = text.split("\n---", 1)[1]
    assert len(body.splitlines()) < 500  # progressive-disclosure discipline
    for cmd in ("storyboard", "cinematic", "check-skill", "compare", "preview"):
        assert f"promptforge {cmd}" in text


def test_claude_plugin_manifests_parse_and_agree():
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert plugin["name"] == "promptforge" and plugin["version"] == __version__
    assert plugin["skills"] == ["./skills/promptforge"]
    assert (ROOT / "skills" / "promptforge" / "SKILL.md").is_file()
    entry = market["plugins"][0]
    assert entry["name"] == plugin["name"] and entry["version"] == plugin["version"]
    assert entry["source"] == "./" and entry["skills"] == plugin["skills"]


def test_own_skill_passes_own_checker():
    from promptforge.skillcheck import check_skill

    report = check_skill(str(ROOT / "skills" / "promptforge"))
    assert report["ok"], report["issues"]
    assert report["score"] >= 90
