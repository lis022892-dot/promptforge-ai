"""Multi-provider LLM enhancement for PromptForge storyboards.

PromptForge stays local-first and zero-dependency: every provider client
here talks plain HTTPS with nothing but the Python standard library
(`urllib`). The local generator always produces the storyboard skeleton
(beats, camera moves, timestamps, platform presets); a provider only
rewrites each shot's visual prompt, English voiceover line and the music
direction. Structure never changes.

Supported providers (wire formats verified against each vendor's
official docs):

- ``grok``       — xAI, OpenAI-compatible. Base ``https://api.x.ai/v1``,
  ``POST /chat/completions``, ``Authorization: Bearer $XAI_API_KEY``,
  default model ``grok-4.7`` (docs.x.ai).
- ``openai``     — OpenAI, ``POST https://api.openai.com/v1/chat/completions``,
  ``Authorization: Bearer $OPENAI_API_KEY``, default model
  ``gpt-6.2-astra`` (the model used in the official OpenAI API reference
  example for this endpoint, developers.openai.com).
- ``claude``     — Anthropic Messages API (NOT OpenAI-shaped):
  ``POST https://api.anthropic.com/v1/messages`` with headers
  ``x-api-key: $ANTHROPIC_API_KEY`` and ``anthropic-version: 2023-06-01``,
  top-level ``system`` field and a required ``max_tokens``; the reply text
  lives in ``content[]`` blocks. Default model ``claude-opus-5-5`` (the
  model Anthropic's official models overview recommends starting with,
  platform.claude.com).
- ``gemini``     — Google Gemini API (NOT OpenAI-shaped):
  ``POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent``
  with header ``x-goog-api-key`` (``$GEMINI_API_KEY``, falling back to
  ``$GOOGLE_API_KEY``), body ``contents[].parts[].text`` plus
  ``systemInstruction``; the reply text lives in
  ``candidates[0].content.parts[].text``. Default model
  ``gemini-4-carbon`` (ai.google.dev model list).
- ``deepseek``   — DeepSeek, OpenAI-compatible. Base
  ``https://api.deepseek.com``, ``POST /chat/completions``,
  ``Authorization: Bearer $DEEPSEEK_API_KEY``, default model
  ``deepseek-chat`` (platform.deepseek.com API docs).
- ``openrouter`` — OpenRouter, OpenAI-compatible. Base
  ``https://openrouter.ai/api/v1``, ``POST /chat/completions``,
  ``Authorization: Bearer $OPENROUTER_API_KEY``, default model
  ``openai/gpt-4o`` (openrouter.ai docs example; override it — OpenRouter
  hosts many models behind the same endpoint).
- ``custom``     — any OpenAI-compatible endpoint you point at with
  ``PROMPTFORGE_CUSTOM_BASE_URL`` (+ ``PROMPTFORGE_CUSTOM_API_KEY`` if the
  endpoint needs one, and a model via ``--model`` or
  ``PROMPTFORGE_CUSTOM_MODEL`` — custom endpoints have no built-in
  default model).

Model overrides: ``--model`` wins, then ``PROMPTFORGE_<PROVIDER>_MODEL``
(e.g. ``PROMPTFORGE_GROK_MODEL``, ``PROMPTFORGE_OPENAI_MODEL``), then the
provider default above.

``provider="auto"`` picks the first provider that has credentials in the
environment, in this fixed priority order:

    grok -> openai -> claude -> gemini -> deepseek -> openrouter -> custom

(``custom`` counts as available when ``PROMPTFORGE_CUSTOM_BASE_URL`` and a
model are set.) If none is available, ``auto`` is plain local generation.

Key safety (hard rule): API keys are read *only* from environment
variables. They are never hard-coded, never written to a file, and never
included in any notice, log line or error message — server error details
are even scrubbed for the key before they can reach a notice.

Fallback contract: with any provider, if no key is set, or the API call
fails for any reason (HTTP error, network error, unusable reply), the
caller gets the plain local offline storyboard back plus a human-readable
notice explaining that the fallback happened (and why).
"""
from __future__ import annotations

import copy
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field

DEFAULT_TIMEOUT = 30  # seconds
ANTHROPIC_VERSION = "2023-06-01"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class ProviderError(Exception):
    """A provider API failure, described without ever leaking the API key."""


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    display: str
    wire_format: str  # "openai" | "anthropic" | "gemini"
    base_url: str  # for wire_format="gemini" this is the API root; model goes in the path
    api_key_envs: tuple[str, ...]
    default_model: str  # "" means: no built-in default (custom)
    key_url: str  # where to get a key (docs / README)
    extra_headers: dict = field(default_factory=dict)


