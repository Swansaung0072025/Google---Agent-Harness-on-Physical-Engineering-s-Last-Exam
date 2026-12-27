"""Tests for the new backlog modules (Tasks 3-15)."""

from __future__ import annotations

import tempfile
from pathlib import Path

# Task 3: Failure taxonomy
from ple_agent.failure_taxonomy import FailureTaxonomy, FAILURE_CATEGORIES

# Task 4: Safety gate
from ple_agent.verification.safety_gate import SafetyGate

# Task 5: Generalization test
from ple_agent.generalization_test import GeneralizationTester, TaskResult

# Task 7: Deliverable completeness
from ple_agent.verification.deliverables import DeliverableCompletenessChecker

# Task 8: Evidence ledger
from ple_agent.evidence_ledger import EvidenceLedger

# Task 9: Quality review
from ple_agent.verification.quality_review import (
    QualityReview, run_adversarial_review, ADVERSARIAL_QUESTIONS,
)

# Task 10: Checkpoint
from ple_agent.checkpoint import CheckpointManager, TaskCheckpoint

# Task 11: Knowledge base
from ple_agent.knowledge_base import KnowledgeBase

# Task 12: Difficulty scorer
from ple_agent.difficulty_scorer import TaskDifficultyScorer

# Task 13: Numerical cross-method
from ple_agent.verification.numerical import (
    NumericalVerifier, cross_method_verify, dual_calculation_check,
)

# Task 14: Revision intelligence
from ple_agent.revision_intelligence import RevisionIntelligence

# Task 15: Geometry
from ple_agent.verification.geometry import GeometryVerifier


def test_failure_taxonomy_classify():
    ft = FailureTaxonomy()
    r = ft.classify("t1", "mathematical_error", "wrong formula")
    assert r.category == "mathematical_error"
    assert ft.summary()["total_failures"] == 1
    assert "mathematical_error" in ft.priority_fixes()


def test_failure_taxonomy_invalid_category():
    ft = FailureTaxonomy()
    r = ft.classify("t2", "nonexistent_category", "detail")
    assert r.category == "incorrect_assumption"  # fallback


def test_safety_gate_pass():
    sg = SafetyGate()
    sg.add_check("s1", "safety check 1", "safety", mandatory=True, passed=True)
    result = sg.evaluate()
    assert result.passed
    assert sg.can_package()


def test_safety_gate_fail():
    sg = SafetyGate()
    sg.add_check("s1", "safety check 1", "safety", mandatory=True, passed=False, detail="failed")
    result = sg.evaluate()
    assert not result.passed
    assert not sg.can_package()
    assert "s1" in result.mandatory_failures[0]


def test_safety_gate_warning():
    sg = SafetyGate()
    sg.add_check("w1", "warning check", "safety", mandatory=False, passed=False)
    result = sg.evaluate()
    assert result.passed  # non-mandatory doesn't block
    assert len(result.warnings) == 1


def test_generalization_stratified_split():
    tester = GeneralizationTester(seed=42)
    tasks = [
        {"task_id": f"t{i}", "discipline": d}
        for i, d in enumerate(["structural"] * 5 + ["civil"] * 5 + ["electrical"] * 5)
    ]
    train, test = tester.stratified_split(tasks, test_fraction=0.3)
    assert len(train) + len(test) == len(tasks)
    # Each discipline should be represented in both sets
    train_discs = {t["discipline"] for t in train}
    test_discs = {t["discipline"] for t in test}
    assert train_discs == test_discs


def test_generalization_evaluate():
    tester = GeneralizationTester()
    train = [TaskResult("t1", "structural", 0.8, True, True)]
    test = [TaskResult("t2", "structural", 0.7, True, True)]
    report = tester.evaluate(train, test)
    assert report.train_mean_score == 0.8
    assert report.test_mean_score == 0.7
    assert report.generalization_gap == 0.1


def test_deliverable_completeness_extract():
    checker = DeliverableCompletenessChecker()
    paths = checker.extract_required_paths("Write output to /app/out/report.md and /app/data.csv")
    assert "/app/out/report.md" in paths
    assert "/app/data.csv" in paths


