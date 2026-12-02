"""Parameter rules for current OpenAI and x.ai chat models. No network."""

import logging

from tinytroupe.clients.model_params import (
    XAI_DEFAULT_BASE_URL,
    adapt_chat_params,
    connection_for,
    is_grok_reasoning,
    uses_reasoning_effort,
)


def _params(temperature=0.2):
    return {
        "model": "placeholder",
        "messages": [],
        "temperature": temperature,
        "top_p": 0.9,
        "frequency_penalty": 0.1,
        "presence_penalty": 0.1,
        "max_completion_tokens": 128,
        "stream": False,
    }


def test_gpt6_and_grok_47_drop_sampling_and_keep_the_token_cap():
    for model in ("gpt-6.2-sol", "gpt-6.2-astra", "grok-4.7"):
        params = adapt_chat_params(model, _params(), "xhigh")
        assert "temperature" not in params
        assert "top_p" not in params
        assert params["max_completion_tokens"] == 128
        assert params["reasoning_effort"] == "xhigh"
        assert ("stream" in params) is model.startswith("grok")


def test_gpt5_keeps_temperature_only_at_one():
    kept = adapt_chat_params("gpt-5-mini", _params(temperature=1.0), "xhigh")
    assert kept["temperature"] == 1.0
    assert "reasoning_effort" not in kept

    dropped = adapt_chat_params("gpt-5-mini", _params(temperature=0.2), "high")
    assert "temperature" not in dropped
    assert "reasoning_effort" not in dropped


def test_gpt4_and_nonreasoning_grok_keep_sampling():
    for model in ("gpt-4.1-mini", "grok-4.1-fast", "grok-4.20-0309-non-reasoning"):
        params = adapt_chat_params(model, _params(), "xhigh")
        assert params["temperature"] == 0.2
        assert "reasoning_effort" not in params
        assert is_grok_reasoning(model) is False


def test_reasoning_family_membership():
    assert uses_reasoning_effort("o3-mini")
    assert uses_reasoning_effort("gpt-6-luna")
    assert is_grok_reasoning("grok-4.6")
    assert is_grok_reasoning("grok-4.20-0309-reasoning")
    assert is_grok_reasoning("grok-4") is False


def test_connection_targets():
    openai_key, openai_url = connection_for(
        "gpt-6.2-sol",
        {"OPENAI_API_KEY": "openai-key", "OPENAI_BASE_URL": "http://127.0.0.1:8317/v1"},
        config_base_url="https://example.invalid/v1",
    )
    assert openai_key == "openai-key"
    assert openai_url == "http://127.0.0.1:8317/v1"

    grok_key, grok_url = connection_for(
        "grok-4.7",
        {"XAI_API_KEY": "xai-key", "OPENAI_API_KEY": "openai-key"},
    )
    assert grok_key == "xai-key"
    assert grok_url == XAI_DEFAULT_BASE_URL


def test_missing_sampling_keys_do_not_raise(caplog):
    with caplog.at_level(logging.WARNING):
        params = adapt_chat_params("gpt-6.2-sol", {"model": "gpt-6.2-sol"}, "xhigh")
    assert params["reasoning_effort"] == "xhigh"
