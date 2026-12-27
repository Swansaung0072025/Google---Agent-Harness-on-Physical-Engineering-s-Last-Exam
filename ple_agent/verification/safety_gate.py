"""Safety gate: reject deliverables that fail mandatory safety or feasibility checks.

Task 4 from the backlog. This gate runs before deliverable packaging and
before any cost optimization. An unsafe deliverable is rejected even when
doing so reduces completeness or score. Partial credit on an unsafe design
is never acceptable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SafetyCheck:
    check_id: str
    description: str
    category: str  # "safety" / "feasibility" / "code_clause" / "geometry"
    mandatory: bool = True
    passed: bool = False
    detail: str = ""


@dataclass
class SafetyGateResult:
    passed: bool
    mandatory_failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checks: list[SafetyCheck] = field(default_factory=list)

    @property
    def rejection_reason(self) -> str | None:
        if self.passed:
            return None
        return "Mandatory safety/feasibility check failed: " + "; ".join(self.mandatory_failures)


class SafetyGate:
    """Evaluates mandatory safety and feasibility constraints.

    A deliverable passes only when every mandatory check passes. Non-mandatory
    checks produce warnings but do not block packaging.
    """

    def __init__(self):
        self.checks: list[SafetyCheck] = []

    def add_check(
        self,
        check_id: str,
        description: str,
        category: str,
        mandatory: bool = True,
        passed: bool = False,
        detail: str = "",
    ) -> SafetyCheck:
        check = SafetyCheck(
            check_id=check_id,
            description=description,
            category=category,
            mandatory=mandatory,
            passed=passed,
            detail=detail,
        )
        self.checks.append(check)
        return check

    def evaluate(self) -> SafetyGateResult:
        mandatory_failures = []
        warnings = []
        for c in self.checks:
            if c.mandatory and not c.passed:
                mandatory_failures.append(f"{c.check_id}: {c.detail or c.description}")
            elif not c.mandatory and not c.passed:
                warnings.append(f"{c.check_id}: {c.detail or c.description}")
        return SafetyGateResult(
            passed=len(mandatory_failures) == 0,
            mandatory_failures=mandatory_failures,
            warnings=warnings,
            checks=list(self.checks),
        )

    def can_package(self) -> bool:
        """Return True only when all mandatory safety checks pass."""
        return self.evaluate().passed

    def summary(self) -> dict[str, Any]:
        result = self.evaluate()
        return {
            "passed": result.passed,
            "mandatory_checks": sum(1 for c in self.checks if c.mandatory),
            "mandatory_failures": len(result.mandatory_failures),
            "warnings": len(result.warnings),
            "total_checks": len(self.checks),
        }