PROVIDERS: dict[str, ProviderSpec] = {
    "grok": ProviderSpec(
        name="grok", display="Grok", wire_format="openai",
        base_url="https://api.x.ai/v1",
        api_key_envs=("XAI_API_KEY",), default_model="grok-4.7",
        key_url="https://console.x.ai",
    ),
    "openai": ProviderSpec(
        name="openai", display="OpenAI", wire_format="openai",
        base_url="https://api.openai.com/v1",
        api_key_envs=("OPENAI_API_KEY",), default_model="gpt-6.2-astra",
        key_url="https://platform.openai.com/api-keys",
    ),
    "claude": ProviderSpec(
        name="claude", display="Claude", wire_format="anthropic",
        base_url="https://api.anthropic.com/v1",
        api_key_envs=("ANTHROPIC_API_KEY",), default_model="claude-opus-5-5",
        key_url="https://console.anthropic.com/settings/keys",
    ),
    "gemini": ProviderSpec(
        name="gemini", display="Gemini", wire_format="gemini",
        base_url=GEMINI_BASE_URL,
        api_key_envs=("GEMINI_API_KEY", "GOOGLE_API_KEY"),
        default_model="gemini-4-carbon",
        key_url="https://aistudio.google.com/apikey",
    ),
    "deepseek": ProviderSpec(
        name="deepseek", display="DeepSeek", wire_format="openai",
        base_url="https://api.deepseek.com",
        api_key_envs=("DEEPSEEK_API_KEY",), default_model="deepseek-chat",
        key_url="https://platform.deepseek.com/api_keys",
    ),
    "openrouter": ProviderSpec(
        name="openrouter", display="OpenRouter", wire_format="openai",
        base_url="https://openrouter.ai/api/v1",
        api_key_envs=("OPENROUTER_API_KEY",), default_model="openai/gpt-4o",
        key_url="https://openrouter.ai/keys",
        extra_headers={"X-Title": "PromptForge AI"},
    ),
    "custom": ProviderSpec(
        name="custom", display="Custom endpoint", wire_format="openai",
        base_url="",  # from PROMPTFORGE_CUSTOM_BASE_URL
        api_key_envs=("PROMPTFORGE_CUSTOM_API_KEY",), default_model="",
        key_url="(your own OpenAI-compatible endpoint)",
    ),
}

# Fixed priority for provider="auto" — first provider with credentials wins.
AUTO_ORDER = ["grok", "openai", "claude", "gemini", "deepseek", "openrouter", "custom"]

ALIASES = {"anthropic": "claude", "xai": "grok", "google": "gemini"}

CUSTOM_BASE_URL_ENV = "PROMPTFORGE_CUSTOM_BASE_URL"


def _env(environ: dict | None) -> dict:
    return os.environ if environ is None else environ


def normalize_provider(provider: str) -> str:
    name = (provider or "local").strip().lower()
    return ALIASES.get(name, name)


def model_env_name(provider: str) -> str:
    return f"PROMPTFORGE_{provider.upper()}_MODEL"


def get_api_key(provider: str, environ: dict | None = None) -> str | None:
    """First non-empty key among the provider's env vars, else None."""
    env = _env(environ)
    spec = PROVIDERS[provider]
    for var in spec.api_key_envs:
        key = env.get(var, "").strip()
        if key:
            return key
    return None


def get_base_url(provider: str, environ: dict | None = None) -> str | None:
    env = _env(environ)
    if provider == "custom":
        base = env.get(CUSTOM_BASE_URL_ENV, "").strip().rstrip("/")
        return base or None
    return PROVIDERS[provider].base_url


def resolve_model(provider: str, model: str | None = None, environ: dict | None = None) -> str:
    if model:
        return model
    env = _env(environ)
    override = env.get(model_env_name(provider), "").strip()
    if override:
        return override
    return PROVIDERS[provider].default_model


def has_credentials(provider: str, environ: dict | None = None) -> bool:
    """True when `auto` may pick this provider from the environment."""
    env = _env(environ)
    if provider == "custom":
        return bool(get_base_url("custom", env)) and bool(resolve_model("custom", None, env))
    return get_api_key(provider, env) is not None


def resolve_provider(provider: str, environ: dict | None = None) -> str | None:
    """Resolve "auto" to a concrete provider name (None = stay local)."""
    name = normalize_provider(provider)
    if name != "auto":
        return name
    env = _env(environ)
    for candidate in AUTO_ORDER:
        if has_credentials(candidate, env):
            return candidate
    return None


