"""Failure taxonomy: classify task failures into 15 categories.

Task 3 from the backlog. After a dev run, classify every failed task into
one of 15 failure categories. Turns one run into a permanent, prioritized
fix list instead of ad hoc patching.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

FAILURE_CATEGORIES = [
    "wrong_task_interpretation",
    "missed_source_document",
    "incorrect_revision_selection",
    "missing_engineering_input",
    "incorrect_assumption",
    "mathematical_error",
    "unit_conversion_error",
    "incorrect_standard",
    "tool_failure",
    "cad_bim_failure",
    "missing_deliverable",
    "formatting_failure",
    "safety_violation",
    "incomplete_verification",
    "time_management_failure",
]


@dataclass
class FailureRecord:
    task_id: str
    category: str
    detail: str
    severity: str = "medium"  # "low" / "medium" / "high" / "critical"
    reproducible: bool = False


class FailureTaxonomy:
    """Classifies and tracks task failures."""

    def __init__(self):
        self.records: list[FailureRecord] = []

    def classify(
        self,
        task_id: str,
        category: str,
        detail: str,
        severity: str = "medium",
        reproducible: bool = False,
    ) -> FailureRecord:
        if category not in FAILURE_CATEGORIES:
            category = "incorrect_assumption"  # fallback
        record = FailureRecord(
            task_id=task_id,
            category=category,
            detail=detail,
            severity=severity,
            reproducible=reproducible,
        )
        self.records.append(record)
        return record

    def by_category(self) -> dict[str, list[FailureRecord]]:
        result: dict[str, list[FailureRecord]] = {c: [] for c in FAILURE_CATEGORIES}
        for r in self.records:
            result.setdefault(r.category, []).append(r)
        return result

    def by_severity(self, severity: str) -> list[FailureRecord]:
        return [r for r in self.records if r.severity == severity]

    def critical_failures(self) -> list[FailureRecord]:
        return [r for r in self.records if r.severity == "critical"]

    def summary(self) -> dict[str, Any]:
        by_cat = self.by_category()
        return {
            "total_failures": len(self.records),
            "by_category": {k: len(v) for k, v in by_cat.items() if v},
            "critical": len(self.critical_failures()),
            "high": len(self.by_severity("high")),
            "medium": len(self.by_severity("medium")),
            "low": len(self.by_severity("low")),
            "most_common": max(by_cat, key=lambda k: len(by_cat[k])) if self.records else None,
        }

    def priority_fixes(self, top_n: int = 5) -> list[str]:
        """Return the top N failure categories by count for prioritized fixing."""
        by_cat = self.by_category()
        sorted_cats = sorted(by_cat.items(), key=lambda x: len(x[1]), reverse=True)
        return [cat for cat, records in sorted_cats[:top_n] if records]
