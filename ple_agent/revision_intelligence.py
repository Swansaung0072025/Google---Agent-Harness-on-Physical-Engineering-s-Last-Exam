"""Document revision intelligence: detect latest revisions, superseded docs, and conflicts.

Task 14 from the backlog. PLE tasks contain complex project folders with
multiple file types and revisions. This module identifies the latest revision,
superseded documents, conflicting values, changed dimensions, review comments,
outstanding issues, and approval status. Never silently resolve a conflict
by choosing whichever value is convenient.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class RevisionInfo:
    file_path: str
    revision_label: str
    is_latest: bool = False
    superseded_by: str | None = None
    changed_fields: list[str] = field(default_factory=list)


@dataclass
class ConflictRecord:
    field_name: str
    values: list[tuple[str, Any]]  # (source_file, value)
    resolution: str = "unresolved"
    rationale: str = ""


class RevisionIntelligence:
    """Analyzes document revisions and detects conflicts."""

    def __init__(self):
        self.revisions: list[RevisionInfo] = []
        self.conflicts: list[ConflictRecord] = []

    def register_revision(
        self,
        file_path: str,
        revision_label: str,
        is_latest: bool = False,
        superseded_by: str | None = None,
        changed_fields: list[str] | None = None,
    ) -> RevisionInfo:
        info = RevisionInfo(
            file_path=file_path,
            revision_label=revision_label,
            is_latest=is_latest,
            superseded_by=superseded_by,
            changed_fields=changed_fields or [],
        )
        self.revisions.append(info)
        return info

    def detect_conflicts(
        self, field_name: str, sources: list[tuple[str, Any]]
    ) -> ConflictRecord | None:
        """Detect conflicting values for the same field across sources."""
        unique_values = set(str(v) for _, v in sources)
        if len(unique_values) <= 1:
            return None
        conflict = ConflictRecord(
            field_name=field_name,
            values=list(sources),
            resolution="unresolved",
            rationale="Multiple distinct values found; requires human review",
        )
        self.conflicts.append(conflict)
        return conflict

    def resolve_conflict(
        self, field_name: str, chosen_source: str, rationale: str
    ) -> ConflictRecord | None:
        for c in self.conflicts:
            if c.field_name == field_name:
                c.resolution = f"resolved: {chosen_source}"
                c.rationale = rationale
                return c
        return None

    def latest_revision_for(self, base_name: str) -> RevisionInfo | None:
        candidates = [r for r in self.revisions if base_name in r.file_path]
        if not candidates:
            return None
        latest = [r for r in candidates if r.is_latest]
        return latest[0] if latest else max(candidates, key=lambda r: r.revision_label)

    def superseded_files(self) -> list[str]:
        return [r.file_path for r in self.revisions if r.superseded_by is not None]

    def summary(self) -> dict[str, Any]:
        return {
            "total_revisions": len(self.revisions),
            "latest_count": sum(1 for r in self.revisions if r.is_latest),
            "superseded_count": len(self.superseded_files()),
            "unresolved_conflicts": sum(1 for c in self.conflicts if c.resolution == "unresolved"),
            "total_conflicts": len(self.conflicts),
        }
