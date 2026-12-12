"""Minimal MCP server (stdio, JSON-RPC 2.0) — zero dependencies.

Tools any MCP client (Claude Code, Cursor, Gemini CLI, ...) can call:
`make_storyboard`, `storyboard_srt`, `make_character_sheet`, `check_skill`,
plus (v0.6) `preview_storyboard` and `fix_prompt`, plus (v1.3)
`qc_storyboard`, `make_subtitles`, `make_shot_card` and `share_card`,
plus (v1.6) `direct_voice`, and (v1.6.2) `reference_qc` and `dub_plan`
with the engine license guard on `direct_voice`, plus (v1.9)
`list_cases`, `get_case` and `dry_run_check`, casebook `reference`
injection on the storyboard/auto/shot-card tools, panel-grid
previews, and asset reference-chain checks on `check_assets`.
Earlier tools are unchanged.
Run:  python -m promptforge.mcp_server
"""
from __future__ import annotations

import json
import sys

from . import __version__
from .character import character_to_markdown, make_character_sheet
from .core import make_storyboard, to_markdown
from .exporters import to_srt
from .skillcheck import check_skill


_PROVIDER_ENUM = ["local", "grok", "openai", "claude", "gemini", "deepseek", "openrouter", "custom", "auto"]
_PROVIDER_PROP = {
    "type": "string", "default": "local", "enum": _PROVIDER_ENUM,
    "description": "Enhance via an LLM provider API (grok/openai/claude/gemini/deepseek/openrouter/custom) using that provider's API key from the server environment; auto picks the first key found (priority grok > openai > claude > gemini > deepseek > openrouter > custom). Falls back to local generation without a key.",
}
_MODEL_PROP = {"type": "string", "description": "Model for the chosen provider (default: PROMPTFORGE_<PROVIDER>_MODEL env var, else the provider's built-in default)"}
_REFERENCE_PROP = {"type": "string", "description": "Casebook reference case (id from list_cases, or free text like '参考牛奶浪'): injects that case's camera/lighting/motion technique (v1.9)"}


