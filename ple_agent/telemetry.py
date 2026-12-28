"""Telemetry: model calls, tokens, runtime, failures, and tool usage.

All counters are safe metadata only — no task content, no secrets, no
engineering answers are ever recorded here.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CallRecord:
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    latency_sec: float = 0.0
    ok: bool = True
    error: str = ""


@dataclass
class Telemetry:
    """Accumulates per-task and cumulative telemetry for the writeup."""

    calls: list[CallRecord] = field(default_factory=list)
    tool_calls: int = 0
    exec_calls: int = 0
    read_file_calls: int = 0
    write_file_calls: int = 0
    http_calls: int = 0
    retries: int = 0
    failures: list[dict[str, Any]] = field(default_factory=list)
    start_time: float = field(default_factory=time.monotonic)

    def record_call(self, record: CallRecord) -> None:
        # A failed final call is not a retry. Retries are counted by the model
        # client when it actually retries; counting failures here double-counts.
        self.calls.append(record)

    def record_failure(self, category: str, detail: str) -> None:
        self.failures.append(
            {"category": category, "detail": detail, "t": time.monotonic() - self.start_time}
        )

    @property
    def elapsed_sec(self) -> float:
        return time.monotonic() - self.start_time

    @property
    def total_input_tokens(self) -> int:
        return sum(c.input_tokens for c in self.calls)

    @property
    def total_output_tokens(self) -> int:
        return sum(c.output_tokens for c in self.calls)

    @property
    def total_cache_read_tokens(self) -> int:
        return sum(c.cache_read_tokens for c in self.calls)

    @property
    def total_calls(self) -> int:
        return len(self.calls)

    @property
    def success_rate(self) -> float:
        if not self.calls:
            return 1.0
        return sum(1 for c in self.calls if c.ok) / len(self.calls)

    def summary(self) -> dict[str, Any]:
        return {
            "model_calls": self.total_calls,
            "input_tokens": self.total_input_tokens,
            "output_tokens": self.total_output_tokens,
            "cache_read_tokens": self.total_cache_read_tokens,
            "tool_calls": self.tool_calls,
            "exec_calls": self.exec_calls,
            "read_file_calls": self.read_file_calls,
            "write_file_calls": self.write_file_calls,
            "http_calls": self.http_calls,
            "retries": self.retries,
            "failures": len(self.failures),
            "success_rate": round(self.success_rate, 4),
            "elapsed_sec": round(self.elapsed_sec, 2),
        }
