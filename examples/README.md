# Examples

Every file here is the **real output of a real run** of the CLI below — nothing is hand-written. Regenerate any of them with the command shown.

| File | What it is | Regenerate with |
|---|---|---|
| [storyboard-example.md](storyboard-example.md) | A complete 5-shot storyboard (beats, timestamps, camera, per-shot prompts, voiceover) for a rain-soaked swordsman idea | `promptforge storyboard "a lone swordsman in the rain at night, neon reflections on wet stone" --seconds 25 --shots 5` |
| [cinematic-example.txt](cinematic-example.txt) | A complete five-stage cinematic prompt (IMAX + Panavision anchor, imperfections, per-second beats) with its 10/10 self-check line | `promptforge cinematic "a lone swordsman in the rain at night, neon reflections on wet stone" --genre epic --camera imax --aspect 16:9 --self-check` |
| [preview-example.html](preview-example.html) | The same storyboard rendered as one self-contained HTML preview page — open it in any browser, offline | `promptforge preview "a lone swordsman in the rain at night, neon reflections on wet stone" -o examples/preview-example.html` |
| [fix-prompt-example.md](fix-prompt-example.md) | A naive prompt (`"epic cinematic 4K video of a swordsman…"`, lint **0/10**) rebuilt by `fix-prompt` into a five-stage prompt scoring **10/10**, with the full before/after report | `promptforge fix-prompt "epic cinematic 4K video of a swordsman, stunning, amazing quality"` |
| [storyboard-sample.md](storyboard-sample.md) | The original v0.1 sample: a healing storyboard for a lamb watching the sunset (Chinese idea, bilingual genre detection) | `promptforge storyboard "一只小羊在海边看日落的治愈日常" --seconds 25 --shots 5` |
| [demo-skill/](demo-skill/) | A deliberately ordinary Agent Skill folder used as the `check-skill` demo input | `promptforge check-skill examples/demo-skill` |

New in v0.6.0? Start with the [Cookbook](../docs/COOKBOOK.md) — eight end-to-end recipes built from these commands.
