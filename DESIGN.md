# PromptForge Preview — Design Tokens

Single source of truth for the storyboard preview page (`src/promptforge/preview.py`).
Rules distilled from ten high-star design-skill repositories (Hallmark, Taste,
UI/UX Pro Max, jakubkrehel/skills, diagram-design, Archify, Stitch — see
`promptforge-research/gaoshan-design-skills-round.md`).

## Tokens (all literal colors live in `:root` only)

- Paper: `--paper` oklch(0.16 0.012 260) · `--paper-2` oklch(0.20 0.012 260) · `--paper-3` oklch(0.235 0.012 260)
- Ink: `--ink` oklch(0.93 0.008 260) · `--ink-2` oklch(0.79 0.012 260) · `--ink-3` oklch(0.69 0.014 260)
- Accent (only one): `--accent` oklch(0.75 0.13 250)
- Code: `--code-bg` oklch(0.125 0.01 260) · `--code-ink` oklch(0.88 0.05 250) · `--neg-ink` oklch(0.83 0.09 20)
- Surfaces: white ring 0.08 (hover 0.13), hairline rule 0.10
- Semantic tags (metadata only, screen share < 3%): main 200°, transition 160°, effect 305°, dialogue 80°, external neutral
- Spacing scale: 4 / 8 / 12 / 16 / 24 / 32 / 48 / 64 — no off-scale lengths
- Type scale: 28 / 20 / 17 / 15 / 13; labels sentence-case, never letter-spaced uppercase

## Rules

- Every text/background pair >= 4.5:1; body text >= 7:1 (measured, not eyeballed).
- Concentric radii: outer = inner + padding (card 20, padding 16, code 4).
- Group spacing >= 2x item spacing; sections separated by hairlines, never nested cards.
- No whole-card lift on hover (ring brightens only); no `transition: all`.
- Code blocks: `user-select: all` (click selects the whole prompt, zero scripts).
- Inline styles carry data-driven values only (`--seg`, `flex`).
- Equal-width data cards are a documented exception to the "no identical card grid"
  rule: span tiers + semantic color break the monotony; the cards carry real data.
