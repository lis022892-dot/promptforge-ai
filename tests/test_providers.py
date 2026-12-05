"""Multi-provider tests — every network call is mocked, no real keys.

Covers each provider's request construction (URL / auth header / model /
body shape), the no-key fallback, the error fallback, and the hard rule
that a (fake) API key never appears in any notice or error message.
Anthropic and Gemini get dedicated tests for their non-OpenAI wire
formats, on both the request and the response side.
"""
import json
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.core import make_storyboard
from promptforge.providers import (
    AUTO_ORDER,
    PROVIDERS,
    build_request,
    call_api,
    get_api_key,
    make_storyboard_with_provider,
    resolve_model,
    resolve_provider,
)

KEYS = {
    "grok": ("XAI_API_KEY", "xai-FAKEKEY-grok-0001"),
    "openai": ("OPENAI_API_KEY", "sk-FAKEKEY-openai-0002"),
    "claude": ("ANTHROPIC_API_KEY", "sk-ant-FAKEKEY-claude-0003"),
    "gemini": ("GEMINI_API_KEY", "AIza-FAKEKEY-gemini-0004"),
    "deepseek": ("DEEPSEEK_API_KEY", "sk-FAKEKEY-deepseek-0005"),
    "openrouter": ("OPENROUTER_API_KEY", "sk-or-FAKEKEY-openrouter-0006"),
}
CUSTOM_ENV = {
    "PROMPTFORGE_CUSTOM_BASE_URL": "https://llm.example.com/v1",
    "PROMPTFORGE_CUSTOM_API_KEY": "sk-FAKEKEY-custom-0007",
    "PROMPTFORGE_CUSTOM_MODEL": "my-custom-model",
}
ALL_FAKE_KEYS = [v[1] for v in KEYS.values()] + [CUSTOM_ENV["PROMPTFORGE_CUSTOM_API_KEY"]]

EXPECTED_URLS = {
    "grok": "https://api.x.ai/v1/chat/completions",
    "openai": "https://api.openai.com/v1/chat/completions",
    "claude": "https://api.anthropic.com/v1/messages",
    "deepseek": "https://api.deepseek.com/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "custom": "https://llm.example.com/v1/chat/completions",
}
# gemini's URL embeds the model; checked separately.


def _board():
    return make_storyboard("a funny cat chef", total_seconds=25, shots=2)


def _inner_json(tag):
    return json.dumps({
        "music_direction": f"{tag} music",
        "shots": [
            {"index": 1, "visual_prompt": f"{tag} shot one", "voiceover_en": "Line one."},
            {"index": 2, "visual_prompt": f"{tag} shot two", "voiceover_en": "Line two."},
        ],
    })


def _success_body(provider, tag="ENHANCED"):
    """A success response in the provider's official response shape."""
    inner = _inner_json(tag)
    if provider == "claude":
        return json.dumps({"content": [{"type": "text", "text": inner}]}).encode()
    if provider == "gemini":
        return json.dumps({"candidates": [{"content": {"parts": [{"text": inner}]}}]}).encode()
    return json.dumps({"choices": [{"message": {"content": inner}}]}).encode()


def _env_for(provider):
    if provider == "custom":
        return dict(CUSTOM_ENV)
    var, key = KEYS[provider]
    return {var: key}


def _fake_key(provider):
    if provider == "custom":
        return CUSTOM_ENV["PROMPTFORGE_CUSTOM_API_KEY"]
    return KEYS[provider][1]


def _assert_no_key_leak(text):
    for key in ALL_FAKE_KEYS:
        assert key not in text


# ---------- request construction: OpenAI-compatible providers ----------

def test_openai_compatible_request_construction():
    for provider in ["grok", "openai", "deepseek", "openrouter", "custom"]:
        env = _env_for(provider)
        key = get_api_key(provider, env) if provider != "custom" else CUSTOM_ENV["PROMPTFORGE_CUSTOM_API_KEY"]
        model = resolve_model(provider, None, env)
        url, headers, payload = build_request(provider, "a funny cat chef", _board(), model, key, environ=env)
        assert url == EXPECTED_URLS[provider], provider
        assert headers["Authorization"] == f"Bearer {_fake_key(provider)}", provider
        assert payload["model"] == model == PROVIDERS[provider].default_model or provider == "custom"
        assert payload["messages"][0]["role"] == "system"
        assert "a funny cat chef" in payload["messages"][1]["content"]
        assert payload["response_format"] == {"type": "json_object"}