def _prompt_parts(idea: str, board: dict) -> tuple[str, str]:
    """The shared (system, user) prompt: local skeleton in, JSON rewrite out."""
    shots_brief = [
        {"index": s["index"], "beat": s["beat"], "camera": s["camera"]}
        for s in board["shots"]
    ]
    system = (
        "You are an expert AI-video storyboard writer. You receive a locally "
        "generated storyboard skeleton and rewrite each shot's visual prompt "
        "and English voiceover line so they are vivid, specific and ready to "
        "paste into an AI video generator. Keep the same shot count, order, "
        "beats and camera moves. Keep character design consistent across "
        "shots. Reply with a JSON object only, no markdown fences."
    )
    user = json.dumps(
        {
            "idea": idea,
            "genre": board["genre"],
            "platform": board["platform"],
            "aspect_ratio": board["aspect_ratio"],
            "shots": shots_brief,
            "required_output": {
                "music_direction": "one line describing the music",
                "shots": [
                    {
                        "index": "same index as input",
                        "visual_prompt": "one detailed visual prompt",
                        "voiceover_en": "one short English voiceover line",
                    }
                ],
            },
        },
        ensure_ascii=False,
    )
    return system, user


def build_request(
    provider: str,
    idea: str,
    board: dict,
    model: str,
    api_key: str | None,
    environ: dict | None = None,
) -> tuple[str, dict, dict]:
    """Build (url, headers, payload) for a provider call.

    Pure function — no network — so tests can assert the exact request
    that *would* be sent for a given idea / board / model / key.
    """
    name = normalize_provider(provider)
    spec = PROVIDERS[name]
    system, user = _prompt_parts(idea, board)
    if spec.wire_format == "anthropic":
        headers = {
            "x-api-key": api_key or "",
            "anthropic-version": ANTHROPIC_VERSION,
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": 4096,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        return f"{spec.base_url}/messages", headers, payload
    if spec.wire_format == "gemini":
        headers = {
            "x-goog-api-key": api_key or "",
            "Content-Type": "application/json",
        }
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": 0.7,
                "responseMimeType": "application/json",
            },
        }
        return f"{spec.base_url}/models/{model}:generateContent", headers, payload
    # OpenAI-compatible wire format (grok, openai, deepseek, openrouter, custom)
    base = get_base_url(name, environ)
    headers = {"Content-Type": "application/json", **spec.extra_headers}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "response_format": {"type": "json_object"},
    }
    if name != "openai":
        # Current OpenAI flagship models reject a custom temperature;
        # the other OpenAI-compatible providers accept it.
        payload["temperature"] = 0.7
    return f"{base}/chat/completions", headers, payload


def _default_opener(url: str, headers: dict, body: bytes, timeout: float) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:  # server answered with an error status
        return exc.code, exc.read()


def _scrub(text: str, api_key: str | None) -> str:
    """Guarantee the key can never ride along inside an error message."""
    if api_key:
        return text.replace(api_key, "[redacted]")
    return text


def _error_detail(raw: bytes) -> str:
    """Best-effort short error message from any provider's error body."""
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        return ""
    if not isinstance(data, dict):
        return ""
    err = data.get("error", "")
    if isinstance(err, dict):
        return str(err.get("message", "") or "")
    if isinstance(err, str):
        return err
    return str(data.get("message", "") or "")


