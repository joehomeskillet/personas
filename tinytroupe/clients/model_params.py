"""Chat-call rules for the OpenAI and x.ai models this fork runs.

The December 2026 host models are ``gpt-6.2-sol`` (OpenAI, also via
``OPENAI_BASE_URL``) and ``grok-4.7`` (x.ai). GPT-5 keeps the 0.8.1 rule:
temperature is sent only when it is already 1.0.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping

logger = logging.getLogger("tinytroupe")

XAI_DEFAULT_BASE_URL = "https://api.x.ai/v1"
_SAMPLING_PARAMS = ("temperature", "top_p", "frequency_penalty", "presence_penalty")


def _name(model: str | None) -> str:
    return (model or "").strip().lower()


def is_grok(model: str | None) -> bool:
    return _name(model).startswith("grok")


def is_grok_reasoning(model: str | None) -> bool:
    """Grok models that always reason and accept ``reasoning_effort``.

    Grok 4.1 Fast rejects the parameter. A bare ``grok-4.20`` id is the
    non-reasoning line; the reasoning id contains ``reasoning``.
    """
    name = _name(model)
    if not name.startswith("grok"):
        return False
    if "non-reasoning" in name or "non_reasoning" in name:
        return False
    if "4.1" in name:
        return False
    if "4.20" in name and "reasoning" not in name:
        return False
    if any(token in name for token in ("4.3", "4.5", "4.6", "4.7")):
        return True
    return "reasoning" in name


def uses_reasoning_effort(model: str | None) -> bool:
    """Models that drop sampling parameters and take ``reasoning_effort``."""
    name = _name(model)
    if is_grok_reasoning(name):
        return True
    if name.startswith("gpt-6") or name.startswith(("o1", "o3", "o4")):
        return True
    return "o1" in name or "o3" in name


def adapt_chat_params(
    model: str | None, params: dict, reasoning_effort: str | None
) -> dict:
    """Mutate a chat.completions payload so ``model`` accepts it.

    ``max_completion_tokens`` is kept. OpenAI reasoning models also reject
    ``stream``. Grok accepts it, so the flag stays.
    """
    if uses_reasoning_effort(model):
        for key in _SAMPLING_PARAMS:
            params.pop(key, None)
        if not is_grok(model):
            params.pop("stream", None)
        if reasoning_effort:
            params["reasoning_effort"] = reasoning_effort
        return params

    if (
        "gpt-5" in _name(model)
        and "temperature" in params
        and params["temperature"] != 1.0
    ):
        logger.warning(
            "gpt-5 only supports temperature=1.0, removing custom temperature=%s",
            params["temperature"],
        )
        del params["temperature"]
    return params


def connection_for(
    model: str | None,
    environ: Mapping[str, str],
    config_base_url: str | None = None,
) -> tuple[str | None, str | None]:
    """Return ``(api_key, base_url)`` for this model.

    Grok calls go to x.ai unless ``XAI_BASE_URL`` is set. Other models use
    ``OPENAI_BASE_URL``, then the config ``BASE_URL``. ``base_url`` may be
    ``None``, which means the OpenAI SDK default.
    """
    if is_grok(model):
        return (
            environ.get("XAI_API_KEY") or environ.get("OPENAI_API_KEY"),
            environ.get("XAI_BASE_URL") or XAI_DEFAULT_BASE_URL,
        )
    return (
        environ.get("OPENAI_API_KEY"),
        environ.get("OPENAI_BASE_URL") or config_base_url or None,
    )
