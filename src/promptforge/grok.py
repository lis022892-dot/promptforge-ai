"""Optional Grok (xAI) provider — enhance a local storyboard with a Grok model.

PromptForge stays local-first and zero-dependency: this module talks to the
xAI API with nothing but the Python standard library (`urllib`). The xAI API
is OpenAI-compatible (docs.x.ai):

- Base URL: ``https://api.x.ai/v1``  (chat endpoint: ``/chat/completions``)
- Auth: ``Authorization: Bearer $XAI_API_KEY``
- Default model: ``grok-4.7`` — the flagship Grok model in the official
  xAI docs / quickstart at the time of writing. Override it with
  ``--model`` or the ``PROMPTFORGE_GROK_MODEL`` environment variable.

The API key is read *only* from the ``XAI_API_KEY`` environment variable.
It is never hard-coded, never written to a file and never included in any
notice, log line or return value.

Fallback contract: if no key is set, or the API call fails for any reason,
the caller gets the plain local offline storyboard back plus a human
readable notice explaining that the fallback happened (and why).
"""
from __future__ import annotations

import copy
import json
import os
import urllib.error
import urllib.request

BASE_URL = "https://api.x.ai/v1"
CHAT_COMPLETIONS_URL = f"{BASE_URL}/chat/completions"
DEFAULT_MODEL = "grok-4.7"
API_KEY_ENV = "XAI_API_KEY"
MODEL_ENV = "PROMPTFORGE_GROK_MODEL"
DEFAULT_TIMEOUT = 30  # seconds


class GrokError(Exception):
    """A Grok API failure, described without ever leaking the API key."""


def get_api_key(environ: dict | None = None) -> str | None:
    env = os.environ if environ is None else environ
    key = env.get(API_KEY_ENV, "").strip()
    return key or None


def resolve_model(model: str | None = None, environ: dict | None = None) -> str:
    if model:
        return model
    env = os.environ if environ is None else environ
    return env.get(MODEL_ENV, "").strip() or DEFAULT_MODEL


def build_request(idea: str, board: dict, model: str, api_key: str) -> tuple[str, dict, dict]:
    """Build (url, headers, payload) for the chat-completions call.

    Pure function — no network — so tests can assert the exact request
    that *would* be sent for a given idea / board / model / key.
    """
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
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.7,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    return CHAT_COMPLETIONS_URL, headers, payload


def _default_opener(url: str, headers: dict, body: bytes, timeout: float) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:  # server answered with an error status
        return exc.code, exc.read()


def chat_completion(
    idea: str,
    board: dict,
    model: str,
    api_key: str,
    opener=None,
    timeout: float = DEFAULT_TIMEOUT,
) -> str:
    """Call the xAI chat-completions endpoint; return the message content.

    ``opener(url, headers, body_bytes, timeout) -> (status, body_bytes)``
    is injectable so tests can mock the network without a real key.
    Raises :class:`GrokError` on transport or API failure.
    """
    url, headers, payload = build_request(idea, board, model, api_key)
    body = json.dumps(payload).encode("utf-8")
    send = opener or _default_opener
    try:
        status, raw = send(url, headers, body, timeout)
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise GrokError(f"network error: {exc.__class__.__name__}") from exc
    if status != 200:
        detail = ""
        try:
            detail = json.loads(raw.decode("utf-8", "replace")).get("error", "")
            if isinstance(detail, dict):
                detail = detail.get("message", "")
        except (ValueError, AttributeError):
            detail = ""
        suffix = f": {str(detail)[:200]}" if detail else ""
        raise GrokError(f"xAI API returned HTTP {status}{suffix}")
    try:
        data = json.loads(raw.decode("utf-8"))
        return data["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise GrokError("xAI API returned an unreadable response") from exc


def _merge_enhancement(board: dict, content: str) -> dict:
    """Merge Grok's JSON reply into a copy of the local board."""
    try:
        data = json.loads(content)
    except ValueError as exc:
        raise GrokError("Grok reply was not valid JSON") from exc
    if not isinstance(data, dict) or not isinstance(data.get("shots"), list):
        raise GrokError("Grok reply did not contain a shots list")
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
        raise GrokError("Grok reply contained no usable shot prompts")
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
) -> tuple[dict, list[str]]:
    """Generate a storyboard, optionally enhanced by Grok.

    Returns ``(board, notices)``. With ``provider="local"`` this is exactly
    the existing offline behaviour and ``notices`` is empty. With
    ``provider="grok"`` the board is enhanced by the xAI API when a key is
    available; otherwise (no key, API error, unusable reply) the local
    board is returned together with a notice saying so.
    """
    from .core import make_storyboard

    board = make_storyboard(idea, total_seconds, shots, platform)
    if provider == "local":
        return board, []
    if provider != "grok":
        raise ValueError("provider must be 'local' or 'grok'")
    chosen_model = resolve_model(model, environ)
    board["provider"] = "grok"
    board["model"] = chosen_model
    board["grok_enhanced"] = False
    api_key = get_api_key(environ)
    if api_key is None:
        notice = (
            f"Grok provider requested but {API_KEY_ENV} is not set; "
            "fell back to local offline generation. "
            f"Set {API_KEY_ENV} to enhance storyboards with {chosen_model}."
        )
        return board, [notice]
    try:
        content = chat_completion(idea, board, chosen_model, api_key, opener=opener, timeout=timeout)
        enhanced = _merge_enhancement(board, content)
    except GrokError as exc:
        notice = f"Grok enhancement failed ({exc}); fell back to local offline generation."
        return board, [notice]
    enhanced["provider"] = "grok"
    enhanced["model"] = chosen_model
    enhanced["grok_enhanced"] = True
    notice = f"Storyboard enhanced by Grok ({chosen_model}) via the xAI API."
    return enhanced, [notice]
