"""Task difficulty scorer: estimate task complexity before execution.

Task 12 from the backlog. Scores each task's difficulty so the harness can
allocate more time to hard tasks and less to easy ones. Uses heuristics
based on instruction length, file count, discipline, and deliverable count.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class DifficultyScore:
    score: float  # 0.0 (trivial) to 1.0 (very hard)
    estimated_minutes: float
    factors: dict[str, float]


class TaskDifficultyScorer:
    """Estimate task difficulty from available signals."""

    # Base time budgets by discipline (minutes)
    BASE_MINUTES = {
        "structural": 60,
        "civil": 90,
        "electrical": 60,
        "mechanical": 90,
    }

    def score(
        self,
        instruction: str,
        file_count: int = 0,
        deliverable_count: int = 0,
        discipline: str = "",
        has_cad: bool = False,
        has_spreadsheets: bool = False,
    ) -> DifficultyScore:
        factors: dict[str, float] = {}

        # Instruction length (longer = more complex)
        instr_len = len(instruction)
        factors["instruction_length"] = min(1.0, instr_len / 5000.0)

        # File count (more files = more complex)
        factors["file_count"] = min(1.0, file_count / 20.0)

        # Deliverable count
        factors["deliverable_count"] = min(1.0, deliverable_count / 5.0)

        # CAD files add complexity
        factors["has_cad"] = 0.3 if has_cad else 0.0

        # Spreadsheets add complexity
        factors["has_spreadsheets"] = 0.2 if has_spreadsheets else 0.0

        # Discipline base difficulty
        discipline_weight = {
            "structural": 0.4,
            "civil": 0.5,
            "electrical": 0.35,
            "mechanical": 0.45,
        }
        factors["discipline"] = discipline_weight.get(discipline.lower(), 0.4)

        # Weighted sum
        weights = {
            "instruction_length": 0.2,
            "file_count": 0.2,
            "deliverable_count": 0.15,
            "has_cad": 0.1,
            "has_spreadsheets": 0.05,
            "discipline": 0.3,
        }
        score = sum(factors[k] * weights[k] for k in weights)
        score = min(1.0, max(0.0, score))

        base = self.BASE_MINUTES.get(discipline.lower(), 60)
        estimated = base * (0.5 + score)  # 0.5x to 1.5x base

        return DifficultyScore(
            score=round(score, 3),
            estimated_minutes=round(estimated, 1),
            factors=factors,
        )
