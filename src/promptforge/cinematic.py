"""Cinematic 5-stage prompt builder.

Implements the five-stage structure used by top AI-short-film creators
(core theme -> character & scene -> atmosphere & quality -> camera rules ->
per-second storyboard), with real camera/lens anchoring, deliberate
imperfections, an empty ending, production-audio rule and anti-garble
guardrails. Plus a 10-item self-check (`lint_prompt`) that scores any
video prompt against the same rules.

Everything is local and deterministic: no network, no API key.
"""
from __future__ import annotations

import re

CAMERAS: dict[str, str] = {
    "imax": "simulated IMAX film camera + Panavision C-series lens (35mm focal, f/4 aperture)",
    "alexa": "simulated ARRI Alexa 65 + Cooke S7 lens (40mm focal, f/2.8 aperture)",
    "anamorphic": "simulated Panavision anamorphic lens (50mm focal, f/2.8 aperture), gentle horizontal flare",
    "16mm": "simulated Bolex 16mm film camera (25mm focal, f/2.8 aperture), coarse organic grain",
}

# genre -> (core-theme tags, imperfection bank, mid-action beat, empty ending)
GENRE_PACKS: dict[str, tuple[str, str, str, str]] = {
    "healing": ("quiet healing slice-of-life | soft morning light | gentle realism",
                "a chipped ceramic mug, a slightly wrinkled shirt, dust motes drifting in the light",
                "the character breathes out slowly and smiles at something small and ordinary",
                "just the character sitting in the quiet light, the kettle clicking off in another room"),
    "comedy": ("dry physical comedy | everyday setting | deadpan realism",
               "a squeaky shoe, a crooked name tag, one balloon losing air in the corner",
               "the character commits fully to the bit with a completely straight face",
               "just the character frozen mid-pose, staring at the camera, saying nothing"),
    "epic": ("gritty epic realism | battle-worn world | mythic scale",
            "mud on the boots, a torn cloak hem, scratches and old scars on the skin",
            "the character pushes forward against wind and debris, fabric snapping",
            "just the figure standing small against the vast landscape, cloak settling"),
    "romance": ("tender romantic realism | golden hour | unspoken feelings",
                "a coffee gone cold between them, a loose thread on a sleeve, nervous hands",
                "their hands almost touch over the table, then hesitate a second too long",
                "just the two of them in the fading light, the untouched coffee steaming less and less"),
    "product": ("premium product film | tactile macro detail | honest materials",
                "fine scratches on the metal, a fingerprint smudge wiped away, real dust in the light",
                "a hand turns the product slowly so the light rakes across its surface",
                "just the product resting in the light, the hand gone, workshop sounds fading"),
    "education": ("clear explainer realism | bright workspace | trustworthy tone",
                  "a notebook full of crossings-out, a pen running dry mid-word, sticky notes slightly curled",
                  "the character points at the one line that matters and underlines it twice",
                  "just the finished page on the desk, the character already reaching for the next problem"),
    "travel": ("wanderlust realism | lived-in places | golden travel light",
               "a scuffed backpack strap, a map folded wrong too many times, sunburn on one shoulder",
               "the character steps out of the shade into the open square and looks up",
               "just the empty square and the character's shadow walking out of frame"),
    "horror": ("found-footage dread | imperfect night vision | things barely seen",
               "a flickering tube light, water damage on the ceiling, a door that never fully closes",
               "the camera holder stops breathing as something shifts at the edge of the light",
               "just the empty corridor and the light still flickering, nothing jumps out"),
    "kids": ("warm family realism | playful everyday magic | soft colors",
             "a grass stain on one knee, a drawing taped crookedly to the fridge, mismatched socks",
             "the child character shows the discovery to the camera with both hands and total seriousness",
             "just the drawing on the fridge, swaying a little in the kitchen draft"),
    "tech": ("near-future tech realism | clean lab light | human first",
             "cable ties slightly loose, a monitor bezel smudged, coffee ring on the desk edge",
             "the character's hand hovers over the control, then commits and presses",
             "just the screen's glow on the empty chair after the character walks away"),
}
DEFAULT_PACK = GENRE_PACKS["epic"]


def _beats(duration: int, pack: tuple[str, str, str, str], idea: str) -> list[str]:
    _, flaws, mid, ending = pack
    a = max(1, round(duration * 0.3))
    b = max(a + 1, round(duration * 0.7))
    return [
        f"0-{a}s: {idea} — establish the scene and the character in one clear image; "
        f"small true details visible: {flaws}.",
        f"{a}-{b}s: {mid}; the physical world reacts (fabric, water, dust, light) in believable ways.",
        f"{b}-{duration}s: the action resolves and settles. Ending: no dialogue, "
        f"no explosion, no light burst — {ending}.",
    ]


def build_cinematic_prompt(idea: str, genre: str = "epic", duration: int = 10,
                           aspect: str = "16:9", camera: str = "imax",
                           character: str | None = None) -> str:
    pack = GENRE_PACKS.get(genre, DEFAULT_PACK)
    tags, flaws, _, _ = pack
    who = character or "the character described in the idea, with natural skin texture, visible pores, and lived-in clothing"
    lines = [
        f"{'Widescreen 16:9' if aspect == '16:9' else 'Vertical 9:16'} cinematic.",
        f"Core theme: {tags}.",
        f"Character & scene: {who}. Imperfections kept, not airbrushed: {flaws}. "
        "The environment is specific and physical — surfaces, weather and light behave realistically.",
        f"Atmosphere & quality: {CAMERAS.get(camera, CAMERAS['imax'])}. "
        "Low-saturation cinematic grade, fine film grain, motivated practical lighting.",
        "Camera rules: one single continuous shot, handheld — extremely subtle, "
        "breath-like camera float throughout; one slow move only, no fast pans.",
        "Storyboard:",
        *[f"  {beat}" for beat in _beats(duration, pack, idea)],
        "Audio: production audio only — the real sounds of the scene. No score, no dialogue unless scripted.",
        "Guardrails: original characters only, no logos, no readable text anywhere "
        "(signs and screens stay blurred shapes of color).",
    ]
    return "\n".join(lines)


_CHECKS: list[tuple[str, re.Pattern]] = [
    ("real camera body named", re.compile(r"IMAX|Alexa|Bolex|RED |Panavision camera|film camera", re.I)),
    ("lens named", re.compile(r"Panavision|Cooke|Zeiss|Leica|anamorphic lens", re.I)),
    ("focal length + aperture", re.compile(r"\d+\s*mm.*f/\d", re.I)),
    ("imperfections described", re.compile(r"scar|worn|torn|scratch|mud|stain|blemish|pores|chipped|fingerprint", re.I)),
    ("per-second / per-shot beats", re.compile(r"\d+\s*[-–]\s*\d+\s*s\b|shot \d", re.I)),
    ("camera movement rule", re.compile(r"handheld|locked-off|dolly|breath-like|single continuous shot", re.I)),
    ("empty / quiet ending", re.compile(r"no dialogue|no explosion|just the|ending:", re.I)),
    ("audio rule", re.compile(r"production audio|no score|sound only", re.I)),
    ("no-readable-text guardrail", re.compile(r"no readable text|no logos|blurred.*text|no text", re.I)),
    ("aspect ratio declared", re.compile(r"16:9|9:16|widescreen|vertical", re.I)),
]


def lint_prompt(text: str) -> dict:
    passed = [name for name, pat in _CHECKS if pat.search(text)]
    missing = [name for name, pat in _CHECKS if not pat.search(text)]
    return {"score": len(passed), "max": len(_CHECKS),
            "passed": passed, "missing": missing}
