"""Grok (xAI) provider — backward-compatible shim.

The implementation now lives in :mod:`promptforge.providers`, which
generalises the original Grok-only client into a multi-provider layer
(Grok, OpenAI, Claude, Gemini, DeepSeek, OpenRouter, custom endpoints).
This module keeps the v0.3.0 public API (`build_request`,
`chat_completion`, `make_storyboard_with_provider`, `GrokError`, the
module constants) working exactly as before.
"""
from __future__ import annotations

from . import providers as _providers
from .providers import DEFAULT_TIMEOUT, ProviderError

BASE_URL = "https://api.x.ai/v1"
CHAT_COMPLETIONS_URL = f"{BASE_URL}/chat/completions"
DEFAULT_MODEL = _providers.PROVIDERS["grok"].default_model
API_KEY_ENV = "XAI_API_KEY"
MODEL_ENV = "PROMPTFORGE_GROK_MODEL"

GrokError = ProviderError


def get_api_key(environ: dict | None = None) -> str | None:
    return _providers.get_api_key("grok", environ)


def resolve_model(model: str | None = None, environ: dict | None = None) -> str:
    return _providers.resolve_model("grok", model, environ)


def build_request(idea: str, board: dict, model: str, api_key: str) -> tuple[str, dict, dict]:
    return _providers.build_request("grok", idea, board, model, api_key)


def chat_completion(
    idea: str,
    board: dict,
    model: str,
    api_key: str,
    opener=None,
    timeout: float = DEFAULT_TIMEOUT,
) -> str:
    return _providers.call_api("grok", idea, board, model, api_key, opener=opener, timeout=timeout)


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
) -> tuple[dict, list[str]]:
    return _providers.make_storyboard_with_provider(
        idea, total_seconds, shots, platform,
        provider=provider, model=model, opener=opener,
        environ=environ, timeout=timeout,
    )
