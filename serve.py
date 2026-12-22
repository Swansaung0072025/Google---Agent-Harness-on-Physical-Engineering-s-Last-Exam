#!/usr/bin/env python3
"""PLE engineering-agent harness WebSocket server.

Implements the official serve protocol (docs/protocol.md, version 1) using
taskbridge.py. For each task connection it runs the 8-phase engineering
execution loop defined in ple_agent/orchestrator.py, then sends `done`.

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

import asyncio
import json
import logging
import os
import sys
import traceback
from pathlib import Path

import taskbridge

# Make the ple_agent package importable when run as `python {src}/serve.py`.
SRC = Path(__file__).resolve().parent
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
# Make prompts package importable (engineering_prompts.py lives there).
PROMPTS_DIR = SRC / "prompts"
if str(PROMPTS_DIR) not in sys.path:
    sys.path.insert(0, str(PROMPTS_DIR))

from ple_agent.orchestrator import EngineeringOrchestrator  # noqa: E402
from ple_agent.telemetry import Telemetry  # noqa: E402

logging.basicConfig(
    level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("ple-harness")

MODEL = os.environ.get("MODEL_NAME", "unknown")
WRAP_UP_SEC = 240
MAX_NUDGES = 3


def build_system_prompt(workdir: str) -> str:
    return (
        "You are an autonomous engineering agent running inside a Linux task "
        "container with no internet access. Your tools act inside the container "
        f"and bash starts in {workdir}. "
        "Your job is to solve a real-world engineering task: read the task and "
        "the project files it points to, perform deterministic calculations with "
        "code (not by hand), apply the relevant engineering standards, generate "
        "every deliverable exactly where and in the format the task asks, then "
        "independently verify your calculations, geometry, constraints, and output "
        "files before finishing. When you are done, reply without calling a tool: "
        "a short summary of each deliverable, where it lives, and the key results. "
        "Never hardcode an answer; always derive it from the project evidence. "
        "If information is missing or documents conflict, say so explicitly rather "
        "than guessing."
    )


async def solve(session: taskbridge.Session) -> str:
    """Run one task session through the engineering execution loop."""
    orchestrator = EngineeringOrchestrator(
        model=MODEL,
        session=session,
    )
    try:
        final = await orchestrator.run(session.instruction)
        return final
    except taskbridge.Cancelled:
        log.info("Task %s cancelled; sending done with partial results", session.task.get("session"))
        return (
            session.final_message
            or "Task was cancelled before completion. Partial deliverables, if any, "
            "are in the task container."
        )
    except Exception as exc:  # noqa: BLE001 — any failure still ends with done
        log.exception("Harness failed on task %s", session.task.get("session"))
        session.log(f"harness error: {exc}")
        traceback_text = traceback.format_exc()
        session.log(traceback_text[-4000:])
        return (
            session.final_message
            or f"Harness failed before completion: {exc}. "
            "Any deliverables already written are in the task container."
        )


async def session_handler(ws, path):  # noqa: ARG001 — websockets passes path
    """Handle one WebSocket connection: one task per connection."""
    try:
        task_raw = await ws.recv()
        task = json.loads(task_raw)
    except (json.JSONDecodeError, ValueError) as exc:
        log.error("Failed to parse initial task message: %s", exc)
        return

    session_id = task.get("session", "unknown")
    log.info("New task session: %s", session_id)

    session = taskbridge.Session(ws, task)
    session.telemetry = Telemetry()

    # Announce that we are working.
    await session.log(f"PLE engineering harness starting (model={MODEL})")
    await session.log(f"Instruction: {session.instruction[:500]}")

    final_message = await solve(session)

    # Ensure the final message fits in one frame.
    if len(final_message) > taskbridge.MAX_FINAL_CHARS:
        final_message = final_message[: taskbridge.MAX_FINAL_CHARS] + "\n[... truncated]"

    await session.log("Sending done.")
    await ws.send(
        json.dumps({"type": "done", "final_message": final_message})
    )
    log.info("Task session %s completed", session_id)


def main() -> None:
    port = int(os.environ["PORT"])
    log.info("Starting PLE engineering harness on 0.0.0.0:%s (model=%s)", port, MODEL)

    async def _run() -> None:
        import websockets  # noqa: WPS433

        async def handler(ws):
            await session_handler(ws, None)

        async with websockets.serve(
            handler, "0.0.0.0", port, max_size=16 * 2**20, ping_interval=None
        ):
            await asyncio.Future()  # run forever

    try:
        asyncio.run(_run())
    except KeyboardInterrupt:
        log.info("Shutting down.")


if __name__ == "__main__":
    main()
