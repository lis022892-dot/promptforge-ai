# Contributing

Thanks for helping! Ground rules:

1. **Zero dependencies stays.** Standard library only — if a feature needs a package, it belongs in an optional extra, discussed in an issue first.
2. **Offline first.** Core features must work with no network and no API key.
3. **Tests before merge.** Run `python -m pytest tests/ -q` — all tests must pass. Add tests for new behaviour.
4. **Defensive only.** The skill checker reads and reports; it must never execute, install, or transmit the content it scans.

Good first contributions:

- A new genre pack (keys, style, camera set, music) — see `GENRES` in `src/promptforge/core.py`.
- A new platform preset — see `PLATFORMS` in the same file.
- New secret / risk patterns for the checker, with a test proving the pattern fires and a safe sample proving it does not fire on clean skills.

Style: plain Python 3.10+, type hints where they help, short functions, comments that explain *why*.
