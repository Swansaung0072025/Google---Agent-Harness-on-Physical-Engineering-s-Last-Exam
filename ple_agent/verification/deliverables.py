"""Deliverable verification: confirm required output files exist at correct paths
with correct formats and non-empty content.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class DeliverableCheck:
    path: str
    expected_format: str
    exists: bool
    nonempty: bool
    format_ok: bool
    status: str  # "Pass" / "Fail" / "Unverified"
    detail: str = ""

    @classmethod
    def from_read_result(
        cls, path: str, expected_format: str, ok: bool, size: int,
    ) -> "DeliverableCheck":
        exists = ok
        nonempty = ok and size > 0
        ext = Path(path).suffix.lower().lstrip(".")
        format_ok = (ext == expected_format.lstrip(".")) if expected_format else True
        if not exists:
            status = "Fail"
            detail = "file not found"
        elif not nonempty:
            status = "Fail"
            detail = "file is empty"
        elif not format_ok:
            status = "Fail"
            detail = f"extension .{ext} does not match expected {expected_format}"
        else:
            status = "Pass"
            detail = f"{size} bytes, format OK"
        return cls(
            path=path, expected_format=expected_format, exists=exists,
            nonempty=nonempty, format_ok=format_ok, status=status, detail=detail,
        )


class DeliverableVerifier:
    """Verifies that all required deliverables exist and are valid."""

    def __init__(self):
        self.checks: list[DeliverableCheck] = []

    def add(self, path: str, expected_format: str, ok: bool, size: int = 0) -> DeliverableCheck:
        check = DeliverableCheck.from_read_result(path, expected_format, ok, size)
        self.checks.append(check)
        return check

    def summary(self) -> dict[str, Any]:
        total = len(self.checks)
        passed = sum(1 for c in self.checks if c.status == "Pass")
        failed = sum(1 for c in self.checks if c.status == "Fail")
        return {
            "total": total,
            "passed": passed,
            "failed": failed,
            "pass_rate": round(passed / total, 4) if total else 1.0,
        }
