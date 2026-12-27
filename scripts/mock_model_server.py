#!/usr/bin/env python3
"""Mock OpenAI-compatible model server for harness plumbing tests.

Serves `POST /v1/chat/completions` with canned replies so the WebSocket
protocol, tool execution and deliverable checks can be exercised without a
real model. Standard library only.

    python scripts/mock_model_server.py --port 11434

Reply sequence per process:
  1. task-understanding JSON (a deliverable path taken from the instruction)
  2. one `bash` tool call that writes the deliverable
  3. a final summary with no tool calls

NOT for submission scoring: a real model is injected by the evaluator.
"""

from __future__ import annotations

import argparse
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_PATH = re.compile(r"(/[^\s\"'`]*\.(?:md|csv|json|txt|py|xlsx|dxf|pdf))")


def _deliverable_path(messages: list[dict]) -> str:
    for m in messages:
        content = m.get("content")
        if isinstance(content, str) and m.get("role") == "user":
            match = _PATH.search(content)
            if match:
                return match.group(1)
    return "/app/output/report.md"


class MockHandler(BaseHTTPRequestHandler):
    turns = 0
    lock = threading.Lock()

    def do_POST(self):  # noqa: N802 — stdlib naming
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            self._send(400, {"error": {"message": "invalid JSON"}})
            return

        messages = body.get("messages") or []
        with self.lock:
            MockHandler.turns += 1
            turn = MockHandler.turns

        path = _deliverable_path(messages)
        has_tools = bool(body.get("tools"))
        tool_seen = any(m.get("role") == "tool" for m in messages)

        if not has_tools or turn == 1:
            content = json.dumps({
                "objective": f"Write the required deliverable to {path}",
                "deliverables": [{"path": path, "format": path.rsplit(".", 1)[-1]}],
                "output_paths": [path],
                "discipline": "structural",
                "constraints": [],
                "standards": [],
                "time_limit_sec": None,
            })
            self._reply({"role": "assistant", "content": content}, "stop")
            return

        if not tool_seen:
            script = (
                "import pathlib\n"
                f"p = pathlib.Path({path!r})\n"
                "p.parent.mkdir(parents=True, exist_ok=True)\n"
                "p.write_text('# Report\\n\\nMock deliverable; replace with a real model run.\\n')\n"
                "print('wrote', p)\n"
            )
            self._reply(
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{
                        "id": f"call_{turn}",
                        "type": "function",
                        "function": {
                            "name": "bash",
                            "arguments": json.dumps(
                                {"command": f"python3 - <<'PY'\n{script}PY"}
                            ),
                        },
                    }],
                },
                "tool_calls",
            )
            return

        self._reply(
            {
                "role": "assistant",
                "content": f"Mock run complete. Deliverable written to {path}.",
            },
            "stop",
        )

    def _reply(self, message: dict, finish: str) -> None:
        self._send(200, {
            "id": "chatcmpl-mock",
            "object": "chat.completion",
            "model": "mock-model",
            "choices": [{"index": 0, "message": message, "finish_reason": finish}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
        })

    def _send(self, status: int, payload: dict) -> None:
        raw = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):  # keep stdout clean
        return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=11434)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("0.0.0.0", args.port), MockHandler)
    print(f"mock model server on http://0.0.0.0:{args.port}/v1", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
