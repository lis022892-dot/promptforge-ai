# Examples

Every example follows the same three-part format — **input （原稿） → output （成品） → breakdown （为什么）** — and every output is the **real output of a real run** of the command shown in the file. Nothing is hand-written. A machine-readable index lives in [index.json](index.json).

| File | What it is | Regenerate with |
|---|---|---|
| [storyboard-example.md](storyboard-example.md) | A complete 5-shot storyboard (asset list C01/S01/P01, per-shot 50% action cut points, tail frame) for a rain-soaked swordsman idea, with a breakdown of why the structure works | `promptforge storyboard "a lone swordsman in the rain at night, neon reflections on wet stone" --seconds 25 --shots 5` |
| [cinematic-example.txt](cinematic-example.txt) | A complete five-stage cinematic prompt (IMAX + Panavision anchor, subject + camera imperfections, 50% cut points, style exclusions) with its 16/16 self-check line and a breakdown | `promptforge cinematic "a lone swordsman in the rain at night, neon reflections on wet stone" --genre epic --camera imax --aspect 16:9 --self-check` |
| [preview-example.html](preview-example.html) | The same storyboard rendered as one self-contained HTML preview page — open it in any browser, offline | `promptforge preview "a lone swordsman in the rain at night, neon reflections on wet stone" -o examples/preview-example.html` |
| [fix-prompt-example.md](fix-prompt-example.md) | A naive prompt (`"epic cinematic 4K video of a swordsman…"`, lint **0/16**) rebuilt by `fix-prompt` into a five-stage prompt scoring **16/16**, with the full before/after report and a breakdown | `promptforge fix-prompt "epic cinematic 4K video of a swordsman, stunning, amazing quality"` |
| [storyboard-sample.md](storyboard-sample.md) | The original v0.1 sample, regenerated for v1.1: a healing storyboard for a lamb watching the sunset (Chinese idea, bilingual genre detection) | `promptforge storyboard "一只小羊在海边看日落的治愈日常" --seconds 25 --shots 5` |
| [demo-skill/](demo-skill/) | A deliberately ordinary Agent Skill folder used as the `check-skill` demo input | `promptforge check-skill examples/demo-skill` |
| [qc-example.md](qc-example.md) | Post-generation frame QC: the swordsman board turned into a per-shot snapshot checklist (SNAP-00…SNAP-05), plus scoring observations into a pass/reshoot verdict | `promptforge qc board.json` |
| [subtitles-example.md](subtitles-example.md) | WhisperX word-level JSON ([whisperx-sample.json](whisperx-sample.json)) regrouped into subtitle cues on speaker/sentence/silence breaks | `promptforge subtitles examples/whisperx-sample.json` |
| [auto-example/](auto-example/) | **Auto production packages** (v1.4): one line -> storyboard + per-shot 16/16 prompts + shot cards + edit decisions + audio plan + QC checklist + MANIFEST. The seaside-bicycle idea in both styles — `live/` (photoreal, beauty from light and skin translucency) and `anime/` (cel shading, anime eye highlights) — subset shown (MANIFEST + LEARN + the beauty close-up shot prompt); regenerate the full package with the command | `promptforge auto "a boy rides a bicycle carrying a girl along the sea in Japan"` (add `--style anime` for the anime package) |

New in v0.6.0? Start with the [Cookbook](../docs/COOKBOOK.md) — end-to-end recipes built from these commands, including the half-action cut recipe for stitching long videos.
