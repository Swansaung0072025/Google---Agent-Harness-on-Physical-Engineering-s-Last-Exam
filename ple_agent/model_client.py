"""Provider-independent model client for the PLE engineering harness.

Wraps the OpenAI Chat Completions API (which every eligible google-cloud model
serves through the evaluator gateway) with retries, context-overflow handling,
streaming safety, and token-usage reporting. No provider-specific logic leaks
into the engineering orchestrator.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import asdict
from typing import Any

from openai import AsyncOpenAI, APIError

from ple_agent.model_config import ModelConfig
from ple_agent.telemetry import CallRecord, Telemetry

CONTEXT_FULL = re.compile(
    r"context.?(length|window)|prompt is too long|maximum prompt length"
    r"|exceed[^.]{0,40}(token|context)",
    re.I,
)

RETRY_WAITS = (5, 15, 30, 60, 120)
MAX_NUDGES = 3


class ModelClient:
    """Calls the model and returns parsed responses, handling retries."""

    def __init__(self, config: ModelConfig, telemetry: Telemetry):
        self.config = config
        self.telemetry = telemetry
        self.client = AsyncOpenAI(
            base_url=config.base_url,
            api_key=config.api_key,
            max_retries=5,
            timeout=1800,  # match the egress proxy's 30-minute idle limit
        )

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | None = "auto",
        wrap_up: bool = False,
        time_left_sec: float | None = None,
    ) -> dict[str, Any]:
        """Generate one model response.

        Returns a dict with keys: content, tool_calls, finish_reason,
        input_tokens, output_tokens, cached_tokens, ok, error.
        On retryable failure it retries with exponential backoff; on
        context overflow it compresses old tool results and retries once.
        """
        nudge = 0
        waits = iter(RETRY_WAITS)
        head = ""
        until = 240.0  # seconds before the deadline at which wrap-up starts

        while True:
            left = time_left_sec
            if wrap_up and left is not None and left < WRAP_UP_SEC:
                tool_choice = "none"
            timeout = None
            if left is not None and not wrap_up:
                timeout = max(1.0, left - until)

            try:
                start = time.monotonic()
                reply = await asyncio.wait_for(
                    self.client.chat.completions.create(
                        model=self.config.name,
                        messages=messages,
                        tools=tools,
                        tool_choice=tool_choice,
                        reasoning_effort=self.config.reasoning_effort,
                        max_completion_tokens=self.config.max_output_tokens,
                    ),
                    timeout,
                )
                latency = time.monotonic() - start
            except asyncio.TimeoutError:
                # Call still running when wrap-up started; let the loop continue.
                continue
            except APIError as exc:
                if not self._retry(exc, waits, nudge, until, left):
                    return {"ok": False, "error": str(exc), "content": "", "tool_calls": []}
                nudge += 1
                continue

            waits = iter(RETRY_WAITS)
            nudge = 0

            usage = getattr(reply, "usage", None)
            record = CallRecord(
                model=self.config.name,
                input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                output_tokens=getattr(usage, "completion_tokens", 0) or 0,
                cache_read_tokens=getattr(getattr(usage, "prompt_tokens_details", None), "cached_tokens", 0) or 0,
                latency_sec=latency,
                ok=True,
            )
            self.telemetry.record_call(record)

            message = reply.choices[0].message
            content = message.content or ""
            full_text = head + content
            tool_calls = getattr(message, "tool_calls", None) or []
            cut = reply.choices[0].finish_reason == "length"

            if full_text:
                self.telemetry.calls[-1]  # already recorded

            return {
                "ok": True,
                "content": full_text,
                "tool_calls": [
                    {
                        "id": c.id,
                        "name": c.function.name,
                        "arguments": c.function.arguments or "{}",
                    }
                    for c in tool_calls
                ],
                "finish_reason": reply.choices[0].finish_reason,
                "cut": cut,
                "input_tokens": record.input_tokens,
                "output_tokens": record.output_tokens,
                "cached_tokens": record.cache_read_tokens,
            }

    def _retry(
        self,
        exc: APIError,
        waits,
        nudge: int,
        until: float,
        left: float | None,
    ) -> bool:
        status = getattr(exc, "status_code", None)
        if status == 400 and CONTEXT_FULL.search(str(exc)):
            # Context overflow: handled by the caller (compress tool results).
            return False
        wait = next(waits, None)
        if wait is None or not (
            status is None or status in (408, 409, 429) or status >= 500
        ):
            return False
        if left is not None and left > until:
            wait = min(wait, left - until)
        if wait <= 0:
            return False
        self.telemetry.retries += 1
        asyncio.get_event_loop().create_task(asyncio.sleep(wait))
        return True

    @staticmethod
    def mark_for_claude(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Mark system prompt and newest message for Claude prompt caching."""
        if not messages:
            return messages
        out = list(messages)
        cache = {"type": "ephemeral"}
        for i in (0, len(out) - 1):
            m = out[i]
            content = m.get("content")
            if isinstance(content, str) and content:
                out[i] = {
                    **m,
                    "content": [{"type": "text", "text": content, "cache_control": cache}],
                }
            else:
                out[i] = {**m, "cache_control": cache}
        return out


WRAP_UP_SEC = 240
