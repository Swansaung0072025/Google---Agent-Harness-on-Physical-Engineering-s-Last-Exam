"""End-to-end test of the 8-phase execution loop.

The session is a real taskbridge.Session with a local directory standing in
for the task container, and the model is scripted. This covers the code path
that unit tests of the calculation helpers cannot: the tool loop must execute
bash/read_file/write_file, send valid tool messages, and detect deliverables.
"""

from __future__ import annotations

import asyncio
import base64
import json
import subprocess
from pathlib import Path

import taskbridge
from ple_agent.orchestrator import EngineeringOrchestrator


class LocalSession(taskbridge.Session):
    """A taskbridge.Session whose container is a local directory."""

    def __init__(self, workdir: Path):
        super().__init__(None, {"instruction": "test", "workdir": str(workdir)})
        self.logs: list[str] = []
        self.usage_reports: list[dict] = []

    async def log(self, text: str) -> None:
        self.logs.append(text)

    async def usage(self, model, input_tokens=0, output_tokens=0, cache_read_tokens=0):
        self.usage_reports.append({"model": model, "input_tokens": input_tokens})

    async def exec(self, command: str, timeout_sec: int = 120):
        proc = subprocess.run(
            ["bash", "-c", command], cwd=self.workdir,
            capture_output=True, text=True, timeout=timeout_sec,
        )
        return {
            "exit_code": proc.returncode,
            "output": (proc.stdout + proc.stderr)[:200_000],
            "truncated": False,
            "timed_out": False,
        }

    async def read_result(self, path: str):
        p = Path(path)
        if not p.is_absolute():
            p = Path(self.workdir) / p
        if not p.is_file():
            return {"ok": False, "error": f"{path}: no such file"}
        data = p.read_bytes()
        return {
            "ok": True,
            "content_b64": base64.b64encode(data).decode(),
            "size": len(data),
            "truncated": False,
        }

    async def write_file(self, path, data, append=False):
        p = Path(path)
        if not p.is_absolute():
            p = Path(self.workdir) / p
        p.parent.mkdir(parents=True, exist_ok=True)
        raw = data.encode() if isinstance(data, str) else bytes(data)
        with p.open("ab" if append else "wb") as fh:
            fh.write(raw)
        return p.stat().st_size


class ScriptedClient:
    """Returns queued responses and records the messages it was given."""

    def __init__(self, responses: list[dict]):
        self.responses = list(responses)
        self.calls: list[list[dict]] = []

    async def complete(self, messages, tools=None, tool_choice="auto",
                       time_left_sec=None):
        self.calls.append([dict(m) for m in messages])
        if not self.responses:
            return {"ok": True, "content": "All deliverables are written.",
                    "tool_calls": [], "finish_reason": "stop",
                    "input_tokens": 10, "output_tokens": 5, "cached_tokens": 0,
                    "error": None, "context_overflow": False}
        return self.responses.pop(0)


def _ok(content="", tool_calls=None):
    return {
        "ok": True, "content": content, "tool_calls": tool_calls or [],
        "finish_reason": "tool_calls" if tool_calls else "stop",
        "input_tokens": 100, "output_tokens": 20, "cached_tokens": 0,
        "error": None, "context_overflow": False,
    }


def _call(call_id, name, **args):
    return {"id": call_id, "name": name, "arguments": json.dumps(args)}


