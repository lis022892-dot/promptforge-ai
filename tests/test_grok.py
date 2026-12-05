"""Grok (xAI) provider tests — network is mocked, no real key, no internet."""
import json
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.core import make_storyboard
from promptforge.grok import (
    BASE_URL,
    DEFAULT_MODEL,
    build_request,
    chat_completion,
    get_api_key,
    make_storyboard_with_provider,
    resolve_model,
)

FAKE_KEY = "xai-test-key-not-real"
ENV = {"XAI_API_KEY": FAKE_KEY}


def _board():
    return make_storyboard("a funny cat chef", total_seconds=25, shots=2)


def _grok_reply(visual="GROK-ENHANCED: a cat chef flips a pancake in neon light"):
    content = json.dumps({
        "music_direction": "grok-chosen playful score",
        "shots": [
            {"index": 1, "visual_prompt": visual, "voiceover_en": "Meet the tiniest chef in town."},
            {"index": 2, "visual_prompt": "GROK-ENHANCED shot two", "voiceover_en": "And he is just getting started."},
        ],
    })
    return json.dumps({"choices": [{"message": {"content": content}}]}).encode("utf-8")


def test_build_request_uses_official_endpoint_model_and_env_key():
    url, headers, payload = build_request("a funny cat chef", _board(), "grok-4.7", FAKE_KEY)
    assert BASE_URL == "https://api.x.ai/v1"
    assert url == "https://api.x.ai/v1/chat/completions"
    assert headers["Authorization"] == f"Bearer {FAKE_KEY}"
    assert headers["Content-Type"] == "application/json"
    assert payload["model"] == "grok-4.7"
    assert payload["messages"][0]["role"] == "system"
    assert "a funny cat chef" in payload["messages"][1]["content"]


def test_key_and_model_resolution():
    assert get_api_key(ENV) == FAKE_KEY
    assert get_api_key({}) is None
    assert get_api_key({"XAI_API_KEY": "  "}) is None
    assert resolve_model(None, {}) == DEFAULT_MODEL
    assert DEFAULT_MODEL.startswith("grok-4")
    assert resolve_model(None, {"PROMPTFORGE_GROK_MODEL": "grok-custom"}) == "grok-custom"
    assert resolve_model("grok-explicit", {"PROMPTFORGE_GROK_MODEL": "grok-custom"}) == "grok-explicit"


def test_no_key_falls_back_to_local_with_notice():
    board, notices = make_storyboard_with_provider(
        "a funny cat chef", shots=2, provider="grok", environ={}
    )
    assert board["grok_enhanced"] is False
    assert board["provider"] == "grok"
    assert len(board["shots"]) == 2
    # local prompts are untouched
    assert "GROK-ENHANCED" not in board["shots"][0]["visual_prompt"]
    assert len(notices) == 1 and "XAI_API_KEY" in notices[0] and "fell back" in notices[0]


def test_success_enhances_and_sends_env_key():
    captured = {}

    def fake_opener(url, headers, body, timeout):
        captured["url"] = url
        captured["headers"] = headers
        captured["payload"] = json.loads(body.decode("utf-8"))
        return 200, _grok_reply()

    board, notices = make_storyboard_with_provider(
        "a funny cat chef", shots=2, provider="grok", opener=fake_opener, environ=ENV
    )
    assert board["grok_enhanced"] is True
    assert board["model"] == DEFAULT_MODEL
    assert board["shots"][0]["visual_prompt"].startswith("GROK-ENHANCED")
    assert board["shots"][0]["voiceover_en"] == "Meet the tiniest chef in town."
    assert board["music_direction"] == "grok-chosen playful score"
    assert captured["url"] == "https://api.x.ai/v1/chat/completions"
    assert captured["headers"]["Authorization"] == f"Bearer {FAKE_KEY}"
    assert captured["payload"]["model"] == DEFAULT_MODEL
    assert "enhanced by Grok" in notices[0]


def test_api_error_falls_back_without_leaking_key():
    def failing_opener(url, headers, body, timeout):
        return 401, json.dumps({"error": {"message": "Incorrect API key provided"}}).encode("utf-8")

    board, notices = make_storyboard_with_provider(
        "a funny cat chef", shots=2, provider="grok", opener=failing_opener, environ=ENV
    )
    assert board["grok_enhanced"] is False
    assert "GROK-ENHANCED" not in board["shots"][0]["visual_prompt"]
    assert len(notices) == 1
    assert "401" in notices[0] and "fell back" in notices[0]
    assert FAKE_KEY not in notices[0]


def test_network_error_falls_back():
    def broken_opener(url, headers, body, timeout):
        raise urllib.error.URLError("no route to host")

    board, notices = make_storyboard_with_provider(
        "a funny cat chef", shots=2, provider="grok", opener=broken_opener, environ=ENV
    )
    assert board["grok_enhanced"] is False
    assert "fell back" in notices[0]
    assert FAKE_KEY not in notices[0]


def test_unusable_reply_falls_back():
    def junk_opener(url, headers, body, timeout):
        return 200, json.dumps({"choices": [{"message": {"content": "not json at all"}}]}).encode("utf-8")

    board, notices = make_storyboard_with_provider(
        "a funny cat chef", shots=2, provider="grok", opener=junk_opener, environ=ENV
    )
    assert board["grok_enhanced"] is False
    assert "fell back" in notices[0]


def test_chat_completion_raises_clean_error():
    def failing_opener(url, headers, body, timeout):
        return 500, b"{}"

    try:
        chat_completion("idea", _board(), DEFAULT_MODEL, FAKE_KEY, opener=failing_opener)
    except Exception as exc:
        assert "500" in str(exc)
        assert FAKE_KEY not in str(exc)
        return
    raise AssertionError("expected GrokError")


def test_local_provider_unchanged():
    board, notices = make_storyboard_with_provider("a funny cat chef", shots=2, provider="local")
    assert notices == []
    assert "provider" not in board
    assert len(board["shots"]) == 2
