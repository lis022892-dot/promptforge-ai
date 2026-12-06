"""Validate an Agent Skill folder and scan it for risky patterns.

Agent Skills (a SKILL.md + scripts) are the hottest extension format of
2026 — and the easiest place to hide a secret leak or a destructive
command. This checker is defensive only: it reads, it never executes.

v0.2: more secret / risk patterns, a 0–100 safety score with a grade,
and SARIF output for GitHub code scanning.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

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


def grade_for(score: int) -> str:
    return "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 else "D" if score >= 40 else "F"


def check_skill(path: str | Path) -> dict:
    root = Path(path)
    issues: list[dict] = []
    if not root.exists():
        return {"ok": False, "score": 0, "grade": "F", "files_scanned": 0, "issues": [{"level": "error", "msg": f"path not found: {root}"}]}
    skill_md = root / "SKILL.md" if root.is_dir() else root
    if skill_md.name != "SKILL.md" or not skill_md.is_file():
        issues.append({"level": "error", "msg": "SKILL.md not found"})
        text = ""
    else:
        text = skill_md.read_text(encoding="utf-8", errors="ignore")
        if not text.startswith("---"):
            issues.append({"level": "error", "msg": "SKILL.md has no YAML frontmatter (--- ... ---)"})
        for field in ("name:", "description:"):
            if field not in text[:2000]:
                issues.append({"level": "warn", "msg": f"frontmatter missing '{field}'"})
        if len(text) < 200:
            issues.append({"level": "warn", "msg": "SKILL.md is very short (<200 chars) — likely incomplete"})
    scan_files = [p for p in (root.rglob("*") if root.is_dir() else [root]) if p.is_file() and p.suffix in SCAN_SUFFIXES]
    for f in scan_files[:200]:
        body = f.read_text(encoding="utf-8", errors="ignore")
        for pat, label in SECRET_PATTERNS:
            if re.search(pat, body):
                issues.append({"level": "error", "msg": f"{f.name}: {label}"})
        for pat, label in RISKY_PATTERNS:
            if re.search(pat, body):
                issues.append({"level": "warn", "msg": f"{f.name}: {label}"})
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
    ("frontmatter missing", "Add the missing field to the YAML frontmatter at the top of SKILL.md."),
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