def _board(args: dict, with_platform: bool = True) -> tuple[dict, list[str]]:
    """Build a storyboard honouring the optional provider arguments."""
    platform = args.get("platform", "short") if with_platform else "short"
    if args.get("provider", "local") != "local":
        from .providers import make_storyboard_with_provider

        return make_storyboard_with_provider(
            args["idea"], args.get("total_seconds", 25), args.get("shots", 5),
            platform, provider=args["provider"], model=args.get("model"),
            reference=args.get("reference"),
        )
    return make_storyboard(args["idea"], args.get("total_seconds", 25), args.get("shots", 5), platform, reference=args.get("reference")), []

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
                "provider": _PROVIDER_PROP,
                "model": _MODEL_PROP,
                "reference": _REFERENCE_PROP,
            },
            "required": ["idea"],
        },
    },
    {
        "name": "storyboard_srt",
        "description": "Generate a storyboard and return its voiceover lines as an SRT subtitle file.",
        "inputSchema": {
            "type": "object",
            "properties": {"idea": {"type": "string"}, "total_seconds": {"type": "integer", "default": 25}, "shots": {"type": "integer", "default": 5}, "provider": _PROVIDER_PROP, "model": _MODEL_PROP, "reference": _REFERENCE_PROP},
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
        "name": "portrait_lock",
        "description": "Build an exhaustively locked portrait JSON prompt for one consistent, ordinary-looking character: every variable an image model could randomize is pinned to one concrete value (degrees/cm/mm/hex/counts), absences locked as 'none' and mirrored into negative_prompt, drift axes counter-steered via critical_constraints, de-slop negatives always present, guidance 4 / steps 28 fixed, post-processing matched to the capture medium. Structure after agentara/skills portrait-clone (MIT). Pass spec_json (nested sections mirroring the schema, plus name/medium/deviations) or just name+medium for locked defaults. Returns the JSON lock plus a de-slop audit (vague values, missing absence locks, boosters, hex-less colors).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "medium": {"type": "string", "default": "phone photo", "description": "Capture medium: phone photo / phone selfie video frame grab / video still / film scan / DSLR still"},
                "spec_json": {"type": "string", "description": "Full spec as a JSON string (sections: subject, face, hair, outfit, pose, scene, lighting, camera, ...; plus deviations: [{label, constraint, default}])"},
                "version": {"type": "integer", "default": 1},
            },
            "required": ["name"],
        },
    },
    {
        "name": "build_ugc_matrix",
        "description": "Build a UGC hook×demo ad matrix: one shared product demo + N hooks, one locked face per hook (1:1 pairing enforced so face-vs-hook attribution stays clean). Each hook is validated (unbelievable claim + 'watch this' bridge, product name absent until the demo, every number achievable, ≤25 words). Emits per-video two-shot boards (talking-head hook with portrait lock + shared demo with that face's cloned narration voice), a budget-guard cost estimate with per-video cost, the 定妆→试样→铺量 gates, and publish-to-inbox human-final-check settings. Inputs are JSON strings: demo_json, hooks_json (list), faces_json (list).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo_json": {"type": "string"},
                "hooks_json": {"type": "string"},
                "faces_json": {"type": "string"},
                "budget_total_usd": {"type": "number", "default": 15.0},
            },
            "required": ["demo_json", "hooks_json", "faces_json"],
        },
    },
    {
        "name": "realism_check",
        "description": "Realism layer (v2.4): detect the real-world process pack for an idea (makeup/cooking/drinks/crafts/instrument/sports/gardening/painting), return its process staging block (preparation, tool loading, contact pattern, gradual build, check-and-adjust, material behaviour), and optionally score a prompt for fake tells — prop contact, gradual build, check loop, material edges, set perfection, light discipline, split panels — with repair sentences.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "idea": {"type": "string"},
                "prompt": {"type": "string", "description": "Optional prompt text to score for fake tells"},
                "style": {"type": "string", "default": "live", "enum": ["live", "anime"]},
                "compact": {"type": "boolean", "default": False},
                "gravity": {"type": ["string", "number"], "description": "Physics vocabulary (v2.5): earth/moon/space or a gravity scale number; adds the quantified physics sentence (rapier parameter model, method only)"},
                "restitution": {"type": "number", "description": "Bounce 0-1 (0.1-0.3 wood/flesh, 0.6-0.8 basketball)"},
                "friction": {"type": "number", "description": "Friction (0.1 ice, 0.5 wood floor, >=1 rubber)"},
                "damping": {"type": "number", "description": "Linear damping (0 vacuum, 0.5 water drag)"},
            },
            "required": ["idea"],
        },
    },
    {
        "name": "check_skill",
        "description": "Validate an Agent Skill folder, scan for secrets / risky patterns, return a 0-100 safety score. Read-only.",
        "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    },
    {
        "name": "preview_storyboard",
        "description": "Generate a storyboard and return it as one self-contained HTML preview page (shot cards with timestamps, prompts, voiceover; inline CSS, no external resources). With grid=6 or 9, returns the print-ready panel grid instead (3x2 / 3x3 pages; each panel: description, camera, lighting, art direction, prompt, review badge).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "idea": {"type": "string"},
                "total_seconds": {"type": "integer", "default": 25},
                "shots": {"type": "integer", "default": 5},
                "platform": {"type": "string", "default": "short", "enum": ["short", "douyin", "tiktok", "youtube", "bilibili", "square"]},
                "provider": _PROVIDER_PROP,
                "model": _MODEL_PROP,
                "reference": _REFERENCE_PROP,
                "grid": {"type": "integer", "enum": [6, 9], "description": "Panel-grid layout: 6 = 3x2 pages, 9 = 3x3 pages (omit for the standard preview page)"},
                "review_json": {"type": "string", "description": "With grid: per-shot review JSON text (dict keyed by shot index, or a list aligned with the shots; entries may carry score/max/findings/missing/beat_role) feeding the review badges"},
            },
            "required": ["idea"],
        },
    },
    {
        "name": "fix_prompt",
        "description": "Rebuild a naive video prompt as a five-stage cinematic prompt (same builder as the cinematic command) and report the lint-prompt score before and after.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string"},
                "genre": {"type": "string", "description": "Genre pack (default: auto-detect from the prompt, else epic)"},
                "duration": {"type": "integer", "default": 10},
                "aspect": {"type": "string", "enum": ["16:9", "9:16"], "description": "Default: 9:16 if the prompt says vertical/9:16, else 16:9"},
                "camera": {"type": "string", "default": "imax", "enum": ["imax", "alexa", "anamorphic", "16mm"]},
            },
            "required": ["prompt"],
        },
    },
    {
        "name": "qc_storyboard",
        "description": "Post-generation frame QC for a storyboard JSON: returns the per-shot snapshot checklist (first/last frame vs SNAP-NN, identity, continuity, guardrails, voiceover), or scores observations_json ({\"shots\": {\"1\": {\"first_frame\": \"pass\"}}}, values may carry a note) into a four-level verdict: ready / post_fix / regenerate_segment / reject.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "board_json": {"type": "string", "description": "Storyboard JSON text (promptforge storyboard --format json output)"},
                "observations_json": {"type": "string", "description": "Optional observations JSON text; values pass/fail/na per check"},
            },
            "required": ["board_json"],
        },
    },
    {
        "name": "make_subtitles",
        "description": "Turn WhisperX / Whisper word-level transcript JSON into regrouped subtitle cues (SRT): breaks on speaker changes, sentence ends and silences, with character/duration/reading-speed limits. Word timings and confidence are preserved in the JSON format.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "transcript_json": {"type": "string", "description": "WhisperX output JSON text (segments with words/score/speaker), or segment-only Whisper JSON"},
                "format": {"type": "string", "default": "srt", "enum": ["srt", "json"]},
                "max_chars": {"type": "integer", "default": 42},
                "max_seconds": {"type": "number", "default": 7.0},
                "speaker_labels": {"type": "boolean", "default": False},
            },
            "required": ["transcript_json"],
        },
    },
    {
        "name": "make_shot_card",
        "description": "Build a compositor shot-card prompt for one shot: character lock, then a named light list (setting, key, point sources, no unnamed fill), then 2-3 imperfection families (light/lens/medium/focus/air), then blocking. Lights come before defects because almost every defect is caused by light. Returns text, or JSON with format=json.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "idea": {"type": "string"},
                "genre": {"type": "string", "default": "epic", "description": "Genre lighting rig (32): healing/comedy/epic/romance/product/education/travel/horror/kids/tech/noir/cyberpunk/documentary/food/sports/dance/history/drama/pets/asmr/beauty/wuxia/fitness/knowledge/mystery/scifi/home/cars/music/nature/workplace/gaming"},
                "character": {"type": "string", "description": "Character description to lock as @C01 (written once, never re-described)"},
                "defects": {"type": "array", "items": {"type": "string", "enum": ["light", "lens", "medium", "focus", "air"]}, "description": "2-3 defect families (default: the genre rig's picks)"},
                "action": {"type": "string", "description": "The one clear action for the blocking section"},
                "dialogue": {"type": "string", "description": "A spoken line for the blocking section"},
                "aspect": {"type": "string", "default": "16:9", "enum": ["16:9", "9:16", "1:1", "2.39:1"]},
                "format": {"type": "string", "default": "text", "enum": ["text", "json"]},
                "reference": _REFERENCE_PROP,
            },
            "required": ["idea"],
        },
    },
    {
        "name": "auto_package",
        "description": "One line in, a complete production package out: storyboard with state/SNAP chains, per-shot prompts lint-checked to 18/18 (five-stage structure + shot-card lights/defects + expression discipline), shot cards, edit decisions (cuts, seams, sound bridges, loudness, grade by genre mood), audio plan, QC checklist, and a MANIFEST with every score and known limit. Returns the MANIFEST plus every shot prompt as text; use the CLI `promptforge auto` to write the package to disk.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "idea": {"type": "string", "description": "One-line idea for the film"},
                "model": {"type": "string", "default": "generic", "enum": ["generic", "seedance", "kling", "veo", "sora"], "description": "Target video model for dialect adaptation + capability card"},
                "seconds": {"type": "integer", "default": 30, "description": "Total film length in seconds"},
                "aspect": {"type": "string", "default": "16:9", "enum": ["16:9", "9:16", "1:1", "2.39:1"]},
                "genre": {"type": "string", "description": "Genre pack (default: auto-detected from the idea)"},
                "style": {"type": "string", "default": "live", "enum": ["live", "anime"], "description": "live: photoreal people; anime: cel shading, clean line art, anime eye highlights"},
                "character": {"type": "string", "description": "Character lock text for @C01 (default: the idea itself)"},
                "prop": {"type": "string", "description": "Signature prop label for @P01; gets a state chain (rest -> pick-up -> put-back)"},
                "prop_fixed": {"type": "boolean", "default": False, "description": "The prop never moves (one state for the whole film)"},
                "force_sequence": {"type": "string", "default": "ground", "enum": ["ground", "wrist", "breath", "hips", "custom"], "description": "Where the character's power starts (wrist=swordsman, hips=dancer)"},
                "force_sequence_text": {"type": "string", "description": "Custom force-sequence sentence (with force_sequence=custom)"},
                "dance_style": {"type": "string", "enum": ["ballet", "classical", "kpop", "latin"], "description": "Dance genre style; choreography in bars of eight, cuts on musical accents"},
                "tempo": {"type": "string", "enum": ["slow", "mid", "fast"], "description": "Dance tempo feel"},
                "reference": _REFERENCE_PROP,
                "dry_run_gate": {"type": "boolean", "default": False, "description": "Run the compilation dry run over the board + compiled prompts; a blocked verdict withholds the shot prompts and returns only the report (v1.9)"},
            },
            "required": ["idea"],
        },
    },
    {
        "name": "continue_storyboard",
        "description": "Continue a film from a previous storyboard (pass the board JSON from make_storyboard or a prior continuation): the next segment inherits the end state verbatim, continues SNAP numbering, keeps the axis/asset locks, the character lock, the light list, the prop state chain, the action signature and (for dance) style/tempo/bar count, and resumes the tail cut action from a new viewpoint with the previous final frame as reference image. Returns the continuation board as markdown plus JSON, with cross-segment contract validation. Omit idea to get three continuation suggestions instead.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "board": {"type": "object", "description": "Previous segment's storyboard JSON"},
                "idea": {"type": "string", "description": "One-line idea for the next segment"},
                "seconds": {"type": "integer", "default": 15},
                "shots": {"type": "integer", "default": 3},
                "time_skip": {"type": "boolean", "default": False, "description": "Time has passed between segments (dissolve entry)"},
            },
            "required": ["board"],
        },
    },
    {
        "name": "direct_voice",
        "description": "Direct one dialogue line for AI video generation: emotion arc, stress word, pauses and pace, a prompt-ready directed voice spec (replaces generic 'young voice' wording that produces flat delivery), a structured voice-design spec (age band, gender presentation, pitch range Hz, accent, emotion arc + per-engine renderings), plus Chatterbox parameters for the local-GPU route. With engine set, also returns a license guard verdict for the intended use (blocked engines warn and name a cleared alternative). Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "line": {"type": "string", "description": "The dialogue line"},
                "beat": {"type": "string", "default": "", "description": "Storyboard beat: Hook/Build/Detail/Turn/Payoff/Callback/Button/Reaction"},
                "speaker": {"type": "string", "default": "", "description": "Speaker profile text, e.g. 'young woman, early twenties, british accent'"},
                "engine": {"type": "string", "enum": ["chatterbox", "qwen3-tts", "cosyvoice3", "dia", "kokoro", "omnivoice", "f5-tts", "chattts", "indextts"], "description": "Target voice engine; adds the license guard verdict"},
                "use": {"type": "string", "default": "commercial", "enum": ["commercial", "personal"], "description": "Intended use for the license guard (commercial = paid orders / monetized channels)"},
            },
            "required": ["line"],
        },
    },
    {
        "name": "reference_qc",
        "description": "Grade a voice-cloning reference WAV before cloning from it: duration, speech seconds, silence ratio, clipped sample count, peak/RMS loudness, noise-floor SNR estimate, DC offset, and the best 3-15 s window (highest speech density), with a ready/fixable/unusable verdict and concrete fixes. Pure-stdlib WAV analysis; speaker count stays a manual check. Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the reference WAV file"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "dub_plan",
        "description": "Plan a dubbing pass over timed, diarized segments: per line, the required pace (words/s and chars/s), pause budget, fit verdict (fits/tight/overfull with a concrete trim), an engine suggestion under the license guard, and the QC gates the take must pass (Whisper word check, mouth-window check, pace and take-score gates). Planning only, no audio processing. Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "segments": {"type": "array", "description": "Timed segments: [{speaker, start_s, end_s, text, target_lang}]", "items": {"type": "object", "properties": {"speaker": {"type": "string"}, "start_s": {"type": "number"}, "end_s": {"type": "number"}, "text": {"type": "string"}, "target_lang": {"type": "string"}}, "required": ["start_s", "end_s", "text"]}},
                "engine": {"type": "string", "enum": ["chatterbox", "qwen3-tts", "cosyvoice3", "dia", "kokoro", "omnivoice", "f5-tts", "chattts", "indextts"], "description": "Force one engine for all lines (default: suggested per line by language/speakers)"},
                "use": {"type": "string", "default": "commercial", "enum": ["commercial", "personal"], "description": "Intended use for the license guard"},
            },
            "required": ["segments"],
        },
    },
    {
        "name": "narrative_check",
        "description": "Run the N1-N5 narrative beat rules over a storyboard: spine completeness (want/need/obstacle/stakes/turn, pairwise distinct), single turn at 40-75% with a McKee value flip, dead-shot + opening/final mirror check, hook gate (mid-action open, open loop closed by a payoff, first micro-reward <=3s), causality & payoff discipline (therefore+but >=60%, orphan setups, unearned payoffs, obstacle by 25%, reward gaps <=6s). Returns a 0-100 score across four dimensions, findings with severities, metrics, and the stranger-retell sentence. Error findings block delivery. Boards without a narrative block return a no_narrative verdict with guidance. Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "board_json": {"type": "string", "description": "Storyboard JSON text (promptforge storyboard --format json output)"},
                "board": {"type": "object", "description": "Storyboard JSON object (alternative to board_json)"},
            },
        },
    },
    {
        "name": "share_card",
        "description": "Generate a storyboard and return it as a 1200x630 share-card HTML page (poster layout: title, stats, proportional shot timeline, longest-shot spotlight; one self-contained file, screenshot it and post it).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "idea": {"type": "string"},
                "total_seconds": {"type": "integer", "default": 25},
                "shots": {"type": "integer", "default": 5},
                "platform": {"type": "string", "default": "short", "enum": ["short", "douyin", "tiktok", "youtube", "bilibili", "square"]},
                "provider": _PROVIDER_PROP,
                "model": _MODEL_PROP,
                "reference": _REFERENCE_PROP,
            },
            "required": ["idea"],
        },
    },
    {
        "name": "estimate_budget",
        "description": "Estimate a storyboard's generation cost with the budget guard: per-shot line items on a named backend (registry planning prices), a 1.3x retry buffer for rejected takes, a low-high range, the first-two-shots sample cost, and a guard verdict against the project cap and single-action approval threshold. Use before shooting so cost surprises surface at planning time. Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "board_json": {"type": "string", "description": "Storyboard JSON text"},
                "board": {"type": "object", "description": "Storyboard JSON object (alternative to board_json)"},
                "backend": {"type": "string", "default": "generic-video", "description": "Video backend name from list_backends"},
                "attempts": {"type": "number", "default": 1.3, "description": "Attempts per shot including rejected takes"},
                "images_per_shot": {"type": "number", "default": 1.0},
                "total_usd": {"type": "number", "default": 10.0, "description": "Project budget cap in USD"},
                "threshold_usd": {"type": "number", "default": 0.5, "description": "Single-action approval threshold in USD"},
                "mode": {"type": "string", "default": "cap", "enum": ["observe", "warn", "cap"]},
            },
        },
    },
    {
        "name": "list_backends",
        "description": "List the backend registry: video/image/TTS/music/stock/render backends with capabilities, dialect bindings, planning cost models and license notes. Prices are planning defaults with a stated basis, overridable per project. Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": ["video", "image", "tts", "music", "stock", "render"]},
            },
        },
    },
    {
        "name": "pipeline_info",
        "description": "List the declarative production pipeline presets (ai-short-film, stock-documentary, clip-factory, podcast-clips, localize-dub, ugc-matrix), or with a name return one preset plus its validation report (stage artifact chain, backend names, gates, review focus, success criteria). Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Preset name; omit to list all"},
            },
        },
    },
    {
        "name": "check_assets",
        "description": "Validate an asset license ledger: every stock/licensed/public-domain asset must carry provider, license and (for stock) original URL; generated assets must name their provider/model terms. Returns validation issues plus a summary with the publishable verdict. With board_json/board, also checks the storyboard's asset reference chain (v1.9): unregistered @ID mentions and missing references are errors, registered-but-unreferenced assets are warnings. Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ledger_json": {"type": "string", "description": "Asset ledger JSON text"},
                "ledger": {"type": "object", "description": "Asset ledger JSON object (alternative to ledger_json)"},
                "board_json": {"type": "string", "description": "Storyboard JSON text; adds the asset reference-chain check (validate_refs) to the result"},
                "board": {"type": "object", "description": "Storyboard JSON object (alternative to board_json)"},
            },
        },
    },
    {
        "name": "list_cases",
        "description": "List the casebook technique library (v1.9): structured lessons from real productions (camera/lighting/composition/motion/guardrails/post + evidence), injectable via the reference argument of make_storyboard / auto_package / make_shot_card. Returns JSON summaries {id, title, genres, tags}.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "genre": {"type": "string", "description": "Only cases tagged with this genre key"},
            },
        },
    },
    {
        "name": "get_case",
        "description": "Return one casebook case in full (technique dimensions, evidence verdict + metrics, applies_when/avoid_when). Accepts an exact case id or free text resolving to one (e.g. '参考牛奶浪'). Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "case_id": {"type": "string", "description": "Case id from list_cases, or free text naming one"},
            },
            "required": ["case_id"],
        },
    },
    {
        "name": "dry_run_check",
        "description": "Compilation dry run (v1.9): run every validator over a storyboard (and optionally its compiled prompts) and return one verdict — dialect limits, 18-item lint, static-word ban, continuity contracts, N1-N5 narrative, required fields, asset ledger, orphan subtitles. Any error-level finding means ok=false: do not generate. Strict lint (below 18/18 is an error) defaults on when prompts are supplied and advisory for board-only checks, because storyboard visual_prompts are drafts. Returns JSON {ok, findings, scores, summary, formatted}.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "board_json": {"type": "string", "description": "Storyboard JSON text"},
                "board": {"type": "object", "description": "Storyboard JSON object (alternative to board_json)"},
                "prompts": {"type": "array", "items": {"type": "string"}, "description": "Compiled per-shot prompt texts aligned with the shots (linted instead of the board's draft visual_prompts)"},
                "target": {"type": "string", "default": "none", "enum": ["none", "seedance", "kling", "veo", "sora", "muse"], "description": "Model dialect to validate against"},
                "strict": {"type": "boolean", "description": "Strict lint: below 18/18 is an error (default: true with prompts, false board-only)"},
                "ledger_json": {"type": "string", "description": "Optional asset license ledger JSON text to include in the check"},
            },
        },
    },
    {
        "name": "route_genre",
        "description": "Goal-first genre routing over the six Muse schools (v2.0, from a 205-prompt empirical study): give a creator goal （起号练手/带货/分成/接单/连载） and optionally a monetization path; returns ranked schools with our genres, prompt-length budget bands, reference dependence, mechanism, monetization and red lines. Also reminds of the Muse ceiling (720p/24fps/~10s). Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "goal": {"type": "string", "description": "Creator goal: 起号练手, 带货, 分成, 接单 or 连载 (aliases accepted)"},
                "monetization": {"type": "string", "description": "Optional money path that re-ranks routes (e.g. 分成, 带货, 会员订阅）"},
            },
            "required": ["goal"],
        },
    },
    {
        "name": "camera_moves",
        "description": "Camera-move library (v2.0): 29 structured moves with headings, speeds, prompt sentences and cautions, plus lighting/emotion/composition taxonomies. Give genre (and optionally emotion) for move suggestions, or moves (list of move names) to seam-check motion continuity: consecutive headings over 30 degrees warn, reversals need an occlusion/whip bridge. Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "genre": {"type": "string", "description": "Genre key for move suggestions (e.g. wuxia, product, romance)"},
                "emotion": {"type": "string", "description": "Optional emotion tag (tension, loneliness, longing, awe, calm, grief, excitement, mystery, intimacy, triumph, dread, joy)"},
                "moves": {"type": "array", "items": {"type": "string"}, "description": "Move names in shot order to seam-check (aliases like dolly-in accepted)"},
                "category": {"type": "string", "description": "Optional category filter: basic, orbit_follow, impact_transition, focus_pov"},
            },
        },
    },
    {
        "name": "motion_spec",
        "description": "Motion design system (v2.1, quantified timing after LottieFiles' motion-design skill, MIT): four personalities (playful/premium/corporate/energetic — duration band, signature easing, overshoot range), easing and spring tables, emotion-to-motion map, and a Disney-quantified lint (linear-spatial ban, stagger ≤500 ms, overshoot budgets, secondary 30–50% at 50–100 ms, anticipation, follow-through, 1/3 rule, exit ratio 0.65–0.75). Query with personality/easing/emotion/genre, lint a spec dict, or apply a personality to a storyboard board. Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "personality": {"type": "string", "description": "playful / premium / corporate / energetic"},
                "easing": {"type": "string", "description": "Easing name (e.g. md3-standard, gentle-float, remotion-standard)"},
                "emotion": {"type": "string", "description": "joy / calm / urgency / sadness / surprise / elegance / playfulness"},
                "genre": {"type": "string", "description": "Storyboard genre: returns its default personality"},
                "spec": {"type": "object", "description": "Motion spec dict to lint against the quantified budgets"},
                "board": {"type": "object", "description": "Storyboard board to apply a personality to (per-shot motion spec + quantified prompt sentence)"},
                "spring": {"type": "object", "description": "Spring spec (v2.5): {stiffness,damping,mass} or {duration_ms,bounce} or a spring name — returns analytic settle frames (Motion parameter model, MIT)"},
                "stagger": {"type": "object", "description": "Stagger spec (v2.5): {each_ms, count, from: start|center|end|grid, delay_children_ms, when, distances} — returns per-item delays"},
                "fps": {"type": "number", "description": "Frame rate for spring settle estimates (default 24)"},
            },
        },
    },
    {
        "name": "camera_spec",
        "description": "Parametric camera specs (v2.5, three.js parameter model MIT): focal<->vertical-FOV bands (24/35/50/85mm, filmGauge=35), orbit/tilt, dolly (camera moves, perspective changes) vs zoom (focal changes, perspective stays), inertia damping 0.05. Build a spec from focal_mm/orbit_deg/tilt_deg/dolly/zoom/pan/damping, or lint a spec/shot dict (push-undeclared, tilt-pole near ±90°, focal-fov-mismatch). No arguments returns the focal band table. Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "focal_mm": {"type": "number", "description": "Focal length mm (24/35/50/85 standard bands)"},
                "orbit_deg": {"type": "number", "description": "Orbit (azimuth) travel in degrees"},
                "tilt_deg": {"type": "number", "description": "Tilt from level in degrees (+ down); |tilt| >= 80 warns (pole flip)"},
                "dolly": {"type": "object", "description": "{from_m, to_m} camera distances — physical move", "properties": {"from_m": {"type": "number"}, "to_m": {"type": "number"}}},
                "zoom": {"type": "object", "description": "{from_x, to_x} zoom factors — focal change (declare dolly OR zoom)", "properties": {"from_x": {"type": "number"}, "to_x": {"type": "number"}}},
                "pan": {"type": "string", "description": "Pan phrase, e.g. 'left to right'"},
                "damping": {"type": "boolean", "description": "Inertia damping settle (factor 0.05)"},
                "spec": {"type": "object", "description": "Camera/shot spec dict to lint instead of building"},
            },
        },
    },
    {
        "name": "lottie_export",
        "description": "Export a motion spec to Lottie JSON (v2.5, Lottie format MIT): composition header, null/shape layers, ks keyframes (p/s/r/o) with bezier easing handles, rect/ellipse primitives; springs sampled every 2-3 frames. Pass spec {fps,width,height,duration_frames,layers:[{name,type,shape,keyframes,easing}]} or personality for a demo document; pass lottie (an existing document) to validate it. Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object", "description": "Motion spec to export (see description)"},
                "personality": {"type": "string", "description": "Demo personality when spec is omitted: playful/premium/corporate/energetic"},
                "lottie": {"type": "object", "description": "Existing Lottie document to validate instead"},
            },
        },
    },
    {
        "name": "shot_spec",
        "description": "Single-shot spec (v2.6): cut one continuous shot into a second-by-second timeline (0.3-0.6s segments, each with timecodes, frame content and perception order), a physical camera trajectory (path verbs, roll/pitch travel, motion blur, near/far parallax; templates selfie_whip_arc / push_orbit / dolly_reveal / whip_pan_settle / orbit_rise, auto-selected from the idea), a BPM beat map (beat timestamps, turn points aligned to the nearest beat), element-derived negatives (window_frame, camera_roll, close_fabric, mirror, phone_selfie, water, text_surface, hands_closeup; generic negatives kept at the tail), and light-zone transitions. Returns the paste-ready prompt text plus the spec JSON and self-check findings.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "idea": {"type": "string", "description": "The one-line idea for the single shot"},
                "seconds": {"type": "number", "description": "Shot duration in seconds (default 8)"},
                "bpm": {"type": "number", "description": "Music tempo for the beat map (default: assumed 120 BPM grid)"},
                "trajectory": {"type": "string", "description": "Trajectory template name (default: auto-selected)"},
                "elements": {"type": "array", "items": {"type": "string"}, "description": "Shot elements for negative derivation (default: detected from the idea)"},
            },
            "required": ["idea"],
        },
    },
    {
        "name": "resume_plan",
        "description": "Read a segment checkpoint state file and return per-segment status plus the resume plan: which segments to run (unfinished or checksum-stale), which are blocked after exhausting attempts, and the next segment. Done means the artifact exists and its SHA-256 still matches. Returns JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "state_path": {"type": "string", "description": "Path to the checkpoint state JSON"},
            },
            "required": ["state_path"],
        },
    },
]