def test_openai_request_omits_temperature_for_flagship():
    env = _env_for("openai")
    _, _, payload = build_request("openai", "idea", _board(), "gpt-6.2-astra", KEYS["openai"][1], environ=env)
    assert "temperature" not in payload  # current OpenAI flagships reject it
    _, _, grok_payload = build_request("grok", "idea", _board(), "grok-4.7", KEYS["grok"][1], environ={})
    assert grok_payload["temperature"] == 0.7


def test_default_models_match_official_docs():
    assert PROVIDERS["grok"].default_model == "grok-4.7"
    assert PROVIDERS["openai"].default_model == "gpt-6.2-astra"
    assert PROVIDERS["claude"].default_model == "claude-opus-5-5"
    assert PROVIDERS["gemini"].default_model == "gemini-4-carbon"
    assert PROVIDERS["deepseek"].default_model == "deepseek-chat"
    assert PROVIDERS["openrouter"].default_model == "openai/gpt-4o"
    assert PROVIDERS["custom"].default_model == ""  # no built-in default


def test_model_env_override_pattern():
    for provider in ["openai", "claude", "gemini", "deepseek", "openrouter"]:
        var = f"PROMPTFORGE_{provider.upper()}_MODEL"
        assert resolve_model(provider, None, {var: "override-1"}) == "override-1"
        assert resolve_model(provider, "explicit-2", {var: "override-1"}) == "explicit-2"


# ---------- request construction: Anthropic (non-OpenAI format) ----------

def test_claude_request_uses_messages_api_format():
    url, headers, payload = build_request(
        "claude", "a funny cat chef", _board(), "claude-opus-5-5", KEYS["claude"][1], environ={}
    )
    assert url == "https://api.anthropic.com/v1/messages"
    assert headers["x-api-key"] == KEYS["claude"][1]
    assert headers["anthropic-version"] == "2023-06-01"
    assert "Authorization" not in headers
    assert payload["model"] == "claude-opus-5-5"
    assert payload["max_tokens"] == 4096
    assert isinstance(payload["system"], str) and "storyboard" in payload["system"]
    assert payload["messages"][0]["role"] == "user"
    assert "a funny cat chef" in payload["messages"][0]["content"]


def test_claude_response_content_blocks_are_parsed():
    def opener(url, headers, body, timeout):
        return 200, _success_body("claude")

    board, notices = make_storyboard_with_provider(
        "a funny cat chef", shots=2, provider="claude", opener=opener, environ=_env_for("claude")
    )
    assert board["enhanced"] is True and board["provider"] == "claude"
    assert board["shots"][0]["visual_prompt"] == "ENHANCED shot one"
    assert board["music_direction"] == "ENHANCED music"
    _assert_no_key_leak(notices[0])


# ---------- request construction: Gemini (non-OpenAI format) ----------

def test_gemini_request_uses_generate_content_format():
    url, headers, payload = build_request(
        "gemini", "a funny cat chef", _board(), "gemini-4-carbon", KEYS["gemini"][1], environ={}
    )
    assert url == "https://generativelanguage.googleapis.com/v1beta/models/gemini-4-carbon:generateContent"
    assert headers["x-goog-api-key"] == KEYS["gemini"][1]
    assert "Authorization" not in headers
    assert payload["contents"][0]["parts"][0]["text"]
    assert "a funny cat chef" in payload["contents"][0]["parts"][0]["text"]
    assert "storyboard" in payload["systemInstruction"]["parts"][0]["text"]
    assert payload["generationConfig"]["responseMimeType"] == "application/json"


