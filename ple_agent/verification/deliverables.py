"""Deliverable verification: confirm required output files exist at correct paths
with correct formats and non-empty content.
"""

from __future__ import annotations

from dataclasses import dataclass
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


class DeliverableCompletenessChecker:
    """Parse a task prompt for required deliverable paths and verify each exists.

    Task 7 from the backlog. Catches the most common silent failure: a
    required file that was never created. Parses the task instruction for
    file paths (patterns like /path/to/file.ext or quoted paths) and checks
    each one against the container.
    """

    def __init__(self):
        self.required_paths: list[str] = []
        self.found_paths: list[str] = []
        self.missing_paths: list[str] = []

    def extract_required_paths(self, instruction: str) -> list[str]:
        """Extract file paths from a task instruction string."""
        import re
        # Match paths with extensions (e.g., /app/output/report.pdf)
        pattern = r"(?:^|\s|['\"])(/[\w./-]+\.[a-zA-Z0-9]{1,6})(?:['\"]|$)"
        matches = re.findall(pattern, instruction)
        # Also match relative paths with extensions
        pattern2 = r"(?:^|\s|['\"])([\w./-]+\.[a-zA-Z0-9]{1,6})(?:['\"]|$)"
        matches2 = re.findall(pattern2, instruction)
        all_paths = list(dict.fromkeys(matches + matches2))
        self.required_paths = all_paths
        return all_paths

    def check_paths(self, existing_paths: list[str]) -> dict[str, Any]:
        """Check which required paths exist in the container."""
        existing_set = set(existing_paths)
        self.found_paths = [p for p in self.required_paths if p in existing_set]
        self.missing_paths = [p for p in self.required_paths if p not in existing_set]
        return {
            "required": len(self.required_paths),
            "found": len(self.found_paths),
            "missing": len(self.missing_paths),
            "missing_paths": self.missing_paths,
            "complete": len(self.missing_paths) == 0,
        }