def _parse_content(provider: str, raw: bytes) -> str:
    """Extract the reply text from a provider's success response body."""
    spec = PROVIDERS[provider]
    try:
        data = json.loads(raw.decode("utf-8"))
        if spec.wire_format == "anthropic":
            parts = [
                block["text"]
                for block in data["content"]
                if isinstance(block, dict) and block.get("type") == "text"
                and isinstance(block.get("text"), str)
            ]
            if not parts:
                raise KeyError("content")
            return "".join(parts)
        if spec.wire_format == "gemini":
            parts = data["candidates"][0]["content"]["parts"]
            texts = [p["text"] for p in parts if isinstance(p, dict) and isinstance(p.get("text"), str)]
            if not texts:
                raise KeyError("parts")
            return "".join(texts)
        return data["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ProviderError(f"{spec.display} API returned an unreadable response") from exc


def call_api(
    provider: str,
    idea: str,
    board: dict,
    model: str,
    api_key: str | None,
    opener=None,
    timeout: float = DEFAULT_TIMEOUT,
    environ: dict | None = None,
) -> str:
    """Call the provider's API; return the reply text.

    ``opener(url, headers, body_bytes, timeout) -> (status, body_bytes)``
    is injectable so tests can mock the network without a real key.
    Raises :class:`ProviderError` on transport or API failure.
    """
    name = normalize_provider(provider)
    spec = PROVIDERS[name]
    url, headers, payload = build_request(name, idea, board, model, api_key, environ=environ)
    body = json.dumps(payload).encode("utf-8")
    send = opener or _default_opener
    try:
        status, raw = send(url, headers, body, timeout)
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise ProviderError(f"network error: {exc.__class__.__name__}") from exc
    if status != 200:
        detail = _scrub(_error_detail(raw), api_key)
        suffix = f": {detail[:200]}" if detail else ""
        raise ProviderError(f"{spec.display} API returned HTTP {status}{suffix}")
    return _parse_content(name, raw)


def _merge_enhancement(board: dict, content: str, display: str) -> dict:
    """Merge a provider's JSON reply into a copy of the local board."""
    try:
        data = json.loads(content)
    except ValueError as exc:
        raise ProviderError(f"{display} reply was not valid JSON") from exc
    if not isinstance(data, dict) or not isinstance(data.get("shots"), list):
        raise ProviderError(f"{display} reply did not contain a shots list")
    enhanced = copy.deepcopy(board)
    by_index = {s["index"]: s for s in enhanced["shots"]}
    applied = 0
    for item in data["shots"]:
        if not isinstance(item, dict):
            continue
        shot = by_index.get(item.get("index"))
        if shot is None:
            continue
        if isinstance(item.get("visual_prompt"), str) and item["visual_prompt"].strip():
            shot["visual_prompt"] = item["visual_prompt"].strip()
            applied += 1
        if isinstance(item.get("voiceover_en"), str) and item["voiceover_en"].strip():
            shot["voiceover_en"] = item["voiceover_en"].strip()
    if applied == 0:
        raise ProviderError(f"{display} reply contained no usable shot prompts")
    if isinstance(data.get("music_direction"), str) and data["music_direction"].strip():
        enhanced["music_direction"] = data["music_direction"].strip()
    return enhanced


def make_storyboard_with_provider(
    idea: str,
    total_seconds: int = 25,
    shots: int = 5,
    platform: str = "short",
    provider: str = "local",
    model: str | None = None,
    opener=None,
    environ: dict | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    assets: list[dict] | None = None,
    reference=None,
) -> tuple[dict, list[str]]:
    """Generate a storyboard, optionally enhanced by an LLM provider.

    Returns ``(board, notices)``. ``provider="local"`` (default) is exactly
    the offline behaviour and ``notices`` is empty. Any other provider
    enhances the local board when credentials are available; otherwise
    (no key, API error, unusable reply) the local board is returned
    together with a notice saying so. ``provider="auto"`` resolves via
    :func:`resolve_provider` (see module docstring for the priority).
    """
    from .core import make_storyboard

    board = make_storyboard(idea, total_seconds, shots, platform,
                            assets=assets, reference=reference)
    requested = normalize_provider(provider)
    if requested == "local":
        return board, []
    name = resolve_provider(requested, environ)
    if name is None:  # auto, but nothing configured
        board["provider"] = "auto"
        board["enhanced"] = False
        notice = (
            "auto provider requested but no provider API key is set "
            f"(checked {', '.join(PROVIDERS[p].api_key_envs[0] for p in AUTO_ORDER)}); "
            "fell back to local offline generation."
        )
        return board, [notice]
    if name not in PROVIDERS:
        valid = ", ".join(["local", *AUTO_ORDER, "auto"])
        raise ValueError(f"unknown provider {provider!r}; expected one of: {valid}")
    spec = PROVIDERS[name]
    chosen_model = resolve_model(name, model, environ)
    board["provider"] = name
    board["model"] = chosen_model
    board["enhanced"] = False
    if name == "grok":
        board["grok_enhanced"] = False  # backward-compatible alias field
    if name == "custom" and get_base_url("custom", environ) is None:
        notice = (
            f"Custom provider requested but {CUSTOM_BASE_URL_ENV} is not set; "
            "fell back to local offline generation. "
            f"Set {CUSTOM_BASE_URL_ENV} to the base URL of an OpenAI-compatible endpoint."
        )
        return board, [notice]
    if name == "custom" and not chosen_model:
        notice = (
            "Custom provider requested but no model is set; "
            "fell back to local offline generation. "
            f"Pass --model or set {model_env_name('custom')} for your custom endpoint."
        )
        return board, [notice]
    api_key = get_api_key(name, environ)
    if api_key is None and name != "custom":
        key_vars = " or ".join(spec.api_key_envs)
        notice = (
            f"{spec.display} provider requested but {key_vars} is not set; "
            "fell back to local offline generation. "
            f"Set {spec.api_key_envs[0]} to enhance storyboards with {chosen_model}."
        )
        return board, [notice]
    try:
        content = call_api(name, idea, board, chosen_model, api_key, opener=opener, timeout=timeout, environ=environ)
        enhanced = _merge_enhancement(board, content, spec.display)
    except ProviderError as exc:
        notice = f"{spec.display} enhancement failed ({exc}); fell back to local offline generation."
        return board, [notice]
    enhanced["provider"] = name
    enhanced["model"] = chosen_model
    enhanced["enhanced"] = True
    if name == "grok":
        enhanced["grok_enhanced"] = True
    notice = f"Storyboard enhanced by {spec.display} ({chosen_model})."
    return enhanced, [notice]
