"""Model configuration: provider-independent settings for the harness.

Reads the model endpoint and key from the environment variables the evaluator
injects (MODEL_BASE_URL / OPENAI_BASE_URL, ANTHROPIC_BASE_URL,
GOOGLE_GEMINI_BASE_URL) so the same harness code works with any eligible
google-cloud/<id> model and with local openai-compatible models for dev.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class ModelConfig:
    name: str
    base_url: str | None
    api_key: str | None
    provider: str  # "openai", "anthropic", "gemini", "openai-compatible"
    reasoning_effort: str
    max_output_tokens: int
    supports_vision: bool = False
    supports_tools: bool = True

    def headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def is_claude(self) -> bool:
        return "claude" in self.name.lower() or self.provider == "anthropic"

    def is_gemini(self) -> bool:
        return "gemini" in self.name.lower() or self.provider == "gemini"


def load_model_config() -> ModelConfig:
    """Build a ModelConfig from the environment the evaluator sets.

    For google-cloud/<id> models the evaluator injects MODEL_BASE_URL,
    MODEL_API_KEY, MODEL_NAME and (for Claude/Gemini) the provider-specific
    aliases. For local openai-compatible dev runs the same variables are set
    from MODEL_PROXY_URL / MODEL_PROXY_KEY.
    """
    name = os.environ.get("MODEL_NAME", "unknown")
    base_url = os.environ.get("MODEL_BASE_URL") or os.environ.get("OPENAI_BASE_URL")
    api_key = os.environ.get("MODEL_API_KEY") or os.environ.get("OPENAI_API_KEY")

    provider = "openai-compatible"
    if os.environ.get("ANTHROPIC_BASE_URL"):
        provider = "anthropic"
    elif os.environ.get("GOOGLE_GEMINI_BASE_URL"):
        provider = "gemini"
    elif base_url and "openai" in (base_url or "").lower():
        provider = "openai"

    effort = os.environ.get("REASONING_EFFORT", "high")
    max_tokens = int(os.environ.get("MAX_OUTPUT_TOKENS", "32000"))

    return ModelConfig(
        name=name,
        base_url=base_url,
        api_key=api_key,
        provider=provider,
        reasoning_effort=effort,
        max_output_tokens=max_tokens,
    )
