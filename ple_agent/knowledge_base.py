"""Cross-task knowledge base: store and retrieve reusable engineering patterns.

Task 11 from the backlog. After solving a task, extract reusable patterns
(e.g., cable sizing per NEC, deflection check procedure) into a knowledge
store. Later tasks benefit from earlier ones. Patterns are stored as
structured entries with discipline, topic, procedure, and source task.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any


@dataclass
class KnowledgeEntry:
    entry_id: str
    discipline: str  # "structural" / "civil" / "electrical" / "mechanical"
    topic: str
    procedure: str
    source_task: str = ""
    tags: list[str] = field(default_factory=list)
    confidence: float = 1.0
    times_used: int = 0


class KnowledgeBase:
    """Stores and retrieves reusable engineering patterns across tasks."""

    def __init__(self, storage_path: str | None = None):
        self.entries: list[KnowledgeEntry] = []
        self.storage_path = storage_path
        if storage_path and Path(storage_path).exists():
            self._load()

    def add(
        self,
        entry_id: str,
        discipline: str,
        topic: str,
        procedure: str,
        source_task: str = "",
        tags: list[str] | None = None,
        confidence: float = 1.0,
    ) -> KnowledgeEntry:
        entry = KnowledgeEntry(
            entry_id=entry_id,
            discipline=discipline,
            topic=topic,
            procedure=procedure,
            source_task=source_task,
            tags=tags or [],
            confidence=confidence,
        )
        self.entries.append(entry)
        return entry

    def search(self, query: str, discipline: str | None = None) -> list[KnowledgeEntry]:
        """Simple keyword search over topic, procedure, and tags."""
        query_lower = query.lower()
        results = []
        for e in self.entries:
            if discipline and e.discipline != discipline:
                continue
            searchable = f"{e.topic} {e.procedure} {' '.join(e.tags)}".lower()
            if query_lower in searchable:
                e.times_used += 1
                results.append(e)
        return results

    def by_discipline(self, discipline: str) -> list[KnowledgeEntry]:
        return [e for e in self.entries if e.discipline == discipline]

    def by_topic(self, topic: str) -> list[KnowledgeEntry]:
        return [e for e in self.entries if e.topic == topic]

    def save(self) -> None:
        if not self.storage_path:
            return
        Path(self.storage_path).parent.mkdir(parents=True, exist_ok=True)
        data = [asdict(e) for e in self.entries]
        Path(self.storage_path).write_text(json.dumps(data, indent=2))

    def _load(self) -> None:
        try:
            data = json.loads(Path(self.storage_path).read_text())
            for d in data:
                self.entries.append(KnowledgeEntry(**d))
        except Exception:
            pass

    def summary(self) -> dict[str, Any]:
        disciplines = {}
        for e in self.entries:
            disciplines[e.discipline] = disciplines.get(e.discipline, 0) + 1
        return {
            "total_entries": len(self.entries),
            "by_discipline": disciplines,
            "most_used": sorted(self.entries, key=lambda e: e.times_used, reverse=True)[:5],
        }