def test_loop_executes_tools_and_finds_deliverable(tmp_path):
    (tmp_path / "notes.md").write_text("Design load: 45 kip. Span: 240 in.\n")
    session = LocalSession(tmp_path)

    script = [
        _ok(json.dumps({
            "objective": "Compute the check and write report.md",
            "deliverables": [{"path": str(tmp_path / "out" / "report.md"), "format": "md"}],
            "output_paths": [str(tmp_path / "out" / "report.md")],
            "discipline": "structural",
            "constraints": ["Use AISC 360"],
            "standards": ["AISC 360"],
            "time_limit_sec": None,
        })),
        # Model writes the deliverable with the write_file tool.
        _ok(tool_calls=[_call(
            "c1", "write_file",
            path=str(tmp_path / "out" / "report.md"),
            content="# Report\n\nTensile capacity: 90 kip. Utilization 0.50 (Pass).\n",
        )]),
        # Model confirms the file with bash.
        _ok(tool_calls=[_call("c2", "bash", command="wc -c < out/report.md")]),
        _ok(tool_calls=[_call("c3", "read_file", path=str(tmp_path / "notes.md"))]),
        _ok("Report written to out/report.md; capacity 90 kip, utilization 0.50."),
    ]

    orchestrator = EngineeringOrchestrator(model="scripted", session=session)
    orchestrator.client = ScriptedClient(script)

    final = asyncio.run(orchestrator.run("Compute the tensile check and write report.md"))

    # The deliverable exists and was detected, not faked.
    assert (tmp_path / "out" / "report.md").read_text().startswith("# Report")
    assert orchestrator.deliverables_created == [str(tmp_path / "out" / "report.md")]
    assert orchestrator.missing_deliverables == []

    # Tools actually ran: no dispatch errors, and the tool output is visible.
    transcript = [
        m.get("content") for m in orchestrator.client.calls[-1] if m.get("role") == "tool"
    ]
    assert transcript, "tool results were never appended"
    assert not any(str(t).startswith("error:") for t in transcript), transcript
    assert "Report written" in final

    # Every assistant tool-call turn is followed by matching tool messages.
    for messages in orchestrator.client.calls:
        pending = set()
        for m in messages:
            if m.get("role") == "assistant" and m.get("tool_calls"):
                pending = {c["id"] for c in m["tool_calls"]}
            elif m.get("role") == "tool":
                assert m["tool_call_id"] in pending, "tool result without a request"
                pending.discard(m["tool_call_id"])

    # Token usage reached the evaluator.
    assert session.usage_reports and session.usage_reports[0]["model"] == "scripted"
    assert "Discipline: structural" in final

    # The trial log carries progress and counts only, never task text,
    # project file names, file content or deliverable paths.
    joined_logs = "\n".join(session.logs)
    assert "Compute the tensile check" not in joined_logs
    assert "Design load" not in joined_logs
    assert "notes.md" not in joined_logs
    assert "report.md" not in joined_logs


def test_missing_deliverable_is_reported_not_created(tmp_path):
    session = LocalSession(tmp_path)
    missing = str(tmp_path / "out" / "answer.csv")
    orchestrator = EngineeringOrchestrator(model="scripted", session=session)
    orchestrator.client = ScriptedClient([
        _ok(json.dumps({
            "objective": "Write answer.csv",
            "deliverables": [{"path": missing, "format": "csv"}],
            "output_paths": [missing],
            "discipline": "civil",
            "constraints": [],
            "standards": [],
            "time_limit_sec": None,
        })),
        _ok("I could not determine the values."),
    ])

    final = asyncio.run(orchestrator.run("Write answer.csv"))

    assert not Path(missing).exists(), "a placeholder must never be written"
    assert orchestrator.missing_deliverables == [missing]
    assert "missing" in final
    assert "answer.csv" not in "\n".join(session.logs)


def test_early_stop_triggers_one_repair_round(tmp_path):
    """A model that stops without the deliverable is told to create it."""
    session = LocalSession(tmp_path)
    target = str(tmp_path / "out" / "report.md")
    orchestrator = EngineeringOrchestrator(model="scripted", session=session)
    orchestrator.client = ScriptedClient([
        _ok(json.dumps({
            "objective": "write report",
            "deliverables": [{"path": target, "format": "md"}],
            "output_paths": [target], "discipline": "structural",
            "constraints": [], "standards": [], "time_limit_sec": None,
        })),
        _ok("I am done."),  # stops with nothing written
        _ok(tool_calls=[_call("r1", "write_file", path=target, content="# Report\n")]),
        _ok("Now the report exists."),
    ])

    final = asyncio.run(orchestrator.run("write report"))

    assert Path(target).is_file()
    assert orchestrator.missing_deliverables == []
    # The repair instruction named the missing path.
    repair_prompts = [
        m.get("content") for m in orchestrator.client.calls[-2]
        if m.get("role") == "user" and "do not exist yet" in str(m.get("content"))
    ]
    assert repair_prompts and target in repair_prompts[0]
    assert "Deliverables present: 1" in final