def test_gemini_response_candidates_are_parsed():
    def opener(url, headers, body, timeout):
        return 200, _success_body("gemini")

    board, notices = make_storyboard_with_provider(
        "a funny cat chef", shots=2, provider="gemini", opener=opener, environ=_env_for("gemini")
    )
    assert board["enhanced"] is True and board["provider"] == "gemini"
    assert board["shots"][1]["visual_prompt"] == "ENHANCED shot two"
    _assert_no_key_leak(notices[0])


def test_gemini_accepts_google_api_key_alias():
    assert get_api_key("gemini", {"GOOGLE_API_KEY": "g-key"}) == "g-key"
    assert get_api_key("gemini", {"GEMINI_API_KEY": "a", "GOOGLE_API_KEY": "b"}) == "a"
    board, notices = make_storyboard_with_provider(
        "a funny cat chef", shots=2, provider="gemini", environ={"GOOGLE_API_KEY": "g-key"},
        opener=lambda u, h, b, t: (200, _success_body("gemini")),
    )
    assert board["enhanced"] is True


# ---------- success path for every OpenAI-compatible provider ----------

def test_openai_compatible_success_enhances():
    for provider in ["openai", "deepseek", "openrouter", "custom"]:
        captured = {}

        def opener(url, headers, body, timeout):
            captured["url"] = url
            captured["headers"] = headers
            return 200, _success_body(provider)

        board, notices = make_storyboard_with_provider(
            "a funny cat chef", shots=2, provider=provider, opener=opener, environ=_env_for(provider)
        )
        assert board["enhanced"] is True, provider
        assert board["provider"] == provider
        assert board["shots"][0]["visual_prompt"] == "ENHANCED shot one"
        assert captured["url"] == EXPECTED_URLS[provider], provider
        assert captured["headers"]["Authorization"] == f"Bearer {_fake_key(provider)}"
        _assert_no_key_leak(notices[0])


# ---------- no-key fallback for every provider ----------

def test_no_key_falls_back_for_every_provider():
    for provider in ["grok", "openai", "claude", "gemini", "deepseek", "openrouter"]:
        board, notices = make_storyboard_with_provider(
            "a funny cat chef", shots=2, provider=provider, environ={}
        )
        assert board["enhanced"] is False, provider
        assert board["provider"] == provider
        assert "ENHANCED" not in board["shots"][0]["visual_prompt"]
        assert len(notices) == 1 and "fell back" in notices[0]
        assert PROVIDERS[provider].api_key_envs[0] in notices[0], provider


def test_custom_without_base_url_falls_back():
    board, notices = make_storyboard_with_provider(
        "a funny cat chef", shots=2, provider="custom", environ={}
    )
    assert board["enhanced"] is False
    assert "PROMPTFORGE_CUSTOM_BASE_URL" in notices[0] and "fell back" in notices[0]


def test_custom_without_model_falls_back():
    env = {"PROMPTFORGE_CUSTOM_BASE_URL": "https://llm.example.com/v1"}
    board, notices = make_storyboard_with_provider(
        "a funny cat chef", shots=2, provider="custom", environ=env
    )
    assert board["enhanced"] is False
    assert "no model is set" in notices[0] and "fell back" in notices[0]


# ---------- error fallback + key-leak assertions ----------

def test_http_error_falls_back_without_leaking_key():
    for provider in ["grok", "openai", "claude", "gemini", "deepseek", "openrouter", "custom"]:
        def failing(url, headers, body, timeout):
            return 401, json.dumps({"error": {"message": "bad credentials"}}).encode()

        board, notices = make_storyboard_with_provider(
            "a funny cat chef", shots=2, provider=provider, opener=failing, environ=_env_for(provider)
        )
        assert board["enhanced"] is False, provider
        assert "401" in notices[0] and "fell back" in notices[0], provider
        _assert_no_key_leak(notices[0])


def test_network_error_falls_back_without_leaking_key():
    for provider in ["openai", "claude", "gemini"]:
        def broken(url, headers, body, timeout):
            raise urllib.error.URLError("no route to host")

        board, notices = make_storyboard_with_provider(
            "a funny cat chef", shots=2, provider=provider, opener=broken, environ=_env_for(provider)
        )
        assert board["enhanced"] is False, provider
        assert "fell back" in notices[0]
        _assert_no_key_leak(notices[0])


