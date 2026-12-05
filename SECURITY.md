# Security Policy

## What this project is

PromptForge AI is **defensive and creative tooling**:

- It generates video prompts, character sheets and subtitles locally.
- Its skill checker **reads** Agent Skill folders and reports risky patterns.
  It never executes a skill, never installs anything, and never sends data anywhere.

## Reporting a problem

If the checker misses a dangerous pattern, or a pattern false-positives on a
legitimate skill, open an issue with a minimal sample (redact any real secrets
first — use fake values that still match the shape).

If you find a vulnerability in PromptForge itself, please open a private
security advisory on GitHub instead of a public issue.

## Out of scope

Requests to add scraping, account automation, engagement manipulation,
voice/face cloning, or bypasses of any platform's rules will be closed.
That is a design decision, not an oversight.
