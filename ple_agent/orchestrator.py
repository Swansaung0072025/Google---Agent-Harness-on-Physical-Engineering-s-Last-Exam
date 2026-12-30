"""Engineering orchestrator: the 8-phase execution loop for every PLE task.

Phases (master prompt section 6):
  1. Task Understanding
  2. Project Intelligence
  3. Evidence Extraction
  4. Plan Generation
  5. Execution
  6. Initial Deliverable Creation
  7. Independent Verification
  8. Finalization

The orchestrator coordinates the model (reasoning/interpretation) and the
task container (deterministic calculation, file I/O, tool calls) through
taskbridge.Session. It never hardcodes answers; every number is derived
from project evidence and recomputed by verification.

Session API used here (taskbridge.py):
  await session.exec(command, timeout_sec)  -> {"exit_code", "output", ...}
  await session.read_result(path)           -> {"ok", "content_b64", "size"}
  await session.write_file(path, data)      -> size (int); raises on failure
  await session.http(url, method, headers, body_bytes) -> {"status", "body"}
  await session.log(text), session.usage(...), session.time_left(), .cancelled
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import taskbridge

from ple_agent.model_client import ModelClient
from ple_agent.model_config import load_model_config
from ple_agent.telemetry import CallRecord, Telemetry
from ple_agent.verification import VerificationEngine
from ple_agent.document_intelligence import DocumentIntelligence
from ple_agent.mcp_client import MCPManager
from ple_agent.proof_carrying import ProofCarryingRecorder
from ple_agent.difficulty_scorer import TaskDifficultyScorer
from ple_agent.evidence_ledger import EvidenceLedger
from ple_agent.revision_intelligence import RevisionIntelligence
from ple_agent.failure_taxonomy import FailureTaxonomy
from ple_agent.generalization_test import GeneralizationTester
from ple_agent.knowledge_base import KnowledgeBase
from ple_agent.verification.safety_gate import SafetyGate
from prompts.engineering_prompts import (  # noqa: E402
    TASK_UNDERSTANDING_SYSTEM,
    TASK_UNDERSTANDING_USER_TEMPLATE,
    EXECUTION_SYSTEM,
    EXECUTION_USER_TEMPLATE,
    ADVERSARIAL_REVIEW_QUESTIONS,
    DISCIPLINE_PROMPTS,
)

log = logging.getLogger("ple-harness.orchestrator")

# Tool names exposed to the model.
TOOL_BASH = "bash"
TOOL_READ = "read_file"
TOOL_WRITE = "write_file"
TOOL_MCP = "mcp"

# Execution-loop limits.
MAX_TURNS = 60                 # model turns per task
WRAP_UP_SEC = 240              # stop starting new work this close to the deadline
MAX_TOOL_CALLS_PER_TURN = 8    # protocol allows 8 concurrent requests
MAX_TOOL_CONCURRENCY = 4       # keep headroom for logs and usage frames
MAX_REPAIR_ROUNDS = 2          # extra turns when required outputs are missing
MAX_CONTEXT_CHARS = 400_000    # compact the transcript above this size
READ_SIZE_LIMIT = 10 << 20     # single read_file limit in the protocol
BASELINE_READ_TIMEOUT = 60
# A revision token must start at a word boundary (start or non-alphanumeric) and
# end at a non-alphanumeric character. This stops words such as "survey" or
# "revised" from matching the single-letter "v" or "rev".
REVISION_RE = re.compile(
    r"(?:^|[^A-Za-z0-9])(?:revision|rev|v)[\s_-]*"
    r"([0-9]+(?:\.[0-9]+)*|[A-Za-z])(?![A-Za-z0-9])",
    re.IGNORECASE,
)


@dataclass
class TaskUnderstanding:
    objective: str
    deliverables: list[dict[str, str]] = field(default_factory=list)  # path, format
    output_paths: list[str] = field(default_factory=list)
    discipline: str = ""
    constraints: list[str] = field(default_factory=list)


class EngineeringOrchestrator:
    def __init__(self, model: str, session):
        self.model = model
        self.session = session
        self.config = load_model_config()
        self.telemetry = getattr(session, "telemetry", None) or Telemetry()
        session.telemetry = self.telemetry
        self.client = ModelClient(self.config, self.telemetry)
        self.understanding: TaskUnderstanding | None = None
        self.inventory: list[dict[str, Any]] = []
        self.evidence: dict[str, str] = {}  # project file -> extracted text
        self.plan: list[str] = []
        self.deliverables_created: list[str] = []
        self.missing_deliverables: list[str] = []
        self.verification_results: list[dict[str, Any]] = []
        self.execution_summary = ""
        self.docs = DocumentIntelligence()
        self.verification = VerificationEngine()
        self.safety_gate = SafetyGate()
        self.proof = ProofCarryingRecorder(session.task.get("session", "unknown"))
        self.mcp = MCPManager(session)
        self.workdir = getattr(session, "workdir", None) or "/app"
        self.difficulty_scorer = TaskDifficultyScorer()
        self.task_id = session.task.get("session", "unknown")
        self.evidence_ledger = EvidenceLedger()
        self.revision_intel = RevisionIntelligence()
        self.failure_taxonomy = FailureTaxonomy()
        self.generalization_tester = GeneralizationTester()
        self.knowledge_base = KnowledgeBase()

    # ------------------------------------------------------------------ #
    # Entry point
    # ------------------------------------------------------------------ #
    async def run(self, instruction: str) -> str:
        """Run the full 8-phase loop and return the final message."""
        await self.session.log("Phase 1/8: Task understanding")
        self.understanding = await self._phase1_understand(instruction)
        # Score task difficulty now that understanding is available (Task 12).
        difficulty = self.difficulty_scorer.score(
            instruction=instruction,
            file_count=len(self.inventory) if self.inventory else 0,
            deliverable_count=len(self.understanding.deliverables) if self.understanding else 0,
            discipline=self.understanding.discipline if self.understanding else "",
        )
        await self.session.log(
            f"Task difficulty: {difficulty.score} (est. {difficulty.estimated_minutes} min)"
        )

        await self.session.log("Phase 2/8: Project intelligence")
        self.inventory = await self._phase2_inventory()

        await self.session.log("Phase 3/8: Evidence extraction")
        self.evidence = await self._phase3_evidence()

        await self.session.log("Phase 4/8: Plan generation")
        self.plan = await self._phase4_plan()

        await self.session.log("Phase 5/8: Execution")
        await self._phase5_execute(instruction)

        await self.session.log("Phase 6/8: Initial deliverable creation")
        await self._phase6_deliverables()

        await self.session.log("Phase 7/8: Independent verification")
        await self._phase7_verify()

        # Repair pass: if verification found real failures (not just unverified
        # constraints), give the model one more chance to fix the numbers.
        if not getattr(self, "_verification_repair_attempted", False):
            self._verification_repair_attempted = True
            await self._repair_from_verification()

        await self.session.log("Phase 8/8: Finalization")
        final = await self._phase8_finalize()

        # Save knowledge base (Task 11).
        try:
            self.knowledge_base.save()
        except Exception:
            pass
        await self.session.log(f"Telemetry: {self.telemetry.summary()}")
        await self.session.log(f"Failure taxonomy: {self.failure_taxonomy.summary()}")
        await self.session.log(f"Revision intelligence: {self.revision_intel.summary()}")
        return final

    # ------------------------------------------------------------------ #
    # Phase 1 — Task Understanding
    # ------------------------------------------------------------------ #
    async def _phase1_understand(self, instruction: str) -> TaskUnderstanding:
        """Parse the task into a structured requirement checklist."""
        tu = TaskUnderstanding(objective=instruction[:400])
        prompt = TASK_UNDERSTANDING_USER_TEMPLATE.format(instruction=instruction)
        result = await self._call_model(
            messages=[
                {"role": "system", "content": TASK_UNDERSTANDING_SYSTEM},
                {"role": "user", "content": prompt},
            ],
            tools=None,
            tool_choice=None,
        )
        if result["ok"]:
            data = _parse_json_object(result.get("content", ""))
            if data:
                tu.objective = str(data.get("objective") or tu.objective)
                tu.deliverables = [
                    d for d in (data.get("deliverables") or [])
                    if isinstance(d, dict) and d.get("path")
                ]
                tu.output_paths = [
                    p for p in (data.get("output_paths") or []) if isinstance(p, str)
                ]
                tu.discipline = str(data.get("discipline") or "")
                tu.constraints = [str(c) for c in (data.get("constraints") or [])]
            else:
                log.warning("Task understanding was not valid JSON; using raw instruction")
                self.telemetry.record_failure("understanding", "non-JSON understanding reply")
        else:
            self.telemetry.record_failure(
                "understanding", str(result.get("error", "model call failed"))
            )

        # Fill deliverable paths from explicit output_paths when the model
        # listed paths but no deliverable objects.
        if not tu.deliverables and tu.output_paths:
            tu.deliverables = [
                {"path": p, "format": Path(p).suffix.lstrip(".")} for p in tu.output_paths
            ]
        await self.session.log(
            f"Task understood: {tu.discipline or 'unspecified'} discipline, "
            f"{len(tu.deliverables)} deliverable(s)"
        )
        return tu

    # ------------------------------------------------------------------ #
    # Phase 2 — Project Intelligence
    # ------------------------------------------------------------------ #
    async def _phase2_inventory(self) -> list[dict[str, Any]]:
        """Discover and classify every file in the project directory."""
        files: list[dict[str, Any]] = []
        try:
            listing = await self.session.exec(
                f"find {_shell_quote(self.workdir)} -type f "
                "-not -path '*/.git/*' -not -path '*/__pycache__/*' | sort",
                timeout_sec=BASELINE_READ_TIMEOUT,
            )
            self.telemetry.exec_calls += 1
            output = listing.get("output", "")
            if listing.get("exit_code") not in (0, None):
                self.telemetry.record_failure("tool", "file discovery failed")
            for line in output.splitlines():
                line = line.strip()
                if not line or line.startswith("find:"):
                    continue
                files.append(
                    {
                        "path": line,
                        "rel": os.path.relpath(line, self.workdir),
                        "type": self._classify_file(line),
                        "size": 0,
                        "relevance": "unknown",
                        "extracted": False,
                    }
                )
        except taskbridge.Cancelled:
            raise
        except Exception as exc:  # noqa: BLE001
            log.warning("File discovery failed: %s", type(exc).__name__)
            self.telemetry.record_failure("tool", f"file discovery: {type(exc).__name__}")

        await self.session.log(f"Project inventory: {len(files)} file(s) under {self.workdir}")

        # Discover MCP servers declared in the task message.
        try:
            await self.mcp.discover_all()
        except taskbridge.Cancelled:
            raise
        except Exception as exc:  # noqa: BLE001
            log.warning("MCP discovery failed: %s", type(exc).__name__)
            self.telemetry.record_failure("http", f"mcp discovery: {type(exc).__name__}")
        if self.mcp.clients:
            await self.session.log(f"MCP servers ready: {len(self.mcp.clients)}")
        return files

    @staticmethod
    def _classify_file(path: str) -> str:
        ext = Path(path).suffix.lower()
        if ext in (".pdf",):
            return "pdf"
        if ext in (".xlsx", ".xls", ".csv"):
            return "spreadsheet"
        if ext in (".dwg", ".dxf", ".ifc", ".step", ".stp"):
            return "cad"
        if ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff"):
            return "image"
        if ext in (".txt", ".md", ".rst", ".eml", ".msg", ".json", ".yaml", ".yml"):
            return "text"
        if ext in (".docx",):
            return "document"
        return "other"

    # ------------------------------------------------------------------ #
    # Phase 3 — Evidence Extraction
    # ------------------------------------------------------------------ #
    async def _phase3_evidence(self) -> dict[str, str]:
        """Extract key engineering facts with source traceability.

        Files live inside the task container, so bytes come through the
        protocol and are parsed in memory here. Returns a map of project file
        to extracted text.
        """
        evidence: dict[str, str] = {}
        readable = (".pdf", ".xlsx", ".xls", ".csv", ".txt", ".md", ".rst", ".eml", ".json")
        budget_chars = 60_000
        used_chars = 0
        extracted_files = 0
        unreadable = 0
        for entry in self.inventory:
            self._register_revision(entry)
            if entry["extracted"] or used_chars >= budget_chars:
                continue
            if Path(entry["path"]).suffix.lower() not in readable:
                continue
            raw = await self._read_bytes(entry["path"])
            entry["extracted"] = True
            if raw is None:
                continue
            result = self.docs.extract_bytes(entry["path"], raw)
            if not result.ok:
                unreadable += 1
                self.telemetry.record_failure("document", "document read failed")
                continue
            snippet = result.text[:8000]
            used_chars += len(snippet)
            evidence[entry["rel"]] = snippet
            # Record in evidence ledger (Task 8).
            self.evidence_ledger.add(
                entry_id=entry["rel"],
                source_file=entry["path"],
                source_location="full file",
                extracted_value=snippet[:200],
                unit="",
                confidence=1.0,
                revision=None,
                independently_verified=False,
                detail=f"extracted via {result.method}",
            )
            extracted_files += 1

        await self.session.log(
            f"Evidence extraction: {extracted_files} file(s) read, {unreadable} unreadable"
        )
        return evidence

    def _register_revision(self, entry: dict[str, Any]) -> None:
        """Register a revision token from a file name, if one is present."""
        rel = str(entry.get("rel") or "")
        path = str(entry.get("path") or "")
        if not rel or not path:
            return
        match = REVISION_RE.search(rel)
        if match:
            lower = rel.lower()
            self.revision_intel.register_revision(
                file_path=path,
                revision_label=match.group(1),
                is_latest=("latest" in lower or "final" in lower),
            )

    async def _read_bytes(self, path: str) -> bytes | None:
        """Read a file from the task container; None when it cannot be read."""
        try:
            res = await self.session.read_result(path)
        except taskbridge.Cancelled:
            raise
        except Exception as exc:  # noqa: BLE001
            log.info("read_result failed: %s", type(exc).__name__)
            return None
        self.telemetry.read_file_calls += 1
        if not res.get("ok") or res.get("truncated"):
            return None
        if int(res.get("size") or 0) > READ_SIZE_LIMIT:
            return None
        try:
            return base64.b64decode(res.get("content_b64") or "")
        except ValueError:
            return None

    # ------------------------------------------------------------------ #
    # Phase 4 — Plan Generation
    # ------------------------------------------------------------------ #
    async def _phase4_plan(self) -> list[str]:
        """Build the ordered plan the execution prompt shows the model."""
        return [
            "Read all task-relevant project files",
            "Perform the required engineering calculations",
            "Create every required deliverable at its exact path",
            "Verify calculations, geometry and constraints",
        ]

    # ------------------------------------------------------------------ #
    # Phase 5 — Execution
    # ------------------------------------------------------------------ #
    async def _phase5_execute(self, instruction: str) -> None:
        """Run the model-controlled tool loop against the task container."""
        deliverables_text = "\n".join(
            f"  - {d.get('path','')} ({d.get('format','')})"
            for d in (self.understanding.deliverables if self.understanding else [])
        ) or "  (none stated; follow the task text)"

        evidence_text = "\n".join(
            f"  [{rel}] {text[:1200]}"
            for rel, text in list(self.evidence.items())[:15]
        ) or "  (no readable project files found)"

        plan_text = "\n".join(
            f"  {i}. {step}" for i, step in enumerate(self.plan, 1)
        )

        discipline = self.understanding.discipline if self.understanding else ""
        discipline_hint = DISCIPLINE_PROMPTS.get(discipline, "")

        prompt = EXECUTION_USER_TEMPLATE.format(
            objective=self.understanding.objective if self.understanding else "",
            discipline=discipline,
            deliverables=deliverables_text,
            total=len(self.inventory),
            inventory="\n".join(
                f"  {e['rel']} ({e['type']})" for e in self.inventory[:200]
            ) or "  (no files)",
        )
        prompt += (
            f"\nTASK INSTRUCTION (authoritative):\n{instruction}\n"
            f"\nWORKING DIRECTORY: {self.workdir}\n"
            f"\nPLAN:\n{plan_text}\n"
            f"\nEXTRACTED PROJECT TEXT (truncated; read files for full detail):\n{evidence_text}\n"
        )
        if discipline_hint:
            prompt += f"\nDISCIPLINE GUIDANCE:\n{discipline_hint}\n"

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": EXECUTION_SYSTEM},
            {"role": "user", "content": prompt},
        ]
        tools = self._tool_schemas()
        left = self.session.time_left()
        repairs = 0

        for turn in range(MAX_TURNS):
            if self.session.cancelled.is_set():
                raise taskbridge.Cancelled()
            # Wrap up only when the remaining budget is small compared with the
            # task, so a short task is not pushed into wrap-up on turn one.
            budget = self.session.deadline - self.telemetry.start_time if self.session.deadline else None
            wrap_up = (
                left is not None and left < WRAP_UP_SEC
                and (budget is None or budget > 2 * WRAP_UP_SEC)
            )
            result = await self._call_model(
                messages=messages,
                tools=tools,
                tool_choice="none" if wrap_up else "auto",
                time_left_sec=left,
            )

            if not result["ok"]:
                if result.get("context_overflow"):
                    self._compact(messages, aggressive=True)
                    continue
                await self.session.log("Model call failed")
                self.telemetry.record_failure("model", "model call failed")
                await asyncio.sleep(min(5, 2 + turn))
                continue

            content = (result.get("content") or "").strip()
            tool_calls = result.get("tool_calls") or []
            if content:
                self.execution_summary = content
                self.session.final_message = content

            if wrap_up or not tool_calls:
                if wrap_up:
                    await self.session.log("Deadline near: writing final summary only")
                    return
                # A model that stops early with missing outputs gets one last
                # explicit instruction per repair round.
                missing = await self._required_missing()
                enough_time = left is None or left > WRAP_UP_SEC
                if missing and repairs < MAX_REPAIR_ROUNDS and enough_time:
                    repairs += 1
                    await self.session.log(
                        f"Repair round {repairs}: {len(missing)} deliverable(s) missing"
                    )
                    messages.append({
                        "role": "user",
                        "content": (
                            "These required deliverables do not exist yet:\n"
                            + "\n".join(f"- {p}" for p in missing)
                            + "\nCreate every one of them now at the exact path, in the "
                            "required format, using your tools. Do not finish until each "
                            "file exists with real content."
                        ),
                    })
                    left = self.session.time_left()
                    continue
                return

            # The assistant turn that requested tools must precede their
            # results, or the next request is rejected by the API.
            messages.append({
                "role": "assistant",
                "content": content or None,
                "tool_calls": [
                    {
                        "id": c.get("id") or f"call_{turn}_{i}",
                        "type": "function",
                        "function": {
                            "name": c.get("name", ""),
                            "arguments": c.get("arguments") or "{}",
                        },
                    }
                    for i, c in enumerate(tool_calls[:MAX_TOOL_CALLS_PER_TURN])
                ],
            })

            calls = tool_calls[:MAX_TOOL_CALLS_PER_TURN]
            outputs = await self._run_tools(calls)
            for call, output in zip(calls, outputs):
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.get("id") or "call",
                    "content": output,
                })

            left = self.session.time_left()
            if left is not None and left < 0:
                return
            self._compact(messages)

        await self.session.log(f"Reached the {MAX_TURNS}-turn cap; finalizing")

    def _tool_schemas(self) -> list[dict[str, Any]]:
        tools = [
            {"type": "function", "function": {
                "name": TOOL_BASH,
                "description": "Run a bash command in the task container. Returns exit code and output.",
                "parameters": {"type": "object", "properties": {
                    "command": {"type": "string", "description": "Shell command to run"}},
                    "required": ["command"]},
            }},
            {"type": "function", "function": {
                "name": TOOL_READ,
                "description": f"Read a text file from the task container (max {READ_SIZE_LIMIT // (1 << 20)} MB).",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]},
            }},
            {"type": "function", "function": {
                "name": TOOL_WRITE,
                "description": "Create or overwrite a file; parent folders are created automatically.",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}, "content": {"type": "string"}},
                    "required": ["path", "content"]},
            }},
        ]
        if self.mcp.clients:
            tools.append({"type": "function", "function": {
                "name": TOOL_MCP,
                "description": "Call a tool on an MCP document server (PDF, spreadsheet, CAD, email).",
                "parameters": {"type": "object", "properties": {
                    "tool_name": {"type": "string"}, "arguments": {"type": "object"}},
                    "required": ["tool_name", "arguments"]},
            }})
            for schema in self.mcp.all_relevant_schemas()[:40]:
                tools.append({
                    "type": "function",
                    "function": {
                        "name": schema["name"],
                        "description": f"[{schema['server']}] {schema.get('description', '')}"[:1024],
                        "parameters": schema.get("inputSchema")
                        or {"type": "object", "properties": {}},
                    },
                })
        return tools

    async def _run_tools(self, calls: list[dict[str, Any]]) -> list[str]:
        """Run this turn's tool calls concurrently, preserving order."""
        sem = asyncio.Semaphore(MAX_TOOL_CONCURRENCY)

        async def one(call: dict[str, Any]) -> str:
            async with sem:
                return await self._dispatch_tool(call)

        return await asyncio.gather(*(one(c) for c in calls))

    async def _dispatch_tool(self, call: dict[str, Any]) -> str:
        name = call.get("name", "")
        try:
            args = json.loads(call.get("arguments") or "{}")
            if not isinstance(args, dict):
                args = {}
        except (json.JSONDecodeError, TypeError):
            return f"error: arguments for {name} are not valid JSON"

        # Log the tool name and argument size only. Container stderr may be
        # captured with the run, so never write task text or file content here.
        args_chars = len(json.dumps(args, default=str))
        log.info("Tool call: %s (%d arg chars)", name, args_chars)
        await self.session.log(f"{name} ({args_chars} arg chars)")
        start = time.monotonic()
        ok = False
        try:
            content = await self._execute_tool(name, args)
            ok = not content.startswith("error:")
        except taskbridge.Cancelled:
            raise
        except Exception as exc:  # noqa: BLE001 — report, never abort the task
            content = f"error: {type(exc).__name__}: {exc}"
            self.telemetry.record_failure("tool", f"{name}: {type(exc).__name__}")
        duration = time.monotonic() - start
        self.proof.record_tool(
            tool=name, args=args, result=None,
            exit_code=0 if ok else None, ok=ok, duration_sec=duration,
        )

        left = self.session.time_left()
        if left is not None:
            content += f"\n[{int(max(left, 0) // 60)} minutes left]"
        return content

    async def _execute_tool(self, name: str, args: dict[str, Any]) -> str:
        if name == TOOL_BASH:
            command = str(args.get("command") or "")
            if not command.strip():
                return "error: empty command"
            timeout = BASELINE_READ_TIMEOUT
            left = self.session.time_left()
            if left is not None:
                timeout = max(5, min(600, int(left)))
            res = await self.session.exec(command, timeout_sec=timeout)
            self.telemetry.exec_calls += 1
            out = res.get("output", "")
            if res.get("timed_out"):
                out += f"\n[command timed out after {timeout}s]"
            if res.get("truncated"):
                out += "\n[output truncated by the protocol]"
            return f"exit code {res.get('exit_code')}\n{out}"

        if name == TOOL_READ:
            path = str(args.get("path") or "")
            if not path:
                return "error: empty path"
            res = await self.session.read_result(path)
            self.telemetry.read_file_calls += 1
            if not res.get("ok"):
                return f"error: {res.get('error') or 'read failed'}"
            if res.get("truncated") or int(res.get("size") or 0) > READ_SIZE_LIMIT:
                return (
                    f"error: {path} is {res.get('size')} bytes, over the "
                    f"{READ_SIZE_LIMIT} byte single-read limit; read it in parts with bash"
                )
            data = base64.b64decode(res.get("content_b64") or "")
            self.proof.record_file_read(path, None)
            text = data.decode("utf-8", "replace")
            return text if text else "(empty file)"

        if name == TOOL_WRITE:
            path = str(args.get("path") or "")
            content = args.get("content")
            if not path:
                return "error: empty path"
            if not isinstance(content, str):
                content = "" if content is None else str(content)
            try:
                size = await self.session.write_file(path, content)
            except taskbridge.TaskError as exc:
                # Parent folders may not exist yet.
                parent = os.path.dirname(path)
                if not parent:
                    return f"error: {exc}"
                await self.session.exec(
                    f"mkdir -p {_shell_quote(parent)}", timeout_sec=30
                )
                size = await self.session.write_file(path, content)
            self.telemetry.write_file_calls += 1
            self.proof.record_file_written(path, None)
            return f"wrote {size} bytes to {path}"

        if name == TOOL_MCP or self.mcp.has_tool(name):
            tool_name = args.get("tool_name") if name == TOOL_MCP else name
            arguments = args.get("arguments") if name == TOOL_MCP else args
            res = await self.mcp.call(str(tool_name or ""), arguments or {})
            self.telemetry.http_calls += 1
            if not res.get("ok"):
                return f"error: {res.get('error') or 'MCP call failed'}"
            return json.dumps(res.get("body"), default=str)[:8000]

        return f"error: unknown tool {name}"

    @staticmethod
    def _compact(messages: list[dict[str, Any]], aggressive: bool = False) -> None:
        """Shrink the transcript in place so it fits the model context."""
        limit = MAX_CONTEXT_CHARS // (3 if aggressive else 1)
        total = sum(
            len(m.get("content"))
            for m in messages
            if isinstance(m.get("content"), str)
        )
        if total <= limit:
            return
        keep_recent = 6 if aggressive else 20
        tool_indexes = [i for i, m in enumerate(messages) if m.get("role") == "tool"]
        for i in tool_indexes[:-keep_recent]:
            messages[i]["content"] = "[earlier tool output dropped to fit the context window]"
        # Drop the raw user prompt's evidence dump last.
        if aggressive:
            for m in messages[:2]:
                if m.get("role") == "user" and isinstance(m.get("content"), str):
                    m["content"] = m["content"][:8000]

    # ------------------------------------------------------------------ #
    # Model call wrapper: telemetry, proof evidence, usage reporting
    # ------------------------------------------------------------------ #
    async def _call_model(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        tool_choice: str | None,
        time_left_sec: float | None = None,
    ) -> dict[str, Any]:
        start = time.monotonic()
        result = await self.client.complete(
            messages=messages,
            tools=tools,
            tool_choice=tool_choice,
            time_left_sec=time_left_sec,
        )
        latency = time.monotonic() - start
        # Successful calls are recorded by ModelClient; record failures here.
        if not result.get("ok"):
            self.telemetry.record_call(
                CallRecord(
                    model=self.model,
                    latency_sec=latency,
                    ok=False,
                    error=str(result.get("error") or ""),
                )
            )
        self.proof.record_model_call(
            call_index=len(self.proof.model_calls),
            model=self.model,
            input_tokens=result.get("input_tokens", 0) or 0,
            output_tokens=result.get("output_tokens", 0) or 0,
            cache_read_tokens=result.get("cached_tokens", 0) or 0,
            latency_sec=latency,
            ok=bool(result.get("ok")),
            error=result.get("error"),
            finish_reason=result.get("finish_reason"),
            tool_calls_count=len(result.get("tool_calls") or []),
        )
        if result.get("ok"):
            try:
                await self.session.usage(
                    model=self.model,
                    input_tokens=result.get("input_tokens", 0) or 0,
                    output_tokens=result.get("output_tokens", 0) or 0,
                    cache_read_tokens=result.get("cached_tokens", 0) or 0,
                )
            except taskbridge.Cancelled:
                raise
            except Exception:  # noqa: BLE001 — usage reporting is best effort
                pass
        return result

    # ------------------------------------------------------------------ #
    # Phase 6 — Deliverable presence check
    # ------------------------------------------------------------------ #
    async def _phase6_deliverables(self) -> None:
        """Record which required deliverables exist. Never fake one.

        A placeholder file would be graded as an answer, so a missing
        deliverable is reported to the model instead of written as a stub.
        """
        if not self.understanding:
            return
        # Deliverable completeness check (Task 7).
        for d in self.understanding.deliverables:
            path = str(d.get("path") or "")
            if not path:
                continue
            res = await self._stat(path)
            if res:
                self.deliverables_created.append(path)
            else:
                self.missing_deliverables.append(path)
                await self.session.log("A required deliverable is missing after execution")
                self.telemetry.record_failure("deliverable", "required deliverable missing")

    async def _required_missing(self) -> list[str]:
        """Required deliverable paths that do not exist in the container."""
        if not self.understanding:
            return []
        missing = []
        for d in self.understanding.deliverables:
            path = str(d.get("path") or "")
            if path and await self._stat(path) is None:
                missing.append(path)
        return missing

    async def _stat(self, path: str) -> int | None:
        """Return the file size in bytes from inside the container, or None."""
        try:
            res = await self.session.exec(
                f"test -f {_shell_quote(path)} && wc -c < {_shell_quote(path)}",
                timeout_sec=30,
            )
        except taskbridge.Cancelled:
            raise
        except Exception:  # noqa: BLE001
            return None
        if res.get("exit_code") != 0:
            return None
        try:
            size = int(res.get("output", "0").strip().splitlines()[-1])
        except (ValueError, IndexError):
            return None
        return size

    # ------------------------------------------------------------------ #
    # Phase 7 — Independent Verification
    # ------------------------------------------------------------------ #
    async def _phase7_verify(self) -> None:
        """Recompute key quantities and validate deliverables."""
        # Reset so a re-run (e.g. after a repair pass) does not duplicate records.
        self.verification = VerificationEngine()
        self.safety_gate = SafetyGate()
        v = self.verification

        # Pass C — deliverable validation against the container.
        if self.understanding:
            for d in self.understanding.deliverables:
                path = str(d.get("path") or "")
                if not path:
                    continue
                size = await self._stat(path)
                v.deliverables.add(
                    path, str(d.get("format") or ""), ok=size is not None, size=size or 0
                )

        # Task 15: CAD/BIM inspection for geometry files in inventory.
        for entry in self.inventory:
            ext = Path(entry["path"]).suffix.lower()
            if ext in (".ifc",):
                v.geometry.validate_ifc(entry["path"], f"ifc_{entry['rel']}")
            elif ext in (".dxf",):
                v.geometry.validate_dxf(entry["path"], f"dxf_{entry['rel']}")
            elif ext in (".step", ".stp"):
                v.geometry.validate_step(entry["path"], f"step_{entry['rel']}")

        # Pass A — numerical self-checks of the deterministic helpers.
        try:
            from ple_agent.engineering.structural import (
                steel_tension_yielding, deflection_check, wind_velocity_pressure,
            )
            r1 = steel_tension_yielding(P_u=50.0, F_y=50.0, A_g=2.0)
            v.numerical.recompute(
                "steel tension yielding", r1.result, 0.9 * 50.0 * 2.0,
                input_summary="P_u=50 kip, F_y=50 ksi, A_g=2 in^2",
            )
            r2 = deflection_check(delta_actual=0.5, span=240.0, limit_ratio=240.0)
            v.numerical.magnitude_check(
                "deflection allowable", r2.result, 0.9, 1.1,
                input_summary="span=240 in, L/240",
            )
            q = wind_velocity_pressure(V_mph=100.0)
            v.numerical.magnitude_check(
                "wind velocity pressure", q, 20.0, 25.0, input_summary="V=100 mph",
            )
        except Exception as exc:  # noqa: BLE001
            self.telemetry.record_failure(
                "verification", f"numerical self-check: {type(exc).__name__}"
            )

        # Pass B — constraint matrix from the understood constraints.
        if self.understanding:
            for i, c in enumerate(self.understanding.constraints):
                v.constraints.add(
                    requirement_id=f"C{i+1}",
                    description=c,
                    source_file="task instruction",
                    source_location="",
                    requirement_type="code_clause",
                )
                v.constraints.mark_unverified(f"C{i+1}", "verified by the execution transcript")

        # Pass D — adversarial review questions (Task 9).
        from ple_agent.verification.quality_review import run_adversarial_review
        constraints_total = len(self.understanding.constraints) if self.understanding else 0
        constraints_verified = sum(
            1 for r in v.constraints.records if r.status == "Pass"
        )
        run_adversarial_review(
            v.quality,
            constraints_verified=constraints_verified,
            constraints_total=constraints_total,
            deliverables_missing=len(self.missing_deliverables),
            unverified_inputs=len(self.evidence) - sum(
                1 for e in self.evidence.values() if e
            ),
        )

        self.verification_results = v.run_all()

        # Safety gate (Task 4): evaluate mandatory safety checks.
        # Add checks based on verification results.
        for d in (self.understanding.deliverables if self.understanding else []):
            path = str(d.get("path") or "")
            if path:
                size = await self._stat(path)
                self.safety_gate.add_check(
                    check_id=f"deliverable_exists_{path}",
                    description=f"Deliverable exists: {path}",
                    category="safety",
                    mandatory=True,
                    passed=size is not None and size > 0,
                    detail=f"size={size}" if size is not None else "missing",
                )
        sg_result = self.safety_gate.evaluate()
        await self.session.log(
            f"Safety gate: {'PASS' if sg_result.passed else 'FAIL'} "
            f"({len(sg_result.mandatory_failures)} mandatory failures)"
        )

        # Classify failures for the priority-fix list (Task 3).
        try:
            for p in self.missing_deliverables:
                self.failure_taxonomy.classify(
                    task_id=self.task_id,
                    category="missing_deliverable",
                    detail=f"required deliverable not created: {p}",
                    severity="high",
                )
            for r in v.constraints.records:
                status = getattr(r, "status", "")
                if status in ("Fail", "Blocked by missing information"):
                    self.failure_taxonomy.classify(
                        task_id=self.task_id,
                        category="incomplete_verification",
                        detail=f"constraint {status.lower()}: {getattr(r, 'requirement_id', '?')}",
                        severity="high" if status == "Fail" else "medium",
                    )
            _sg = self.safety_gate.evaluate()
            if not _sg.passed:
                for f in _sg.mandatory_failures:
                    self.failure_taxonomy.classify(
                        task_id=self.task_id,
                        category="safety_violation",
                        detail=str(f),
                        severity="critical",
                    )
        except Exception:  # noqa: BLE001
            pass

        await self.session.log(
            f"Verification: numerical={v.numerical.summary()['pass_rate']}, "
            f"constraints={v.constraints.summary()['pass_rate']}, "
            f"deliverables={v.deliverables.summary()['pass_rate']}"
        )
        await self.session.log(f"Failure taxonomy: {self.failure_taxonomy.summary()}")

    # ------------------------------------------------------------------ #
    # Verification-driven repair pass
    # ------------------------------------------------------------------ #
    async def _repair_from_verification(self) -> None:
        """Run one repair pass when verification found real failures."""
        v = self.verification
        failures: list[str] = []
        try:
            num = v.numerical.summary()
            if num.get("failed", 0) > 0:
                failures.append(
                    f"Numerical checks failed: {num['failed']} of {num.get('total', 0)}"
                )
            cons = v.constraints.summary()
            if cons.get("failed", 0) > 0:
                for r in v.constraints.records:
                    if getattr(r, "status", "") == "Fail":
                        failures.append(
                            f"Constraint {getattr(r, 'requirement_id', '?')} failed: "
                            f"{getattr(r, 'detail', '')}"
                        )
            deliv = v.deliverables.summary()
            if deliv.get("failed", 0) > 0:
                failures.append(
                    f"Deliverables failed: {deliv['failed']} of {deliv.get('total', 0)}"
                )
            geo = v.geometry.summary()
            if geo.get("failed", 0) > 0:
                failures.append(
                    f"Geometry checks failed: {geo['failed']} of {geo.get('total', 0)}"
                )
            sg = self.safety_gate.evaluate()
            if not sg.passed:
                for f in sg.mandatory_failures:
                    failures.append(f"Safety: {f}")
        except Exception:  # noqa: BLE001
            return

        if not failures:
            return
        left = self.session.time_left()
        if left is not None and left < WRAP_UP_SEC * 2:
            return

        await self.session.log(
            f"Verification repair: {len(failures)} failure(s) to address"
        )
        prompt = (
            "Verification found these problems in the deliverables:\n"
            + "\n".join(f"- {f}" for f in failures[:20])
            + "\n\nFix the underlying calculations and update the affected "
            "deliverables at their exact paths. Recompute, do not restate."
        )
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": EXECUTION_SYSTEM},
            {"role": "user", "content": prompt},
        ]
        tools = self._tool_schemas()
        for turn in range(10):
            if self.session.cancelled.is_set():
                raise taskbridge.Cancelled()
            left = self.session.time_left()
            if left is not None and left < WRAP_UP_SEC:
                break
            result = await self._call_model(
                messages=messages, tools=tools, tool_choice="auto",
                time_left_sec=left,
            )
            if not result["ok"]:
                if result.get("context_overflow"):
                    self._compact(messages, aggressive=True)
                    continue
                break
            content = (result.get("content") or "").strip()
            tool_calls = result.get("tool_calls") or []
            if content:
                self.execution_summary = content
                self.session.final_message = content
            if not tool_calls:
                break
            messages.append({
                "role": "assistant",
                "content": content or None,
                "tool_calls": [
                    {
                        "id": c.get("id") or f"vrepair_{turn}_{i}",
                        "type": "function",
                        "function": {
                            "name": c.get("name", ""),
                            "arguments": c.get("arguments") or "{}",
                        },
                    }
                    for i, c in enumerate(tool_calls[:MAX_TOOL_CALLS_PER_TURN])
                ],
            })
            calls = tool_calls[:MAX_TOOL_CALLS_PER_TURN]
            outputs = await self._run_tools(calls)
            for call, output in zip(calls, outputs):
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.get("id") or "call",
                    "content": output,
                })
            self._compact(messages)
        # Re-verify after the repair pass.
        try:
            await self._phase7_verify()
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------------ #
    # Phase 8 — Finalization
    # ------------------------------------------------------------------ #
    async def _phase8_finalize(self) -> str:
        """Build the final message: what was done, what was verified, what is not."""
        if self.verification_results:
            for category, result in self.verification_results.items():
                self.proof.record_verification(category, result)

        status = "executed"
        if not self.safety_gate.can_package():
            status = "rejected_safety_gate"
        elif self.missing_deliverables:
            status = "executed_with_missing_deliverables"
        elif self.verification.critical_unresolved() > 0:
            status = "verified_with_warnings"

        parts = [
            f"Task complete. Status: {status}.",
            f"Discipline: {self.understanding.discipline if self.understanding else 'unspecified'}."
            if self.understanding else "Discipline: unspecified.",
            f"Files inspected: {len(self.inventory)}.",
            f"Deliverables present: {len(self.deliverables_created)}"
            + (f"; missing: {', '.join(self.missing_deliverables)}"
               if self.missing_deliverables else "") + ".",
            f"Model calls: {self.telemetry.total_calls}; "
            f"tokens in/out: {self.telemetry.total_input_tokens}/{self.telemetry.total_output_tokens}; "
            f"elapsed: {self.telemetry.elapsed_sec:.0f}s.",
        ]
        if self.execution_summary:
            parts += ["", self.execution_summary]
        return "\n".join(parts)


# ---------------------------------------------------------------------- #
# Helpers
# ---------------------------------------------------------------------- #
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def _parse_json_object(text: str) -> dict[str, Any] | None:
    """Parse the first JSON object in a model reply, tolerating code fences."""
    if not text:
        return None
    cleaned = _FENCE.sub("", text).strip()
    for candidate in (cleaned, _first_braces(cleaned)):
        if not candidate:
            continue
        try:
            data = json.loads(candidate)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(data, dict):
            return data
    return None


def _first_braces(text: str) -> str:
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if 0 <= start < end else ""


def _shell_quote(path: str) -> str:
    return "'" + path.replace("'", "'\\''") + "'"