def test_deliverable_completeness_check():
    checker = DeliverableCompletenessChecker()
    checker.required_paths = ["/app/a.txt", "/app/b.txt"]
    result = checker.check_paths(["/app/a.txt"])
    assert result["found"] == 1
    assert result["missing"] == 1
    assert not result["complete"]


def test_evidence_ledger():
    ledger = EvidenceLedger()
    ledger.add("e1", "doc.pdf", "page 3", 45.0, unit="kip", confidence=0.9)
    assert ledger.summary()["total_entries"] == 1
    assert ledger.summary()["unverified"] == 1
    ledger.mark_verified("e1", "independent calc")
    assert ledger.summary()["verified"] == 1
    assert len(ledger.low_confidence(0.95)) == 1


def test_quality_review_adversarial():
    qr = QualityReview()
    run_adversarial_review(qr, constraints_verified=0, constraints_total=5, deliverables_missing=2)
    assert len(qr.items) == len(ADVERSARIAL_QUESTIONS)
    high_risk = qr.high_risk_items()
    assert len(high_risk) > 0


def test_checkpoint_save_load():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = CheckpointManager(checkpoint_dir=tmpdir)
        ckpt = TaskCheckpoint(task_id="test1", phase=3, phase_name="Evidence")
        path = mgr.save(ckpt)
        assert Path(path).exists()
        loaded = mgr.load_latest("test1")
        assert loaded is not None
        assert loaded.phase == 3
        assert mgr.has_checkpoint("test1")
        mgr.delete("test1")
        assert not mgr.has_checkpoint("test1")


def test_knowledge_base():
    with tempfile.TemporaryDirectory() as tmpdir:
        kb = KnowledgeBase(storage_path=str(Path(tmpdir) / "kb.json"))
        kb.add("k1", "structural", "tension check", "phi*Fy*Ag", tags=["steel"])
        results = kb.search("tension")
        assert len(results) == 1
        kb.save()
        # Reload
        kb2 = KnowledgeBase(storage_path=str(Path(tmpdir) / "kb.json"))
        assert len(kb2.entries) == 1


def test_difficulty_scorer():
    scorer = TaskDifficultyScorer()
    result = scorer.score(
        instruction="Design a steel beam",
        file_count=5,
        deliverable_count=2,
        discipline="structural",
        has_cad=True,
    )
    assert 0.0 <= result.score <= 1.0
    assert result.estimated_minutes > 0
    assert "instruction_length" in result.factors


def test_numerical_cross_method():
    v = NumericalVerifier()
    check = cross_method_verify(v, "stress", 100.0, 100.5, "analytical", "numerical")
    assert check.status == "Pass"  # within 1% tolerance
    checks = dual_calculation_check(v, "force", 50.0, 50.0)
    assert len(checks) == 2


def test_revision_intelligence():
    ri = RevisionIntelligence()
    ri.register_revision("doc_v1.pdf", "v1", is_latest=False, superseded_by="doc_v2.pdf")
    ri.register_revision("doc_v2.pdf", "v2", is_latest=True)
    assert ri.latest_revision_for("doc") is not None
    assert ri.latest_revision_for("doc").is_latest
    assert len(ri.superseded_files()) == 1
    # Conflict detection
    conflict = ri.detect_conflicts("load", [("doc_v1.pdf", 45), ("doc_v2.pdf", 50)])
    assert conflict is not None
    assert conflict.resolution == "unresolved"


def test_geometry_verifier_enhanced():
    gv = GeometryVerifier()
    # Dimension check
    gv.validate_drawing_dimensions("dim1", [10.0, 20.0], [10.0, 20.1], tolerance_pct=1.0)
    # Equipment clearance
    gv.equipment_clearance_check("clr1", {"x": 0, "y": 0, "z": 0, "radius": 1}, {"x": 5, "y": 0, "z": 0, "radius": 1}, 1.0)
    summary = gv.summary()
    assert summary["total"] >= 2
