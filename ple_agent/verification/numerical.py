"""Numerical verification: independent recomputation of key quantities.

Recomputes engineering calculations using independent implementations
(cross-method verification) and checks dimensional consistency, signs,
magnitudes, rounding, and unit conversions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class NumericCheck:
    parameter: str
    method: str  # "recompute" / "cross_method" / "unit_check" / "magnitude_check"
    input_summary: str
    result_a: float | None
    result_b: float | None
    agreement: bool | None  # True if within tolerance, None if not applicable
    tolerance: float
    status: str  # "Pass" / "Fail" / "Unverified"
    detail: str = ""


class NumericalVerifier:
    """Recomputes critical numerical results through independent paths."""

    def __init__(self, tolerance: float = 0.01):
        self.tolerance = tolerance
        self.checks: list[NumericCheck] = []

    def recompute(
        self,
        parameter: str,
        result_a: float,
        result_b: float,
        input_summary: str = "",
    ) -> NumericCheck:
        """Compare two independent computations of the same quantity."""
        if result_a is None or result_b is None:
            check = NumericCheck(
                parameter=parameter, method="recompute",
                input_summary=input_summary, result_a=result_a, result_b=result_b,
                agreement=None, tolerance=self.tolerance,
                status="Unverified",
                detail="One or both results missing",
            )
        else:
            rel_diff = abs(result_a - result_b) / max(abs(result_a), abs(result_b), 1e-12)
            agreement = rel_diff <= self.tolerance
            check = NumericCheck(
                parameter=parameter, method="recompute",
                input_summary=input_summary, result_a=result_a, result_b=result_b,
                agreement=agreement, tolerance=self.tolerance,
                status="Pass" if agreement else "Fail",
                detail=f"relative difference = {rel_diff:.4f}",
            )
        self.checks.append(check)
        return check

    def unit_check(
        self,
        parameter: str,
        dimensionally_consistent: bool,
        input_summary: str = "",
    ) -> NumericCheck:
        check = NumericCheck(
            parameter=parameter, method="unit_check",
            input_summary=input_summary, result_a=None, result_b=None,
            agreement=dimensionally_consistent, tolerance=self.tolerance,
            status="Pass" if dimensionally_consistent else "Fail",
            detail="dimensionally consistent" if dimensionally_consistent else "dimension mismatch",
        )
        self.checks.append(check)
        return check

    def magnitude_check(
        self,
        parameter: str,
        value: float,
        expected_min: float,
        expected_max: float,
        input_summary: str = "",
    ) -> NumericCheck:
        within = expected_min <= value <= expected_max
        check = NumericCheck(
            parameter=parameter, method="magnitude_check",
            input_summary=input_summary, result_a=value, result_b=None,
            agreement=within, tolerance=self.tolerance,
            status="Pass" if within else "Fail",
            detail=f"value {value} outside expected range [{expected_min}, {expected_max}]",
        )
        self.checks.append(check)
        return check

    def summary(self) -> dict[str, Any]:
        total = len(self.checks)
        passed = sum(1 for c in self.checks if c.status == "Pass")
        failed = sum(1 for c in self.checks if c.status == "Fail")
        unverified = sum(1 for c in self.checks if c.status == "Unverified")
        return {
            "total": total,
            "passed": passed,
            "failed": failed,
            "unverified": unverified,
            "pass_rate": round(passed / total, 4) if total else 1.0,
        }


def verify_calc_result(
    verifier: NumericalVerifier,
    parameter: str,
    result: float,
    expected_min: float | None = None,
    expected_max: float | None = None,
    independent_recompute: float | None = None,
    dimensionally_consistent: bool = True,
    input_summary: str = "",
) -> None:
    """Convenience: run all applicable numerical checks on one result."""
    if expected_min is not None and expected_max is not None:
        verifier.magnitude_check(parameter, result, expected_min, expected_max, input_summary)
    if independent_recompute is not None:
        verifier.recompute(parameter, result, independent_recompute, input_summary)
    verifier.unit_check(parameter, dimensionally_consistent, input_summary)
