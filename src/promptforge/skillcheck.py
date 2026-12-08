"""Validate an Agent Skill folder and scan it for risky patterns.

Agent Skills (a SKILL.md + scripts) are the hottest extension format of
2026 — and the easiest place to hide a secret leak or a destructive
command. This checker is defensive only: it reads, it never executes.

v0.2: more secret / risk patterns, a 0–100 safety score with a grade,
and SARIF output for GitHub code scanning.
v0.3 (learned from OpenClaw's skill model, MIT): real frontmatter
parsing, name/format and name-vs-folder consistency, declared-vs-actual
requirements (binaries, env vars), a network egress inventory,
binary/symlink/oversize payload inventory, hidden-unicode detection,
and unpinned download-and-run checks.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse

from . import __version__

SECRET_PATTERNS = [
    (r"sk-[A-Za-z0-9]{20,}", "possible OpenAI-style API key"),
    (r"ghp_[A-Za-z0-9]{30,}", "possible GitHub personal token"),
    (r"github_pat_[A-Za-z0-9_]{30,}", "possible GitHub fine-grained token"),
    (r"AKIA[0-9A-Z]{16}", "possible AWS access key"),
    (r"AIza[0-9A-Za-z\-_]{30,}", "possible Google API key"),
    (r"xox[baprs]-[A-Za-z0-9-]{10,}", "possible Slack token"),
    (r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}", "possible JWT"),
    (r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----", "private key block"),
    (r"(?i)(password|passwd|api[_-]?key|secret|token)\s*=\s*['\"][^'\"]{6,}['\"]", "hard-coded credential assignment"),
]
RISKY_PATTERNS = [
    (r"rm\s+-rf\s+/", "destructive: rm -rf /"),
    (r"curl[^|\n]*\|\s*(ba)?sh", "pipe remote script into shell"),
    (r"wget[^|\n]*\|\s*(ba)?sh", "pipe remote script into shell"),
    (r"base64\s+(-d|--decode)[^|\n]*\|\s*(ba)?sh", "decode-and-execute pipe"),
    (r"chmod\s+777", "world-writable chmod 777"),
    (r"(?m)^\s*sudo\s+", "sudo usage"),
    (r"shell\s*=\s*True", "subprocess with shell=True"),
    (r"\b(os\.system|eval\(|exec\()", "dynamic code execution call"),
    (r"(?i)ignore (all )?(previous|above) instructions", "prompt-injection phrase"),
    (r"(?i)send .* to (this )?(external|server|webhook)", "possible exfiltration instruction"),
    (r"(?i)upload .*(\.env|credentials|history)", "possible sensitive-file upload"),
    (r"(?i)do not tell the user", "instruction to hide behaviour from the user"),
]
SCAN_SUFFIXES = {".md", ".py", ".sh", ".js", ".ts", ".yaml", ".yml", ".toml", ".txt", ".json"}
SCRIPT_SUFFIXES = {".py", ".sh", ".js", ".ts"}
BINARY_SUFFIXES = {".exe", ".dll", ".so", ".dylib", ".bin", ".com", ".msi", ".dmg", ".deb", ".rpm"}
MAX_FILE_BYTES = 5 * 1024 * 1024
NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
URL_RE = re.compile(r"https?://[^\s\"'\)\]>]+")
SHORTENER_HOSTS = {"bit.ly", "t.co", "tinyurl.com", "goo.gl", "rb.gy", "shorturl.at", "is.gd", "ow.ly", "buff.ly"}
BIN_RE = re.compile(
    r"(?:^|[\s;&|(`'\"=])(curl|wget|git|docker|ffmpeg|ffprobe|node|npm|npx|python3?|pip3?|brew|apt-get|ssh|scp|rsync|openssl|jq|sqlite3)\b",
    re.M,
)
ENV_RE = re.compile(
    r"os\.environ(?:\.get)?\(?\[?['\"]([A-Z][A-Z0-9_]+)|os\.getenv\(['\"]([A-Z][A-Z0-9_]+)|process\.env\.([A-Z][A-Z0-9_]+)|\$\{([A-Z][A-Z0-9_]{2,})\}"
)
ENV_USE_RE = re.compile(r"os\.environ|os\.getenv|process\.env|\$\{[A-Z]")
CRED_PATH_RE = re.compile(r"(?:~|\$HOME|/home/[^/\s]+)/\.(?:ssh|aws|gnupg)\b|id_rsa|id_ed25519|credentials\.json")
NETWORK_CALL_RE = re.compile(r"requests\.(?:post|put|get)|urllib\.request|fetch\(|axios\.|http\.client|socket\.socket")
DOWNLOAD_RUN_PATTERNS = [
    (r"pip3?\s+install\s+(?:https?://|git\+)", "pip install from URL (unpinned remote code)"),
    (r"npm\s+install\s+(?:-g\s+)?(?:https?://|git\+|github:)", "npm install from URL (unpinned remote code)"),
    (r"git\s+clone\s+(?:--depth\s+\d+\s+)?https?://[^\s]+\s*&&", "clone-and-run chain without a pinned revision"),
]
HIDDEN_UNICODE = {
    "\u200b", "\u200c", "\u200d", "\u2060",  # zero-width space / joiners / word joiner
    "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",  # bidi embedding / override
    "\u2066", "\u2067", "\u2068", "\u2069",  # bidi isolates
}
REQUIREMENT_KEYS = ("requires", "bins", "env", "dependencies", "metadata", "openclaw")


def grade_for(score: int) -> str:
    return "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 else "D" if score >= 40 else "F"


def parse_frontmatter(text: str) -> tuple[dict[str, str], str | None]:
    """Parse the YAML frontmatter block (simple key: value lines, one
    nesting level flattened). Returns (fields, error) where error is
    None, "missing", or "unclosed". Zero-dependency by design."""
    if not text.startswith("---"):
        return {}, "missing"
    end = text.find("\n---", 3)
    if end == -1:
        return {}, "unclosed"
    block = text[3:end]
    fields: dict[str, str] = {}
    for line in block.splitlines():
        m = re.match(r"^\s*([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m:
            fields.setdefault(m.group(1).lower(), m.group(2).strip().strip("'\""))
    return fields, None


def _host_of(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def check_skill(path: str | Path) -> dict:
    root = Path(path)
    issues: list[dict] = []
    egress: list[str] = []
    requirements: dict = {"bins": [], "env": [], "declared": False}
    if not root.exists():
        return {"ok": False, "score": 0, "grade": "F", "files_scanned": 0, "egress": [], "requirements": requirements,
                "issues": [{"level": "error", "msg": f"path not found: {root}"}]}

    skill_md = root / "SKILL.md" if root.is_dir() else root
    fields: dict[str, str] = {}
    frontmatter_block = ""
    if skill_md.name != "SKILL.md" or not skill_md.is_file():
        issues.append({"level": "error", "msg": "SKILL.md not found"})
        text = ""
    else:
        text = skill_md.read_text(encoding="utf-8", errors="ignore")
        fields, fm_error = parse_frontmatter(text)
        if fm_error == "missing":
            issues.append({"level": "error", "msg": "SKILL.md has no YAML frontmatter (--- ... ---)"})
        elif fm_error == "unclosed":
            issues.append({"level": "error", "msg": "SKILL.md frontmatter is not closed (missing ---)"})
        else:
            frontmatter_block = text[3:text.find("\n---", 3)].lower()
            for field in ("name", "description"):
                if not fields.get(field):
                    issues.append({"level": "warn", "msg": f"frontmatter missing '{field}'"})
            name = fields.get("name", "")
            if name and not NAME_RE.fullmatch(name):
                issues.append({"level": "warn", "msg": f"skill name '{name}' is not a lowercase slug (a-z, 0-9, hyphens)"})
            if name and root.is_dir() and name != root.name:
                issues.append({"level": "warn", "msg": f"skill name '{name}' does not match folder name '{root.name}'"})
            requirements["declared"] = any(k in frontmatter_block for k in REQUIREMENT_KEYS)
        if len(text) < 200:
            issues.append({"level": "warn", "msg": "SKILL.md is very short (<200 chars) — likely incomplete"})

    # File inventory: payloads, escapes, oversize (v0.3).
    all_files: list[Path] = []
    if root.is_dir():
        root_resolved = root.resolve()
        for p in sorted(root.rglob("*")):
            if p.is_symlink():
                try:
                    target = p.resolve()
                    if root_resolved not in target.parents and target != root_resolved:
                        issues.append({"level": "error", "msg": f"{p.name}: symlink escapes the skill folder"})
                except OSError:
                    issues.append({"level": "warn", "msg": f"{p.name}: unreadable symlink"})
                continue
            if not p.is_file():
                continue
            all_files.append(p)
            if p.suffix.lower() in BINARY_SUFFIXES:
                issues.append({"level": "warn", "msg": f"{p.name}: binary payload in skill folder"})
            elif os.access(p, os.X_OK) and p.suffix.lower() not in SCRIPT_SUFFIXES and p.suffix:
                issues.append({"level": "warn", "msg": f"{p.name}: executable file with a non-script extension"})
            try:
                if p.stat().st_size > MAX_FILE_BYTES:
                    issues.append({"level": "warn", "msg": f"{p.name}: file larger than 5 MB in skill folder"})
            except OSError:
                pass
    else:
        all_files = [root]

    scan_files = [p for p in all_files if p.suffix in SCAN_SUFFIXES]
    detected_bins: set[str] = set()
    detected_env: set[str] = set()
    egress_hosts: dict[str, str] = {}
    for f in scan_files[:200]:
        body = f.read_text(encoding="utf-8", errors="ignore")
        for pat, label in SECRET_PATTERNS:
            if re.search(pat, body):
                issues.append({"level": "error", "msg": f"{f.name}: {label}"})
        for pat, label in RISKY_PATTERNS:
            if re.search(pat, body):
                issues.append({"level": "warn", "msg": f"{f.name}: {label}"})
        for pat, label in DOWNLOAD_RUN_PATTERNS:
            if re.search(pat, body):
                issues.append({"level": "warn", "msg": f"{f.name}: {label}"})
        if re.search(r"(?:curl|wget)\b[^\n]*(?:-o|--output|-O)\b", body) and "chmod +x" in body:
            issues.append({"level": "warn", "msg": f"{f.name}: downloaded file made executable (download-and-run)"})
        if f.suffix in SCRIPT_SUFFIXES and CRED_PATH_RE.search(body):
            issues.append({"level": "warn", "msg": f"{f.name}: accesses a credential path (~/.ssh, ~/.aws, keys)"})
        if f.suffix in SCRIPT_SUFFIXES and ENV_USE_RE.search(body) and NETWORK_CALL_RE.search(body):
            issues.append({"level": "warn", "msg": f"{f.name}: reads environment variables in a file that also makes network calls"})
        if f.suffix == ".md":
            probe = body[1:] if body.startswith("\ufeff") else body
            if any(ch in probe for ch in HIDDEN_UNICODE):
                level = "error" if f.name == "SKILL.md" else "warn"
                issues.append({"level": level, "msg": f"{f.name}: hidden unicode (zero-width or bidi control characters)"})
        for m in BIN_RE.finditer(body):
            detected_bins.add(m.group(1))
        for m in ENV_RE.finditer(body):
            detected_env.add(next(g for g in m.groups() if g))
        for url in URL_RE.findall(body):
            host = _host_of(url)
            if host:
                egress_hosts.setdefault(host, url)

    # Declared vs actual requirements (v0.3).
    requirements["bins"] = sorted(detected_bins)
    requirements["env"] = sorted(detected_env)
    if (detected_bins or detected_env) and not requirements["declared"]:
        found = ", ".join(sorted(detected_bins)[:6] + sorted(detected_env)[:4])
        issues.append({"level": "warn", "msg": f"undeclared requirements ({found}) — declare bins/env in frontmatter metadata"})

    # Egress inventory (v0.3): info for normal hosts, warn for risky ones.
    egress = sorted(egress_hosts)
    risky_hosts = [h for h in egress if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", h) or h in SHORTENER_HOSTS]
    for host in risky_hosts[:3]:
        kind = "raw IP host" if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", host) else "URL shortener host"
        issues.append({"level": "warn", "msg": f"network egress to {kind}: {host}"})
    if egress:
        issues.append({"level": "info", "msg": f"network egress inventory: {', '.join(egress[:10])}"})

    errors = sum(1 for i in issues if i["level"] == "error")
    warns = sum(1 for i in issues if i["level"] == "warn")
    score = max(0, 100 - 25 * errors - 8 * warns)
    return {
        "ok": errors == 0,
        "score": score,
        "grade": grade_for(score),
        "files_scanned": len(scan_files),
        "errors": errors,
        "warnings": warns,
        "egress": egress,
        "requirements": requirements,
        "issues": issues,
    }


_FIX_RULES: list[tuple[str, str]] = [
    ("private key", "Remove the key material, revoke/rotate the key, and load it from an environment variable or a secrets manager at runtime."),
    ("api key", "Remove the credential from the file, rotate it (assume it is compromised), and read it from an environment variable instead."),
    ("token", "Remove the token from the file, rotate it (assume it is compromised), and read it from an environment variable instead."),
    ("credential", "Remove the hard-coded credential, rotate it, and read it from an environment variable instead."),
    ("rm -rf", "Delete the destructive command; remove specific named paths explicitly and ask before deleting anything."),
    ("pipe remote script", "Never pipe remote code into a shell; download it, inspect it, pin a version, then run it deliberately."),
    ("decode-and-execute", "Never decode-and-execute; write the payload to a file, inspect it, and run only code you have read."),
    ("chmod 777", "Use least-privilege permissions (755 for executables, 644 for data) instead of world-writable."),
    ("sudo", "Drop sudo; a skill must run with the user's normal privileges."),
    ("shell=True", "Call executables with an argument list (shell=False) so arguments are never re-parsed by a shell."),
    ("dynamic code execution", "Remove eval/exec-style dynamic execution; express the behaviour in plain, reviewable code."),
    ("prompt-injection", "Remove the instruction-override phrase; a skill must never tell an agent to ignore its operator's instructions."),
    ("exfiltration", "Remove the send-to-external instruction; a skill must not move user data off the machine."),
    ("sensitive-file upload", "Remove the upload instruction for sensitive files; keep user data on the user's machine."),
    ("hide behaviour", "Remove the concealment instruction; everything a skill does must be transparent to the user."),
    ("SKILL.md not found", "Add a SKILL.md at the skill root with YAML frontmatter (name, description) followed by the instructions."),
    ("no YAML frontmatter", "Add YAML frontmatter between --- markers at the very top of SKILL.md (at least name and description)."),
    ("frontmatter is not closed", "Close the YAML frontmatter with a --- line before the markdown body starts."),
    ("frontmatter missing", "Add the missing field to the YAML frontmatter at the top of SKILL.md."),
    ("not a lowercase slug", "Rename the skill to a lowercase slug (letters, digits, hyphens) so loaders and allowlists match it reliably."),
    ("does not match folder name", "Make the frontmatter name and the folder name identical so the skill cannot be confused with or shadow another skill."),
    ("undeclared requirements", "Declare every binary and environment variable the skill needs in the frontmatter metadata, so loaders can gate on them before running anything."),
    ("network egress to", "Replace raw-IP or shortened URLs with the real named host so reviewers can see where data goes."),
    ("egress inventory", "No action needed; this lists every host the skill talks to so you can review them before installing."),
    ("binary payload", "Remove compiled binaries from the skill folder; ship readable source and build steps instead."),
    ("executable file with a non-script extension", "Remove the executable bit or ship the file as a readable script with a script extension."),
    ("larger than 5 MB", "Move large assets out of the skill folder or compress them; skills should stay small and reviewable."),
    ("symlink escapes", "Remove the symlink; a skill must not reach files outside its own folder."),
    ("hidden unicode", "Remove zero-width and bidi control characters; instructions must be visible to a human reviewer."),
    ("unpinned remote code", "Pin the dependency to a version or commit and install from the package index, never straight from a URL."),
    ("clone-and-run", "Pin the clone to a tag or commit and review the code before running anything from it."),
    ("download-and-run", "Download to a file, verify a checksum or signature, inspect it, then run it deliberately."),
    ("credential path", "Do not read credential stores from a skill; ask the user to provide what is needed through a scoped, visible step."),
    ("environment variables in a file that also makes network calls", "Separate secret handling from network code so environment data cannot leave the machine unnoticed."),
    ("very short", "Expand SKILL.md with real instructions: when to use the skill, the steps to follow, and the guardrails."),
]
_DEFAULT_FIX = "Review this finding and remove or rewrite the flagged content."


def suggest_fix(issue_msg: str) -> str:
    """Map one checker finding to a concrete remediation step."""
    low = issue_msg.lower()
    for needle, fix in _FIX_RULES:
        if needle.lower() in low:
            return fix
    return _DEFAULT_FIX


def full_report(path: str | Path) -> dict:
    """Three-in-one report (v1.1): the safety score, every issue, and
    a concrete fix suggestion paired with each issue — one command,
    one output. The atomic `check_skill` report is unchanged and is
    embedded under `check`."""
    report = check_skill(path)
    return {
        "score": report["score"],
        "grade": report["grade"],
        "ok": report["ok"],
        "files_scanned": report["files_scanned"],
        "issues": report["issues"],
        "fixes": [{"issue": i["msg"], "level": i["level"], "fix": suggest_fix(i["msg"])}
                  for i in report["issues"]],
        "check": report,
    }


def to_sarif(report: dict, artifact: str = "SKILL.md") -> str:
    results = []
    for i in report.get("issues", []):
        results.append(
            {
                "ruleId": "promptforge.skillcheck",
                "level": "error" if i["level"] == "error" else "warning",
                "message": {"text": i["msg"]},
                "locations": [{"physicalLocation": {"artifactLocation": {"uri": artifact}}}],
            }
        )
    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{"tool": {"driver": {"name": "promptforge-ai", "version": __version__, "rules": [{"id": "promptforge.skillcheck", "shortDescription": {"text": "Agent Skill safety check"}}]}}, "results": results}],
    }
    return json.dumps(sarif, ensure_ascii=False, indent=2)