def test_server_echoing_key_in_error_is_scrubbed():
    # A hostile/buggy server echoes the key back in its error message;
    # the notice must still never contain it.
    for provider, (var, key) in KEYS.items():
        def echoing(url, headers, body, timeout):
            return 400, json.dumps({"error": {"message": f"key {key} rejected"}}).encode()

        board, notices = make_storyboard_with_provider(
            "a funny cat chef", shots=2, provider=provider, opener=echoing, environ={var: key}
        )
        assert board["enhanced"] is False, provider
        _assert_no_key_leak(notices[0])
        assert "[redacted]" in notices[0], provider


def test_unusable_reply_falls_back():
    for provider in ["openai", "claude", "gemini"]:
        def junk(url, headers, body, timeout):
            if provider == "claude":
                return 200, json.dumps({"content": [{"type": "text", "text": "not json"}]}).encode()
            if provider == "gemini":
                return 200, json.dumps({"candidates": [{"content": {"parts": [{"text": "not json"}]}}]}).encode()
            return 200, json.dumps({"choices": [{"message": {"content": "not json"}}]}).encode()

        board, notices = make_storyboard_with_provider(
            "a funny cat chef", shots=2, provider=provider, opener=junk, environ=_env_for(provider)
        )
        assert board["enhanced"] is False, provider
        assert "fell back" in notices[0]
        _assert_no_key_leak(notices[0])


def test_call_api_raises_clean_error():
    def failing(url, headers, body, timeout):
        return 500, b"{}"

    try:
        call_api("openai", "idea", _board(), "gpt-6.2-astra", KEYS["openai"][1], opener=failing)
    except Exception as exc:
        assert "500" in str(exc)
        _assert_no_key_leak(str(exc))
        return
    raise AssertionError("expected ProviderError")


# ---------- auto mode ----------

def test_auto_priority_order():
    assert AUTO_ORDER == ["grok", "openai", "claude", "gemini", "deepseek", "openrouter", "custom"]
    both = {"XAI_API_KEY": "x", "OPENAI_API_KEY": "y", "ANTHROPIC_API_KEY": "z"}
    assert resolve_provider("auto", both) == "grok"
    assert resolve_provider("auto", {"OPENAI_API_KEY": "y", "ANTHROPIC_API_KEY": "z"}) == "openai"
    assert resolve_provider("auto", {"ANTHROPIC_API_KEY": "z", "GEMINI_API_KEY": "g"}) == "claude"
    assert resolve_provider("auto", {"DEEPSEEK_API_KEY": "d", "OPENROUTER_API_KEY": "o"}) == "deepseek"
    assert resolve_provider("auto", dict(CUSTOM_ENV)) == "custom"
    assert resolve_provider("auto", {}) is None


def test_auto_uses_first_available_key():
    def opener(url, headers, body, timeout):
        assert url == "https://api.openai.com/v1/chat/completions"  # openai wins over claude
        return 200, _success_body("openai")

    env = {"OPENAI_API_KEY": KEYS["openai"][1], "ANTHROPIC_API_KEY": KEYS["claude"][1]}
    board, notices = make_storyboard_with_provider(
        "a funny cat chef", shots=2, provider="auto", opener=opener, environ=env
    )
    assert board["enhanced"] is True and board["provider"] == "openai"
    _assert_no_key_leak(notices[0])


def test_auto_without_any_key_stays_local():
    board, notices = make_storyboard_with_provider(
        "a funny cat chef", shots=2, provider="auto", environ={}
    )
    assert board["enhanced"] is False and board["provider"] == "auto"
    assert "fell back" in notices[0]
    _assert_no_key_leak(notices[0])


def test_aliases_and_unknown_provider():
    assert resolve_provider("anthropic", {}) == "claude"
    try:
        make_storyboard_with_provider("idea", provider="nope")
    except ValueError as exc:
        assert "unknown provider" in str(exc)
        return
    raise AssertionError("expected ValueError")
