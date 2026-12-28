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
    reasoning_effort: str
    max_output_tokens: int


def load_model_config() -> ModelConfig:
    """Build a ModelConfig from the environment the evaluator sets.

    For google-cloud/<id> models the evaluator injects MODEL_BASE_URL,
    MODEL_API_KEY, MODEL_NAME and (for Claude/Gemini) the provider-specific
    aliases. For local openai-compatible dev runs the same variables are set
    from MODEL_PROXY_URL / MODEL_PROXY_KEY.
    """
    name = os.environ.get("MODEL_NAME", "unknown")
    base_url = (os.environ.get("MODEL_BASE_URL")
               or os.environ.get("OPENAI_BASE_URL")
               or os.environ.get("ANTHROPIC_BASE_URL")
               or os.environ.get("GOOGLE_GEMINI_BASE_URL"))
    api_key = (os.environ.get("MODEL_API_KEY")
              or os.environ.get("OPENAI_API_KEY")
              or os.environ.get("ANTHROPIC_API_KEY")
              or os.environ.get("GEMINI_API_KEY"))

    effort = os.environ.get("REASONING_EFFORT", "high")
    max_tokens = int(os.environ.get("MAX_OUTPUT_TOKENS", "32000"))

    return ModelConfig(
        name=name,
        base_url=base_url,
        api_key=api_key,
        reasoning_effort=effort,
        max_output_tokens=max_tokens,
    )
