"""Tests for proof-carrying execution recorder."""

from ple_agent.proof_carrying import (
    ProofCarryingRecorder,
    sha256_of_bytes,
    sha256_of_file,
)


def test_sha256_of_bytes():
    h = sha256_of_bytes(b"hello")
    assert len(h) == 64
    assert h == "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"


def test_recorder_records_tool_call():
    r = ProofCarryingRecorder("task-001")
    r.record_tool(
        tool="bash",
        args={"command": "ls"},
        result=None,
        exit_code=0,
        ok=True,
        duration_sec=1.5,
    )
    assert len(r.tool_evidence) == 1
    assert r.tool_evidence[0].tool == "bash"
    assert r.tool_evidence[0].ok is True
    assert len(r.tool_evidence[0].args_hash) == 16


def test_recorder_records_model_call():
    r = ProofCarryingRecorder("task-001")
    r.record_model_call(
        call_index=0,
        model="test-model",
        input_tokens=100,
        output_tokens=50,
        cache_read_tokens=10,
        latency_sec=2.0,
        ok=True,
    )
    assert len(r.model_calls) == 1
    assert r.model_calls[0].model == "test-model"
    assert r.model_calls[0].input_tokens == 100


def test_recorder_records_file_read_write():
    r = ProofCarryingRecorder("task-001")
    r.record_file_read("/app/drawing.pdf", "abc123")
    r.record_file_written("/app/report.md", "def456")
    assert r.files_read["/app/drawing.pdf"] == "abc123"
    assert r.files_written["/app/report.md"] == "def456"


def test_recorder_records_verification():
    r = ProofCarryingRecorder("task-001")
    r.record_verification("numerical", {"passed": 5, "failed": 0})
    assert "numerical" in r.verification_results
    assert r.verification_results["numerical"]["passed"] == 5


def test_build_completion_contract():
    r = ProofCarryingRecorder("task-001")
    r.record_tool("bash", {"command": "ls"}, None, 0, True, 1.0)
    r.record_model_call(0, "m", 100, 50, 0, 1.0, True)
    r.record_file_read("/app/x.txt", "hash1")
    r.record_file_written("/app/y.txt", "hash2")
    r.record_verification("numerical", {"passed": 1, "failed": 0})

    contract = r.build_completion_contract(
        status="verified",
        work_completed="Task done",
        limitations=["Limitation 1"],
        next_action="Submit",
    )
    assert contract.task_id == "task-001"
    assert contract.status == "verified"
    assert contract.work_completed == "Task done"
    assert "bash" in contract.tools_used
    assert contract.validation["model_calls"] == 1
    assert contract.validation["files_read"] == 1
    assert contract.validation["files_written"] == 1
    assert contract.limitations == ["Limitation 1"]
    assert contract.next_action == "Submit"


def test_summary():
    r = ProofCarryingRecorder("task-001")
    s = r.summary()
    assert s["task_id"] == "task-001"
    assert s["tool_calls"] == 0
    assert s["model_calls"] == 0


def test_sha256_of_file_nonexistent():
    assert sha256_of_file("/app/nonexistent_file_xyz.txt") is None
