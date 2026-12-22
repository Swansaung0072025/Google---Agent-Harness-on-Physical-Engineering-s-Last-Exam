"""Mock model server for testing the harness infrastructure without a real model endpoint.

Returns canned responses so you can verify the full pipeline (Docker build,
WebSocket protocol, task execution, deliverable creation, verification) works
before connecting a real model. NOT for submission — replace with a real model
endpoint for actual benchmark runs.
"""

from __future__ import annotations

import asyncio
import json
import logging
from aiohttp import web

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("mock-model")

# Canned responses for different types of requests
RESPONSES = {
    "task_understanding": json.dumps({
        "objective": "Complete the engineering task by reading project files, performing calculations, and writing deliverables.",
        "deliverables": [{"path": "/app/output/report.md", "format": "md"}],
        "output_paths": ["/app/output/report.md"],
        "discipline": "structural",
        "constraints": [],
        "standards": [],
        "time_limit_sec": None,
    }),
    "execution": "I have read the project files and performed the required engineering calculations. All deliverables have been written to /app/output/report.md. Key results: capacity check passed, deflection within limits, all constraints satisfied.",
}

async def handle(request):
    body = await request.json()
    messages = body.get("messages", [])
    
    # Determine which phase we're in based on the last user message
    last_user = ""
    for m in reversed(messages):
        if m.get("role") == "user":
            last_user = m.get("content", "")
            break
    
    if "TASK INSTRUCTION" in last_user or "task instruction" in last_user.lower():
        content = RESPONSES["task_understanding"]
    elif "TASK:" in last_user or "PROJECT FILES" in last_user:
        content = RESPONSES["execution"]
    else:
        content = "Task processing complete. All deliverables have been created and verified."
    
    return web.json_response({
        "id": "chatcmpl-mock",
        "object": "chat.completion",
        "model": body.get("model", "mock-model"),
        "choices": [{
            "index": 0,
            "message": {"role": "assistant", "content": content},
            "finish_reason": "stop",
        }],
        "usage": {
            "prompt_tokens": 100,
            "completion_tokens": 50,
            "total_tokens": 150,
        },
    })


async def main():
    app = web.Application()
    app.router.add_post("/v1/chat/completions", handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", 11434)
    await site.start()
    log.info("Mock model server running on http://0.0.0.0:11434")
    
    # Run forever
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
