"""Tests for the model client payload and the model configuration defaults."""

from __future__ import annotations

from ple_agent.model_client import ModelClient, _marked_for_cache
from ple_agent.model_config import ModelConfig, load_model_config
from ple_agent.telemetry import Telemetry


def _config(name: str) -> ModelConfig:
    return ModelConfig(
        name=name,
        base_url="http://localhost:1/v1",
        api_key="test",
        reasoning_effort="high",
        max_output_tokens=32000,
    )


def _messages() -> list[dict]:
    return [
        {"role": "system", "content": "system prompt"},
        {"role": "user", "content": "older turn"},
        {"role": "assistant", "content": "older reply"},
        {"role": "user", "content": "newest turn"},
    ]


def test_claude_payload_marks_system_and_newest_message_without_mutation():
    messages = _messages()
    client = ModelClient(_config("claude-opus-5-5"), Telemetry())

    payload = client._payload(messages, None, None)
    sent = payload["messages"]

    assert sent[0]["content"] == [{
        "type": "text",
        "text": "system prompt",
        "cache_control": {"type": "ephemeral"},
    }]
    assert sent[-1]["content"] == [{
        "type": "text",
        "text": "newest turn",
        "cache_control": {"type": "ephemeral"},
    }]
    assert "cache_control" not in sent[1]
    assert "cache_control" not in sent[2]
    # The stored conversation is not changed by a call.
    assert messages == _messages()
    assert sent[0] is not messages[0]
    assert payload["max_completion_tokens"] == 32000


def test_non_claude_payload_has_no_cache_marks():
    messages = _messages()
    client = ModelClient(_config("gemini-3.8-flash"), Telemetry())

    payload = client._payload(messages, None, None)

    assert payload["messages"] == messages
    assert payload["messages"][0] is messages[0]
    assert "cache_control" not in payload["messages"][0]


def test_claude_cache_mark_on_non_string_content_uses_message_field():
    messages = [
        {"role": "system", "content": [{"type": "text", "text": "system"}]},
        {"role": "user", "content": "newest"},
    ]
    sent = _marked_for_cache(messages)

    assert sent[0]["cache_control"] == {"type": "ephemeral"}
    assert sent[0]["content"] == [{"type": "text", "text": "system"}]
    assert sent[-1]["content"][0]["cache_control"] == {"type": "ephemeral"}
    assert "cache_control" not in messages[0]


def test_model_config_default_effort_follows_model_and_env_override(monkeypatch):
    monkeypatch.delenv("REASONING_EFFORT", raising=False)
    monkeypatch.setenv("MODEL_NAME", "claude-opus-5-5")
    assert load_model_config().reasoning_effort == "max"

    monkeypatch.setenv("MODEL_NAME", "glm-5.2")
    assert load_model_config().reasoning_effort == "max"

    monkeypatch.setenv("MODEL_NAME", "gemini-4-neon")
    assert load_model_config().reasoning_effort == "xhigh"

    monkeypatch.setenv("MODEL_NAME", "gemini-4-hydrogen")
    assert load_model_config().reasoning_effort == "xhigh"

    monkeypatch.setenv("MODEL_NAME", "gemini-helium")
    assert load_model_config().reasoning_effort == "xhigh"

    monkeypatch.setenv("MODEL_NAME", "gemini-3.8-flash")
    assert load_model_config().reasoning_effort == "high"

    monkeypatch.setenv("MODEL_NAME", "claude-opus-5-5")
    monkeypatch.setenv("REASONING_EFFORT", "high")
    assert load_model_config().reasoning_effort == "high"
