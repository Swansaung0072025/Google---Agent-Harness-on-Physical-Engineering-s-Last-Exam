"""Proof-carrying execution record for the PLE engineering harness.

Every consequential action produces inspectable evidence: SHA-256 content
hashes of files read/written, tool call records with exit codes, model call
records with token counts, and verification results. The model's "done"
message is never treated as proof of completion — only verified evidence is.

Records are safe metadata only: no task content, no engineering answers,
no secrets. SHA-256 hashes refer to file contents that live inside the
task container (ephemeral), not copied here.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolEvidence:
    tool: str
    args_hash: str  # SHA-256 of serialized args (not content)
    result_hash: str | None  # SHA-256 of result summary
    exit_code: int | None
    ok: bool
    duration_sec: float
    error: str | None = None


@dataclass
class ModelCallEvidence:
    call_index: int
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    latency_sec: float
    ok: bool
    error: str | None = None
    finish_reason: str | None = None
    tool_calls_count: int = 0


@dataclass
class CompletionContract:
    """Final contract returned by the orchestrator for a task.

    Status values: proposed / executed / verified / rejected / awaiting_approval / failed
    """
    task_id: str
    status: str
    work_completed: str
    tools_used: list[str] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    validation: dict[str, Any] = field(default_factory=dict)
    limitations: list[str] = field(default_factory=list)
    failure_details: str | None = None
    next_action: str | None = None
    timestamp: float = field(default_factory=time.monotonic)


class ProofCarryingRecorder:
    """Records all evidence for a task execution.

    Generator (orchestrator) records actions; an independent verifier
    (verification engine) validates them. The two are distinct.
    """

    def __init__(self, task_id: str):
        self.task_id = task_id
        self.tool_evidence: list[ToolEvidence] = []
        self.model_calls: list[ModelCallEvidence] = []
        self.files_read: dict[str, str] = {}  # path -> SHA-256
        self.files_written: dict[str, str] = {}  # path -> SHA-256
        self.verification_results: dict[str, Any] = {}
        self.start_time: float = time.monotonic()

    def record_tool(
        self,
        tool: str,
        args: dict[str, Any],
        result: dict[str, Any] | None,
        exit_code: int | None,
        ok: bool,
        duration_sec: float,
        error: str | None = None,
    ) -> ToolEvidence:
        args_serialized = json.dumps(args, sort_keys=True).encode()
        args_hash = hashlib.sha256(args_serialized).hexdigest()[:16]
        result_hash = None
        if result is not None:
            result_serialized = json.dumps(result, sort_keys=True).encode()
            result_hash = hashlib.sha256(result_serialized).hexdigest()[:16]
        evidence = ToolEvidence(
            tool=tool,
            args_hash=args_hash,
            result_hash=result_hash,
            exit_code=exit_code,
            ok=ok,
            duration_sec=duration_sec,
            error=error,
        )
        self.tool_evidence.append(evidence)
        return evidence

    def record_model_call(
        self,
        call_index: int,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cache_read_tokens: int,
        latency_sec: float,
        ok: bool,
        error: str | None = None,
        finish_reason: str | None = None,
        tool_calls_count: int = 0,
    ) -> ModelCallEvidence:
        evidence = ModelCallEvidence(
            call_index=call_index,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_tokens=cache_read_tokens,
            latency_sec=latency_sec,
            ok=ok,
            error=error,
            finish_reason=finish_reason,
            tool_calls_count=tool_calls_count,
        )
        self.model_calls.append(evidence)
        return evidence

    def record_file_read(self, path: str, content_hash: str | None) -> None:
        self.files_read[path] = content_hash or "unreadable"

    def record_file_written(self, path: str, content_hash: str | None) -> None:
        self.files_written[path] = content_hash or "empty"

    def record_verification(self, category: str, result: dict[str, Any]) -> None:
        self.verification_results[category] = result

    def build_completion_contract(
        self,
        status: str,
        work_completed: str,
        limitations: list[str] | None = None,
        failure_details: str | None = None,
        next_action: str | None = None,
    ) -> CompletionContract:
        tools_used = sorted({e.tool for e in self.tool_evidence})
        evidence = [
            {
                "type": "tool_call",
                "tool": e.tool,
                "args_hash": e.args_hash,
                "result_hash": e.result_hash,
                "exit_code": e.exit_code,
                "ok": e.ok,
                "duration_sec": e.duration_sec,
            }
            for e in self.tool_evidence
        ]
        validation = {
            "model_calls": len(self.model_calls),
            "model_calls_ok": sum(1 for m in self.model_calls if m.ok),
            "files_read": len(self.files_read),
            "files_written": len(self.files_written),
            "verification_categories": list(self.verification_results.keys()),
            "elapsed_sec": round(time.monotonic() - self.start_time, 2),
        }
        return CompletionContract(
            task_id=self.task_id,
            status=status,
            work_completed=work_completed,
            tools_used=tools_used,
            evidence=evidence,
            validation=validation,
            limitations=limitations or [],
            failure_details=failure_details,
            next_action=next_action,
        )

    def summary(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "tool_calls": len(self.tool_evidence),
            "tool_calls_ok": sum(1 for e in self.tool_evidence if e.ok),
            "model_calls": len(self.model_calls),
            "model_calls_ok": sum(1 for m in self.model_calls if m.ok),
            "files_read": len(self.files_read),
            "files_written": len(self.files_written),
            "verification_categories": list(self.verification_results.keys()),
            "elapsed_sec": round(time.monotonic() - self.start_time, 2),
        }


def sha256_of_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def sha256_of_file(path: str) -> str | None:
    try:
        import pathlib

        return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
    except Exception:
        return None