def handle(req: dict) -> dict | None:
    method, rid = req.get("method"), req.get("id")
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "promptforge-ai", "version": __version__}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        name = req["params"]["name"]
        args = req["params"].get("arguments", {})
        if name == "make_storyboard":
            board, notices = _board(args)
            text = to_markdown(board)
            if notices:
                text += "\n" + "\n".join(f"> {n}" for n in notices) + "\n"
        elif name == "storyboard_srt":
            board, _notices = _board(args, with_platform=False)
            text = to_srt(board)
        elif name == "make_character_sheet":
            text = character_to_markdown(make_character_sheet(args["name"], args["appearance"], args["outfit"], args.get("palette", "warm pastel"), args.get("personality", "gentle and curious")))
        elif name == "portrait_lock":
            from .character import (portrait_deslop_check, portrait_lock,
                                    portrait_lock_summary, portrait_lock_to_json)
            spec = json.loads(args["spec_json"]) if args.get("spec_json") else {}
            spec.setdefault("name", args["name"])
            spec.setdefault("medium", args.get("medium", "phone photo"))
            lock = portrait_lock(spec, version=int(args.get("version", 1)))
            text = (portrait_lock_to_json(lock) + "\n\n"
                    + portrait_lock_summary(lock) + "\n"
                    + json.dumps(portrait_deslop_check(lock), ensure_ascii=False, indent=2))
        elif name == "build_ugc_matrix":
            from .pipelines import build_ugc_matrix, ugc_matrix_to_markdown
            matrix = build_ugc_matrix(
                json.loads(args["demo_json"]), json.loads(args["hooks_json"]),
                json.loads(args["faces_json"]),
                budget_total_usd=float(args.get("budget_total_usd", 15.0)))
            text = (ugc_matrix_to_markdown(matrix) + "\n\n```json\n"
                    + json.dumps(matrix, ensure_ascii=False, indent=2) + "\n```")
        elif name == "realism_check":
            from .realism import (physics_spec, process_chain,
                                  realism_block, realism_repairs,
                                  realism_score)
            chain = process_chain(args["idea"])
            physics = None
            if args.get("gravity") is not None:
                physics = physics_spec(
                    args["gravity"],
                    float(args.get("restitution", 0.2)),
                    float(args.get("friction", 0.5)),
                    float(args.get("damping", 0.1)))
            out = {"pack": chain["pack"],
                   "block": realism_block(args["idea"],
                                          args.get("style", "live"),
                                          compact=bool(args.get("compact")),
                                          physics=physics)}
            if physics is not None:
                out["physics"] = physics
            if args.get("prompt"):
                report = realism_score(args["prompt"], args["idea"])
                report["repairs"] = realism_repairs(report["misses"])
                out["score"] = report
            text = json.dumps(out, ensure_ascii=False, indent=2)
        elif name == "camera_spec":
            from .cameramoves import (build_camera_spec,
                                      camera_spec_text,
                                      camera_table_text, lint_camera)
            if isinstance(args.get("spec"), dict):
                findings = lint_camera(args["spec"])
                text = json.dumps({"findings": findings,
                                   "ok": not findings},
                                  ensure_ascii=False, indent=2)
            elif args.get("focal_mm") is not None:
                spec = build_camera_spec(
                    focal_mm=float(args["focal_mm"]),
                    orbit_deg=float(args.get("orbit_deg", 0)),
                    tilt_deg=float(args.get("tilt_deg", 0)),
                    dolly=args.get("dolly"), zoom=args.get("zoom"),
                    pan=args.get("pan"),
                    damping=bool(args.get("damping")))
                text = json.dumps(
                    {"spec": spec, "text": camera_spec_text(spec),
                     "findings": lint_camera(spec)},
                    ensure_ascii=False, indent=2)
            else:
                text = camera_table_text()
        elif name == "shot_spec":
            from .shotspec import (format_shot_spec, shot_spec,
                                   validate_shot_spec)
            spec = shot_spec(
                args["idea"], float(args.get("seconds", 8)),
                camera_path=args.get("trajectory"),
                bpm=(float(args["bpm"]) if args.get("bpm")
                     else None),
                elements=args.get("elements"))
            text = (format_shot_spec(spec) + "\n\n```json\n"
                    + json.dumps(
                        {"spec": spec,
                         "findings": validate_shot_spec(spec)},
                        ensure_ascii=False, indent=2) + "\n```")
        elif name == "lottie_export":
            from .lottie import build_lottie, demo_lottie, validate_lottie
            if isinstance(args.get("lottie"), dict):
                findings = validate_lottie(args["lottie"])
                text = json.dumps(
                    {"findings": findings,
                     "ok": not [f for f in findings
                                if f["level"] == "error"]},
                    ensure_ascii=False, indent=2)
            elif isinstance(args.get("spec"), dict):
                text = json.dumps(build_lottie(args["spec"]),
                                  ensure_ascii=False, indent=2)
            else:
                text = json.dumps(
                    demo_lottie(args.get("personality", "playful")),
                    ensure_ascii=False, indent=2)
        elif name == "check_skill":
            text = json.dumps(check_skill(args["path"]), ensure_ascii=False, indent=2)
        elif name == "preview_storyboard":
            from .preview import board_to_html

            board, notices = _board(args)
            if args.get("grid") is not None:
                from .preview import board_to_grid_html

                review = (json.loads(args["review_json"])
                          if args.get("review_json") else None)
                text = board_to_grid_html(board, grid=int(args["grid"]),
                                          review=review)
            else:
                text = board_to_html(board)
            if notices:
                text = "<!-- " + " | ".join(notices) + " -->\n" + text
        elif name == "fix_prompt":
            from .fixprompt import fix_prompt, format_fix_report

            text = format_fix_report(fix_prompt(
                args["prompt"], genre=args.get("genre"),
                duration=args.get("duration", 10), aspect=args.get("aspect"),
                camera=args.get("camera", "imax"),
            ))
        elif name == "qc_storyboard":
            from .qc import build_qc_checklist, evaluate_qc, format_qc

            board = json.loads(args["board_json"])
            if args.get("observations_json"):
                text = format_qc(evaluate_qc(board, json.loads(args["observations_json"])))
            else:
                text = format_qc(build_qc_checklist(board))
        elif name == "make_subtitles":
            from .transcript import (cues_to_dict, cues_to_srt,
                                     parse_transcript_json, regroup_cues)

            transcript = parse_transcript_json(args["transcript_json"])
            cues = regroup_cues(transcript.words,
                                max_chars=args.get("max_chars", 42),
                                max_seconds=args.get("max_seconds", 7.0))
            if args.get("format", "srt") == "json":
                text = json.dumps(cues_to_dict(cues, transcript),
                                  ensure_ascii=False, indent=2)
            else:
                text = cues_to_srt(cues, speaker_labels=bool(args.get("speaker_labels")))
        elif name == "make_shot_card":
            from .shotcard import build_shot_card, shot_card_to_json, shot_card_to_text

            card = build_shot_card(
                args["idea"], genre=args.get("genre", "epic"),
                character=args.get("character"), defects=args.get("defects"),
                action=args.get("action"), dialogue=args.get("dialogue"),
                aspect=args.get("aspect", "16:9"),
                reference=args.get("reference"),
            )
            text = shot_card_to_json(card) if args.get("format", "text") == "json" else shot_card_to_text(card)
        elif name == "continue_storyboard":
            from .core import continuation_suggestions, make_continuation
            prev = args["board"]
            if not args.get("idea"):
                text = "Continuation suggestions:\n" + "\n".join(
                    f"- {s}" for s in continuation_suggestions(prev))
            else:
                board = make_continuation(prev, args["idea"],
                                          total_seconds=args.get("seconds", 15),
                                          shots=args.get("shots", 3),
                                          time_skip=bool(args.get("time_skip", False)))
                text = to_markdown(board) + "\n\n```json\n" + json.dumps(
                    board, ensure_ascii=False, indent=2) + "\n```\n"
        elif name == "direct_voice":
            from .voice import direct_line, voice_spec
            d = direct_line(args["line"], beat=args.get("beat", ""),
                            speaker=args.get("speaker", ""),
                            engine=args.get("engine"),
                            use=args.get("use", "commercial"))
            from .voice import engine_markup
            text = json.dumps({**d, "spec": voice_spec(d, args.get("speaker", "")),
                               "engine_markup": engine_markup(d, args.get("speaker", ""))},
                              ensure_ascii=False, indent=2)
        elif name == "reference_qc":
            from .voice import reference_qc
            text = json.dumps(reference_qc(args["path"]),
                              ensure_ascii=False, indent=2)
        elif name == "dub_plan":
            from .voice import dub_plan
            text = json.dumps(dub_plan(args["segments"],
                                       engine=args.get("engine"),
                                       use=args.get("use", "commercial")),
                              ensure_ascii=False, indent=2)
        elif name == "auto_package":
            from .auto import build_auto_package

            result = build_auto_package(
                args["idea"], model=args.get("model", "generic"),
                seconds=args.get("seconds", 30),
                aspect=args.get("aspect", "16:9"),
                genre=args.get("genre"),
                style=args.get("style", "live"), write=False,
                character=args.get("character"),
                prop=args.get("prop"),
                prop_fixed=bool(args.get("prop_fixed", False)),
                force_sequence=args.get("force_sequence", "ground"),
                force_sequence_text=args.get("force_sequence_text", ""),
                dance_style=args.get("dance_style"),
                tempo=args.get("tempo"),
                reference=args.get("reference"),
                dry_run_gate=bool(args.get("dry_run_gate", False)))
            parts = [result["summary"], "", result["files"]["MANIFEST.md"]]
            for rel in sorted(result["files"]):
                if rel.startswith("shots/"):
                    parts += [f"\n--- {rel} ---\n", result["files"][rel]]
            text = "\n".join(parts)
        elif name == "narrative_check":
            from .narrative import narrative_check

            board = args.get("board") or json.loads(args["board_json"])
            text = json.dumps(narrative_check(board),
                              ensure_ascii=False, indent=2)
        elif name == "share_card":
            from .sharecard import share_card_html

            board, notices = _board(args)
            text = share_card_html(board)
            if notices:
                text = "<!-- " + " | ".join(notices) + " -->\n" + text
        elif name == "estimate_budget":
            from .budget import BudgetGuard

            guard = BudgetGuard(
                total_usd=float(args.get("total_usd", 10.0)),
                single_action_approval_usd=float(
                    args.get("threshold_usd", 0.50)),
                mode=args.get("mode", "cap"))
            board = args.get("board") or json.loads(args["board_json"])
            plan = guard.estimate_from_board(
                board, backend=args.get("backend", "generic-video"),
                attempts=float(args.get("attempts", 1.3)),
                images_per_shot=float(args.get("images_per_shot", 1.0)))
            text = json.dumps(plan, ensure_ascii=False, indent=2)
        elif name == "list_backends":
            from .backends import backend_to_dict, list_backends

            text = json.dumps(
                [backend_to_dict(b) for b in list_backends(args.get("kind"))],
                ensure_ascii=False, indent=2)
        elif name == "pipeline_info":
            from .pipelines import (list_pipelines, load_pipeline,
                                    validate_pipeline)

            if args.get("name"):
                pipeline = load_pipeline(args["name"])
                text = json.dumps(
                    {"pipeline": pipeline,
                     "validation": validate_pipeline(pipeline)},
                    ensure_ascii=False, indent=2)
            else:
                text = json.dumps({"pipelines": list_pipelines()},
                                  ensure_ascii=False, indent=2)
        elif name == "check_assets":
            from .assets import summarize_assets, validate_assets, validate_refs

            out: dict = {}
            ledger = args.get("ledger") or (
                json.loads(args["ledger_json"]) if args.get("ledger_json") else None)
            if ledger is not None:
                out["validation"] = validate_assets(ledger)
                out["summary"] = summarize_assets(ledger)
            board = args.get("board") or (
                json.loads(args["board_json"]) if args.get("board_json") else None)
            if board is not None:
                out["refs"] = validate_refs(board)
            if not out:
                raise ValueError(
                    "check_assets needs a ledger (ledger_json/ledger) "
                    "and/or a board (board_json/board)")
            text = json.dumps(out, ensure_ascii=False, indent=2)
        elif name == "list_cases":
            from .casebook import list_cases

            text = json.dumps({"cases": list_cases(genre=args.get("genre"))},
                              ensure_ascii=False, indent=2)
        elif name == "get_case":
            from .casebook import load_case, resolve_reference

            try:
                case = load_case(args["case_id"])
            except KeyError:
                case = resolve_reference(args["case_id"])
                if case is None:
                    raise ValueError(
                        f"unknown case: {args['case_id']!r} "
                        "(see list_cases)")
            text = json.dumps(case, ensure_ascii=False, indent=2)
        elif name == "dry_run_check":
            from .dryrun import dry_run, format_dry_run

            board = args.get("board") or (
                json.loads(args["board_json"]) if args.get("board_json") else None)
            prompts = args.get("prompts")
            strict = args.get("strict")
            if strict is None:
                strict = bool(prompts)
            ledger = (json.loads(args["ledger_json"])
                      if args.get("ledger_json") else None)
            report = dry_run(board, prompts=prompts,
                             target=args.get("target", "none"),
                             strict_lint=bool(strict), ledger=ledger)
            text = json.dumps({**report, "formatted": format_dry_run(report)},
                              ensure_ascii=False, indent=2)
        elif name == "route_genre":
            from .schools import route_genre

            text = json.dumps(
                route_genre(args.get("goal", ""),
                            monetization=args.get("monetization")),
                ensure_ascii=False, indent=2)
        elif name == "camera_moves":
            from .cameramoves import (COMPOSITIONS, EMOTIONS, LIGHTING,
                                      list_moves, seam_warnings,
                                      suggest_moves)

            payload: dict = {}
            if args.get("moves"):
                payload["seam_warnings"] = seam_warnings(list(args["moves"]))
            if args.get("genre"):
                payload["suggestions"] = suggest_moves(
                    args["genre"], args.get("emotion"), limit=5)
            if args.get("category") or not payload:
                payload["moves"] = list_moves(args.get("category"),
                                              args.get("genre"))
            payload["taxonomies"] = {
                "lighting": sorted(LIGHTING),
                "emotions": sorted(EMOTIONS),
                "compositions": sorted(COMPOSITIONS),
            }
            text = json.dumps(payload, ensure_ascii=False, indent=2)
        elif name == "motion_spec":
            from .motion import (apply_personality, easing,
                                 emotion_motion, lint_motion,
                                 list_personalities, personality,
                                 personality_for_genre, shot_motion_spec)

            payload = {}
            if args.get("board") is not None:
                updated = apply_personality(
                    args["board"], args.get("personality"))
                payload["board"] = updated
                payload["motion_personality"] = updated.get(
                    "motion_personality")
            if args.get("spec") is not None:
                payload["findings"] = lint_motion(args["spec"])
            if args.get("spring") is not None:
                from .motion import spring_settle_frames
                fps = float(args.get("fps", 24))
                payload["spring"] = {
                    "settle_frames": spring_settle_frames(
                        args["spring"], fps),
                    "fps": fps}
            if args.get("stagger") is not None:
                from .motion import stagger_spec as _stagger
                st = args["stagger"]
                payload["stagger"] = _stagger(
                    float(st.get("each_ms", 60)),
                    int(st.get("count", 1)),
                    str(st.get("from", "start")),
                    float(st.get("delay_children_ms", 0)),
                    st.get("when") or "withChildren",
                    st.get("distances"))
            if args.get("personality"):
                payload["personality"] = personality(args["personality"])
                payload["shot_spec"] = shot_motion_spec(
                    args["personality"], args.get("beat", ""))
            if args.get("easing"):
                payload["easing"] = easing(args["easing"])
            if args.get("emotion"):
                payload["emotion_motion"] = emotion_motion(args["emotion"])
            if args.get("genre"):
                payload["genre_personality"] = personality(
                    personality_for_genre(args["genre"]))
            if not payload:
                payload["personalities"] = list_personalities()
            text = json.dumps(payload, ensure_ascii=False, indent=2,
                              default=list)
        elif name == "resume_plan":
            from .checkpoint import CheckpointState

            state = CheckpointState(path=args["state_path"])
            text = json.dumps(
                {"status": state.status(), "resume": state.resume_plan()},
                ensure_ascii=False, indent=2)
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