def test_failed_model_call_does_not_abort(tmp_path):
    session = LocalSession(tmp_path)
    orchestrator = EngineeringOrchestrator(model="scripted", session=session)
    orchestrator.client = ScriptedClient([
        _ok(json.dumps({
            "objective": "do work", "deliverables": [], "output_paths": [],
            "discipline": "", "constraints": [], "standards": [],
            "time_limit_sec": None,
        })),
        {"ok": False, "content": "", "tool_calls": [], "error": "429 rate limited",
         "input_tokens": 0, "output_tokens": 0, "cached_tokens": 0,
         "context_overflow": False},
        _ok("Finished after a retry."),
    ])

    final = asyncio.run(orchestrator.run("do work"))
    assert "Finished after a retry" in final
    assert "429 rate limited" not in "\n".join(session.logs)


def test_serve_does_not_log_instruction_or_exception_text(monkeypatch):
    import serve

    class FakeSession:
        instruction = "CONFIDENTIAL TASK INSTRUCTION 12345"
        final_message = ""
        telemetry = None

        def __init__(self):
            self.logs: list[str] = []

        async def log(self, text: str) -> None:
            self.logs.append(text)

    class Boom:
        def __init__(self, **kwargs):
            pass

        async def run(self, instruction):
            raise RuntimeError("SECRET TASK CONTENT 67890")

    monkeypatch.setattr(serve, "EngineeringOrchestrator", Boom)
    session = FakeSession()
    final = asyncio.run(serve.solve(session))

    joined = "\n".join(session.logs) + "\n" + final
    assert "CONFIDENTIAL TASK INSTRUCTION" not in joined
    assert "SECRET TASK CONTENT" not in joined
    assert "RuntimeError" in final


def test_phase3_registers_every_revision_and_hides_names(tmp_path):
    (tmp_path / "spec_rev1.txt").write_text("first revision text\n")
    (tmp_path / "spec_rev2.txt").write_text("second revision text\n")
    session = LocalSession(tmp_path)
    orchestrator = EngineeringOrchestrator(model="scripted", session=session)
    first = str(tmp_path / "spec_rev1.txt")
    second = str(tmp_path / "spec_rev2.txt")
    orchestrator.inventory = [
        {"path": first, "rel": "spec_rev1.txt", "size": 20,
         "type": "text", "relevance": "unknown", "extracted": False},
        {"path": second, "rel": "spec_rev2.txt", "size": 21,
         "type": "text", "relevance": "unknown", "extracted": False},
    ]

    evidence = asyncio.run(orchestrator._phase3_evidence())

    assert len(evidence) == 2
    assert {r.file_path for r in orchestrator.revision_intel.revisions} == {first, second}
    assert {r.revision_label for r in orchestrator.revision_intel.revisions} == {"1", "2"}
    joined_logs = "\n".join(session.logs)
    assert "spec_rev1.txt" not in joined_logs
    assert "spec_rev2.txt" not in joined_logs
    assert "Evidence extraction: 2 file(s) read, 0 unreadable" in joined_logs


def test_phase3_registers_revisions_for_skipped_files_without_false_positives(tmp_path):
    (tmp_path / "survey.dwg").write_text("dwg placeholder\n")
    (tmp_path / "drawing_revB.dxf").write_text("dxf placeholder\n")
    (tmp_path / "spec_rev3.txt").write_text("third revision text\n")
    session = LocalSession(tmp_path)
    orchestrator = EngineeringOrchestrator(model="scripted", session=session)
    first = str(tmp_path / "survey.dwg")
    second = str(tmp_path / "drawing_revB.dxf")
    third = str(tmp_path / "spec_rev3.txt")
    orchestrator.inventory = [
        {"path": first, "rel": "survey.dwg", "size": 16,
         "type": "cad", "relevance": "unknown", "extracted": False},
        {"path": second, "rel": "drawing_revB.dxf", "size": 16,
         "type": "cad", "relevance": "unknown", "extracted": False},
        {"path": third, "rel": "spec_rev3.txt", "size": 21,
         "type": "text", "relevance": "unknown", "extracted": False},
    ]

    evidence = asyncio.run(orchestrator._phase3_evidence())

    revisions = {r.file_path: r.revision_label for r in orchestrator.revision_intel.revisions}
    assert revisions == {second: "B", third: "3"}
    assert first not in revisions, "survey.dwg must not match the v token"
    assert list(evidence) == ["spec_rev3.txt"]
