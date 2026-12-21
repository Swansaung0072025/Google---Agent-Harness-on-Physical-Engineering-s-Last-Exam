"""Constraint verification: requirement matrix and constraint checking.

Tracks each requirement (from drawings, specs, codes) with source traceability
and verification status: Pass / Fail / Not Applicable / Unverified / Blocked.
Never labels an unresolved critical requirement as passed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class ConstraintStatus:
    PASS = "Pass"
    FAIL = "Fail"
    NA = "Not Applicable"
    UNVERIFIED = "Unverified"
    BLOCKED = "Blocked by missing information"


@dataclass
class ConstraintRecord:
    requirement_id: str
    description: str
    source_file: str
    source_location: str  # page / sheet / cell / drawing reference
    revision: str | None
    requirement_type: str  # "numerical" / "geometry" / "document" / "code_clause"
    expected_value: Any | None
    actual_value: Any | None = None
    status: str = ConstraintStatus.UNVERIFIED
    verification_method: str = ""
    detail: str = ""

    def is_critical_unresolved(self) -> bool:
        return self.status in (
            ConstraintStatus.UNVERIFIED,
            ConstraintStatus.BLOCKED,
        )


class ConstraintVerifier:
    """Maintains a requirement matrix and verifies each constraint."""

    def __init__(self):
        self.records: list[ConstraintRecord] = []

    def add(
        self,
        requirement_id: str,
        description: str,
        source_file: str,
        source_location: str,
        revision: str | None = None,
        requirement_type: str = "numerical",
        expected_value: Any = None,
    ) -> ConstraintRecord:
        rec = ConstraintRecord(
            requirement_id=requirement_id,
            description=description,
            source_file=source_file,
            source_location=source_location,
            revision=revision,
            requirement_type=requirement_type,
            expected_value=expected_value,
        )
        self.records.append(rec)
        return rec

    def verify_numeric(
        self,
        requirement_id: str,
        actual: float,
        tolerance_pct: float = 5.0,
    ) -> ConstraintRecord | None:
        for rec in self.records:
            if rec.requirement_id == requirement_id and rec.expected_value is not None:
                exp = float(rec.expected_value)
                tol = abs(exp) * tolerance_pct / 100.0
                if abs(actual - exp) <= tol:
                    rec.status = ConstraintStatus.PASS
                    rec.actual_value = actual
                    rec.verification_method = "numeric recomputation"
                    rec.detail = f"actual {actual} within {tolerance_pct}% of expected {exp}"
                else:
                    rec.status = ConstraintStatus.FAIL
                    rec.actual_value = actual
                    rec.verification_method = "numeric recomputation"
                    rec.detail = f"actual {actual} deviates from expected {exp} by >{tolerance_pct}%"
                return rec
        return None

    def verify_boolean(self, requirement_id: str, condition: bool, detail: str = "") -> ConstraintRecord | None:
        for rec in self.records:
            if rec.requirement_id == requirement_id:
                rec.status = ConstraintStatus.PASS if condition else ConstraintStatus.FAIL
                rec.actual_value = condition
                rec.verification_method = "boolean check"
                rec.detail = detail or ("condition met" if condition else "condition not met")
                return rec
        return None

    def mark_unverified(self, requirement_id: str, reason: str = "") -> ConstraintRecord | None:
        for rec in self.records:
            if rec.requirement_id == requirement_id:
                rec.status = ConstraintStatus.UNVERIFIED
                rec.detail = reason or "verification not performed"
                return rec
        return None

    def summary(self) -> dict[str, Any]:
        total = len(self.records)
        counts = {s: 0 for s in (
            ConstraintStatus.PASS, ConstraintStatus.FAIL,
            ConstraintStatus.NA, ConstraintStatus.UNVERIFIED,
            ConstraintStatus.BLOCKED,
        )}
        for rec in self.records:
            counts[rec.status] = counts.get(rec.status, 0) + 1
        critical_unresolved = sum(
            1 for r in self.records if r.is_critical_unresolved()
        )
        return {
            "total": total,
            "passed": counts[ConstraintStatus.PASS],
            "failed": counts[ConstraintStatus.FAIL],
            "na": counts[ConstraintStatus.NA],
            "unverified": counts[ConstraintStatus.UNVERIFIED],
            "blocked": counts[ConstraintStatus.BLOCKED],
            "critical_unresolved": critical_unresolved,
            "pass_rate": round(counts[ConstraintStatus.PASS] / total, 4) if total else 1.0,
        }

    def requirement_matrix_rows(self) -> list[list[str]]:
        """Rows for a markdown requirement matrix."""
        rows = []
        for r in self.records:
            rows.append([
                r.requirement_id, r.description, r.source_file,
                r.source_location, r.revision or "-",
                r.requirement_type, str(r.expected_value),
                str(r.actual_value), r.status, r.detail,
            ])
        return rows
