"""Evidence ledger: traceable record of every engineering input.

Task 8 from the backlog. Every important engineering input must have a
source file, page/sheet/cell reference, extracted value, unit, confidence,
revision, and verification status. This prevents fabricated assumptions
from entering calculations.

Audit note: document_intelligence already records source file and method
but not page/cell/unit/confidence/revision. This module fills that gap.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class EvidenceEntry:
    entry_id: str
    source_file: str
    source_location: str  # page / sheet / cell / drawing reference
    extracted_value: Any
    unit: str = ""
    confidence: float = 1.0  # 0.0 to 1.0
    revision: str | None = None
    independently_verified: bool = False
    verification_method: str = ""
    detail: str = ""


class EvidenceLedger:
    """Maintains a structured evidence ledger for all engineering inputs."""

    def __init__(self):
        self.entries: list[EvidenceEntry] = []

    def add(
        self,
        entry_id: str,
        source_file: str,
        source_location: str,
        extracted_value: Any,
        unit: str = "",
        confidence: float = 1.0,
        revision: str | None = None,
        independently_verified: bool = False,
        verification_method: str = "",
        detail: str = "",
    ) -> EvidenceEntry:
        entry = EvidenceEntry(
            entry_id=entry_id,
            source_file=source_file,
            source_location=source_location,
            extracted_value=extracted_value,
            unit=unit,
            confidence=confidence,
            revision=revision,
            independently_verified=independently_verified,
            verification_method=verification_method,
            detail=detail,
        )
        self.entries.append(entry)
        return entry

    def mark_verified(self, entry_id: str, method: str = "") -> EvidenceEntry | None:
        for e in self.entries:
            if e.entry_id == entry_id:
                e.independently_verified = True
                e.verification_method = method or e.verification_method
                return e
        return None

    def low_confidence(self, threshold: float = 0.7) -> list[EvidenceEntry]:
        return [e for e in self.entries if e.confidence < threshold]

    def unverified(self) -> list[EvidenceEntry]:
        return [e for e in self.entries if not e.independently_verified]

    def by_source(self, source_file: str) -> list[EvidenceEntry]:
        return [e for e in self.entries if e.source_file == source_file]

    def summary(self) -> dict[str, Any]:
        total = len(self.entries)
        verified = sum(1 for e in self.entries if e.independently_verified)
        low_conf = len(self.low_confidence())
        return {
            "total_entries": total,
            "verified": verified,
            "unverified": total - verified,
            "low_confidence": low_conf,
            "verification_rate": round(verified / total, 4) if total else 1.0,
        }
