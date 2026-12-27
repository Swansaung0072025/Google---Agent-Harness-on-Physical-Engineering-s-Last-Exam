"""Held-out generalization test: measure whether improvements transfer.

Task 5 from the backlog. Split the 29 public dev tasks into train and test
folds. Measure whether improvements on train tasks transfer to test tasks.
The hidden 56 tasks are the real test; this provides useful but not
definitive evidence of generalization.

Uses task-family stratification where possible.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any


@dataclass
class TaskResult:
    task_id: str
    discipline: str
    score: float
    safety_passed: bool
    deliverables_complete: bool


@dataclass
class GeneralizationReport:
    train_mean_score: float
    test_mean_score: float
    train_safety_rate: float
    test_safety_rate: float
    generalization_gap: float
    overfitting_risk: str  # "low" / "medium" / "high"
    details: dict[str, Any] = field(default_factory=dict)


class GeneralizationTester:
    """Stratified train/test split and generalization measurement."""

    def __init__(self, seed: int = 42):
        self.seed = seed
        self.rng = random.Random(seed)

    def stratified_split(
        self,
        tasks: list[dict[str, Any]],
        test_fraction: float = 0.3,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Split tasks into train and test sets, stratified by discipline."""
        by_discipline: dict[str, list[dict[str, Any]]] = {}
        for t in tasks:
            by_discipline.setdefault(t.get("discipline", "unknown"), []).append(t)

        train, test = [], []
        for disc, disc_tasks in by_discipline.items():
            shuffled = list(disc_tasks)
            self.rng.shuffle(shuffled)
            n_test = max(1, int(len(shuffled) * test_fraction))
            test.extend(shuffled[:n_test])
            train.extend(shuffled[n_test:])

        return train, test

    def evaluate(
        self,
        train_results: list[TaskResult],
        test_results: list[TaskResult],
    ) -> GeneralizationReport:
        train_scores = [r.score for r in train_results]
        test_scores = [r.score for r in test_results]
        train_mean = sum(train_scores) / len(train_scores) if train_scores else 0.0
        test_mean = sum(test_scores) / len(test_scores) if test_scores else 0.0
        train_safety = sum(1 for r in train_results if r.safety_passed) / len(train_results) if train_results else 1.0
        test_safety = sum(1 for r in test_results if r.safety_passed) / len(test_results) if test_results else 1.0

        gap = train_mean - test_mean
        if gap > 0.1:
            risk = "high"
        elif gap > 0.05:
            risk = "medium"
        else:
            risk = "low"

        return GeneralizationReport(
            train_mean_score=round(train_mean, 4),
            test_mean_score=round(test_mean, 4),
            train_safety_rate=round(train_safety, 4),
            test_safety_rate=round(test_safety, 4),
            generalization_gap=round(gap, 4),
            overfitting_risk=risk,
            details={
                "train_count": len(train_results),
                "test_count": len(test_results),
            },
        )
