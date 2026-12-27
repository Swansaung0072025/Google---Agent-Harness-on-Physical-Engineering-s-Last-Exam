#!/usr/bin/env python3
"""Local end-to-end smoke test for the PLE harness.

Starts three parts on this machine:
  1. a fake OpenAI-compatible model server (stdlib, no network),
  2. serve.py with MODEL_BASE_URL pointing at it,
  3. a fake evaluator that speaks the serve protocol and runs the container
     requests it receives inside a temporary project directory.

It then asserts that the harness sent `done` with a final message and that the
deliverable the fake model asked for exists. Use it before any submission:

    python scripts/smoke_local.py
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SRC))

MODEL_PORT = 18911
HARNESS_PORT = 18912


class ModelHandler(BaseHTTPRequestHandler):
    """A scripted chat-completions endpoint that requests one tool call."""

    turns = 0
    deliverable = ""

    def do_POST(self):  # noqa: N802 — stdlib naming
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        messages = body.get("messages", [])
        ModelHandler.turns += 1
        if os.environ.get("SMOKE_DEBUG"):
            print(
                f"[model] turn={ModelHandler.turns} roles="
                f"{[m.get('role') for m in messages]} tools={'tools' in body}",
                flush=True,
            )

        if ModelHandler.turns == 1:
            content = json.dumps({
                "objective": f"Write the report at {ModelHandler.deliverable}",
                "deliverables": [
                    {"path": ModelHandler.deliverable, "format": "md"}
                ],
                "output_paths": [ModelHandler.deliverable],
                "discipline": "structural",
                "constraints": ["State the utilization ratio"],
                "standards": ["AISC 360"],
                "time_limit_sec": None,
            })
            message = {"role": "assistant", "content": content}
            finish = "stop"
        elif not any(m.get("role") == "tool" for m in messages):
            message = {
                "role": "assistant",
                "content": None,
                "tool_calls": [{
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": "write_file",
                        "arguments": json.dumps({
                            "path": ModelHandler.deliverable,
                            "content": "# Report\n\nCapacity 90 kip, utilization 0.50 (Pass).\n",
                        }),
                    },
                }],
            }
            finish = "tool_calls"
        else:
            message = {
                "role": "assistant",
                "content": "Wrote the report; capacity 90 kip, utilization 0.50.",
            }
            finish = "stop"

        payload = json.dumps({
            "id": "chatcmpl-smoke",
            "object": "chat.completion",
            "model": body.get("model", "smoke"),
            "choices": [{"index": 0, "message": message, "finish_reason": finish}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):  # silence the default stderr noise
        return


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def _fake_evaluator(uri: str, workdir: Path) -> dict:
    import websockets

    task = {
        "type": "task",
        "session": "smoke-001",
        "instruction": (
            "Read notes.md and write the engineering report to "
            f"{workdir / 'out' / 'report.md'}."
        ),
        "workdir": str(workdir),
        "limits": {"agent_timeout_sec": 7200, "exec_timeout_sec": 60},
    }

    async with websockets.connect(uri, max_size=32 << 20) as ws:
        await ws.send(json.dumps(task))
        seen = {"logs": 0, "usage": 0}
        seen["requests"] = []
        seen["exec_commands"] = []
        seen["write_paths"] = []
        while True:
            frame = json.loads(await asyncio.wait_for(ws.recv(), 180))
            kind = frame.get("type")
            if kind == "done":
                return {"final_message": frame.get("final_message", ""), **seen}
            if kind == "error":
                raise RuntimeError(f"harness error frame: {frame}")
            if kind in ("log", "usage"):
                seen["logs" if kind == "log" else "usage"] += 1
                continue
            seen[kind] = seen.get(kind, 0) + 1
            if kind == "exec":
                seen["exec_commands"].append(frame.get("command"))
            if kind == "write_file":
                seen["write_paths"].append(frame.get("path"))
            result = _container_request(frame, workdir)
            if not result.get("ok", True):
                print(f"container {kind} failed: {result.get('error')}")
            await ws.send(json.dumps(result))


def _container_request(frame: dict, workdir: Path) -> dict:
    rid, kind = frame.get("id"), frame.get("type")
    if kind == "exec":
        proc = subprocess.run(
            ["bash", "-c", frame.get("command", "")],
            cwd=workdir, capture_output=True, text=True, timeout=60,
        )
        return {
            "type": "result", "id": rid, "ok": True,
            "exit_code": proc.returncode,
            "output": (proc.stdout + proc.stderr)[:200_000],
            "truncated": False, "timed_out": False,
        }
    if kind == "read_file":
        p = _resolve(frame.get("path", ""), workdir)
        if not p.is_file():
            return {"type": "result", "id": rid, "ok": False, "error": "no such file"}
        data = p.read_bytes()
        return {
            "type": "result", "id": rid, "ok": True,
            "content_b64": base64.b64encode(data).decode(),
            "size": len(data), "truncated": False,
        }
    if kind == "write_file":
        p = _resolve(frame.get("path", ""), workdir)
        p.parent.mkdir(parents=True, exist_ok=True)
        raw = base64.b64decode(frame.get("content_b64") or "")
        with p.open("ab" if frame.get("append") else "wb") as fh:
            fh.write(raw)
        return {"type": "result", "id": rid, "ok": True, "size": p.stat().st_size}
    return {"type": "result", "id": rid, "ok": False, "error": f"unsupported {kind}"}


def _resolve(path: str, workdir: Path) -> Path:
    p = Path(path)
    return p if p.is_absolute() else workdir / p


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp)
        (workdir / "notes.md").write_text("Design load 45 kip. Span 240 in.\n")
        ModelHandler.turns = 0
        ModelHandler.deliverable = str(workdir / "out" / "report.md")

        model_port = _free_port()
        harness_port = _free_port()
        server = ThreadingHTTPServer(("127.0.0.1", model_port), ModelHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()

        env = {
            **os.environ,
            "PORT": str(harness_port),
            "MODEL_NAME": "smoke-model",
            "MODEL_BASE_URL": f"http://127.0.0.1:{model_port}/v1",
            "MODEL_API_KEY": "smoke",
            "REASONING_EFFORT": "none",
            "LOG_LEVEL": "WARNING",
            "PYTHONUNBUFFERED": "1",
        }
        proc = subprocess.Popen(
            [sys.executable, str(SRC / "serve.py")], env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        uri = f"ws://127.0.0.1:{harness_port}"
        try:
            deadline = time.time() + 60
            while time.time() < deadline:
                with socket.socket() as s:
                    if s.connect_ex(("127.0.0.1", harness_port)) == 0:
                        break
                time.sleep(0.2)
            else:
                print("FAIL: serve.py never bound the port")
                print(proc.communicate(timeout=10)[1][-3000:])
                return 1

            outcome = asyncio.run(_fake_evaluator(uri, workdir))
        finally:
            proc.terminate()
            try:
                _, stderr = proc.communicate(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                _, stderr = proc.communicate()
            server.shutdown()

        deliverable = workdir / "out" / "report.md"
        checks = {
            "done frame received": bool(outcome.get("final_message")),
            "deliverable written by the tool loop": deliverable.is_file(),
            "deliverable content correct": deliverable.is_file()
            and "90 kip" in deliverable.read_text(),
            "progress logs sent to evaluator": outcome.get("logs", 0) > 0,
            "token usage reported": outcome.get("usage", 0) > 0,
        }
        for name, ok in checks.items():
            print(f"{'PASS' if ok else 'FAIL'}: {name}")
        if not all(checks.values()):
            print("container writes:", outcome.get("write_paths"))
            print("container execs:", outcome.get("exec_commands"))
            print("final message:", outcome.get("final_message"))
        if not all(checks.values()):
            print("--- serve.py stderr ---")
            print(stderr[-4000:])
            return 1
        print("\nFinal message from the harness:\n" + outcome["final_message"][:800])
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
