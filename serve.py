#!/usr/bin/env python3
"""PLE engineering-agent harness WebSocket server.

Implements the official serve protocol (docs/protocol.md, version 1) through
taskbridge.py. taskbridge owns the socket, the reader task, cancellation and
the `done` frame; this file supplies the per-task handler that runs the
8-phase engineering execution loop in ple_agent/orchestrator.py.

Environment variables (injected by the evaluator or set locally):
  MODEL_NAME, MODEL_BASE_URL, MODEL_API_KEY        model to call
  OPENAI_BASE_URL, OPENAI_API_KEY                   OpenAI-compatible alias
  ANTHROPIC_BASE_URL, ANTHROPIC_API_KEY             Claude models
  GOOGLE_GEMINI_BASE_URL, GEMINI_API_KEY            Gemini models
  PORT                                              WebSocket listen port
  REASONING_EFFORT, MAX_OUTPUT_TOKENS               generation controls
  LOG_LEVEL                                         logging verbosity
"""

from __future__ import annotations

import contextlib
import logging
import os
import sys
import traceback
from pathlib import Path

import taskbridge

SRC = Path(__file__).resolve().parent
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from ple_agent.orchestrator import EngineeringOrchestrator  # noqa: E402
from ple_agent.telemetry import Telemetry  # noqa: E402

logging.basicConfig(
    level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("ple-harness")

MODEL = os.environ.get("MODEL_NAME", "unknown")


async def solve(session: taskbridge.Session) -> str:
    """Run one task session through the engineering execution loop."""
    session.telemetry = Telemetry()
    await session.log(f"PLE engineering harness starting (model={MODEL})")
    await session.log(f"Instruction: {session.instruction[:500]}")

    orchestrator = EngineeringOrchestrator(model=MODEL, session=session)
    try:
        return await orchestrator.run(session.instruction)
    except taskbridge.Cancelled:
        log.info("Task cancelled; sending done with partial results")
        return (
            session.final_message
            or "Task was cancelled before completion. Partial deliverables, if any, "
            "are in the task container."
        )
    except Exception as exc:  # noqa: BLE001 — any failure still ends with done
        log.exception("Harness failed on task")
        with contextlib.suppress(Exception):
            await session.log(f"harness error: {exc}")
            await session.log(traceback.format_exc()[-4000:])
        return (
            session.final_message
            or f"Harness failed before completion: {exc}. "
            "Any deliverables already written are in the task container."
        )


def main() -> None:
    log.info("Starting PLE engineering harness (model=%s)", MODEL)
    # taskbridge.run starts the reader task, handles cancel, and sends `done`.
    taskbridge.run(solve)


if __name__ == "__main__":
    main()
