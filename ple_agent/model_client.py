"""Provider-independent model client for the PLE engineering harness.

Wraps the OpenAI Chat Completions API (which every eligible google-cloud model
serves through the evaluator gateway) with retries, deadline-aware timeouts,
context-overflow signalling, token-usage reporting and Claude prompt-cache
marks. No provider-specific logic leaks into the engineering orchestrator.
"""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any

from openai import APIError, APIStatusError

from ple_agent.model_config import ModelConfig
from ple_agent.telemetry import CallRecord, Telemetry

CONTEXT_FULL = re.compile(
    r"context.?(length|window)|prompt is too long|maximum prompt length"
    r"|exceed[^.]{0,40}(token|context)|too many tokens",
    re.I,
)

RETRY_WAITS = (3, 10, 30, 60)
WRAP_UP_SEC = 240
REQUEST_TIMEOUT_SEC = 1800
RETRYABLE_STATUS = (408, 409, 429)


class ModelClient:
    """Calls the model and returns a normalized response dictionary."""

    def __init__(self, config: ModelConfig, telemetry: Telemetry):
        self.config = config
        self.telemetry = telemetry
        self._client = None

    @property
    def client(self):
        """Create the SDK client lazily so importing the harness needs no key."""
        if self._client is None:
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(
                base_url=self.config.base_url,
                api_key=self.config.api_key or "unused",
                max_retries=0,  # this class owns the retry policy
                timeout=REQUEST_TIMEOUT_SEC,
            )
        return self._client

    def _payload(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        tool_choice: str | None,
    ) -> dict[str, Any]:
        sent_messages = (
            _marked_for_cache(messages)
            if "claude" in (self.config.name or "").lower()
            else messages
        )
        payload: dict[str, Any] = {
            "model": self.config.name,
            "messages": sent_messages,
            "max_completion_tokens": self.config.max_output_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice or "auto"
        if self.config.reasoning_effort and self.config.reasoning_effort != "none":
            payload["reasoning_effort"] = self.config.reasoning_effort
        return payload

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | None = "auto",
        time_left_sec: float | None = None,
    ) -> dict[str, Any]:
        """Generate one model response.

        Returns dict with keys: ok, content, tool_calls, finish_reason,
        input_tokens, output_tokens, cached_tokens, error, context_overflow.
        """
        payload = self._payload(messages, tools, tool_choice)
        waits = list(RETRY_WAITS)

        while True:
            # Never start a call that cannot finish inside the task budget.
            left = time_left_sec
            if left is not None and left <= 1:
                return _failure("no time left for another model call")
            timeout = REQUEST_TIMEOUT_SEC if left is None else max(5.0, left)

            try:
                start = time.monotonic()
                reply = await asyncio.wait_for(
                    self.client.chat.completions.create(**payload), timeout
                )
                latency = time.monotonic() - start
            except asyncio.TimeoutError:
                if not waits:
                    return _failure("model call timed out")
                self.telemetry.retries += 1
                wait = waits.pop(0)
                if time_left_sec is not None:
                    time_left_sec = max(0.0, time_left_sec - wait)
                await asyncio.sleep(wait)
                continue
            except APIStatusError as exc:
                if exc.status_code == 400 and CONTEXT_FULL.search(str(exc)):
                    return _failure("context window exceeded", context_overflow=True)
                if not self._retryable(exc) or not waits:
                    return _failure(f"{type(exc).__name__}: {exc}")
                self.telemetry.retries += 1
                await asyncio.sleep(waits.pop(0))
                continue
            except APIError as exc:
                if not waits:
                    return _failure(f"{type(exc).__name__}: {exc}")
                self.telemetry.retries += 1
                await asyncio.sleep(waits.pop(0))
                continue
            except Exception as exc:  # noqa: BLE001 — SDK and transport errors
                return _failure(f"{type(exc).__name__}: {exc}")

            usage = getattr(reply, "usage", None)
            choice = reply.choices[0] if getattr(reply, "choices", None) else None
            if choice is None:
                return _failure("model returned no choices")

            message = choice.message
            tool_calls = []
            for c in getattr(message, "tool_calls", None) or []:
                fn = getattr(c, "function", None)
                tool_calls.append({
                    "id": getattr(c, "id", None) or "",
                    "name": getattr(fn, "name", "") if fn else "",
                    "arguments": (getattr(fn, "arguments", None) if fn else None) or "{}",
                })

            input_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
            output_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
            cached = getattr(getattr(usage, "prompt_tokens_details", None), "cached_tokens", 0)

            self.telemetry.record_call(
                CallRecord(
                    model=self.config.name,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cache_read_tokens=int(cached or 0),
                    latency_sec=latency,
                    ok=True,
                )
            )
            return {
                "ok": True,
                "content": message.content or "",
                "tool_calls": tool_calls,
                "finish_reason": getattr(choice, "finish_reason", None),
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cached_tokens": int(cached or 0),
                "error": None,
                "context_overflow": False,
            }

    @staticmethod
    def _retryable(exc: APIError) -> bool:
        status = getattr(exc, "status_code", None)
        if status is None:
            return True
        return status in RETRYABLE_STATUS or status >= 500


def _marked_for_cache(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return messages with Claude cache marks on the system and newest turn.

    Claude caches a prompt prefix only where the request marks it. This follows
    the official sample harness: mark the first message and the newest message
    with `cache_control` (2 of Claude's 4 breakpoints). The stored conversation
    is not changed, so each call marks its own newest message. The caller uses
    this only for Claude models; other providers cache automatically.
    """
    out = list(messages)
    if not out:
        return out
    for i in {0, len(out) - 1}:
        message = out[i]
        content = message.get("content")
        if isinstance(content, str) and content:
            out[i] = {
                **message,
                "content": [{
                    "type": "text",
                    "text": content,
                    "cache_control": {"type": "ephemeral"},
                }],
            }
        else:
            out[i] = {**message, "cache_control": {"type": "ephemeral"}}
    return out


def _failure(message: str, context_overflow: bool = False) -> dict[str, Any]:
    return {
        "ok": False,
        "content": "",
        "tool_calls": [],
        "finish_reason": None,
        "input_tokens": 0,
        "output_tokens": 0,
        "cached_tokens": 0,
        "error": message,
        "context_overflow": context_overflow,
    }
