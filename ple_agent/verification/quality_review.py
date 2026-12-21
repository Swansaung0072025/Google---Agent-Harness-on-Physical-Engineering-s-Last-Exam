"""Quality review / adversarial review pass.

Prompts the model to challenge its own conclusions: identify the most likely
wrong assumption, overlooked document, incorrect conversion, unchecked
constraint, and any unresolved conflicts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ReviewItem:
    area: str
    question: str
    finding: str
    risk: str  # "low" / "medium" / "high"
    action: str


class QualityReview:
    """Adversarial review of engineering conclusions before finalization."""

    def __init__(self):
        self.items: list[ReviewItem] = []

    def add(self, area: str, question: str, finding: str, risk: str, action: str) -> ReviewItem:
        item = ReviewItem(area=area, question=question, finding=finding, risk=risk, action=action)
        self.items.append(item)
        return item

    def high_risk_items(self) -> list[ReviewItem]:
        return [i for i in self.items if i.risk == "high"]

    def summary(self) -> dict[str, Any]:
        total = len(self.items)
        high = len(self.high_risk_items())
        return {
            "total": total,
            "high_risk": high,
            "medium_risk": sum(1 for i in self.items if i.risk == "medium"),
            "low_risk": sum(1 for i in self.items if i.risk == "low"),
        }

    def markdown(self) -> str:
        lines = ["## Adversarial Review Findings", ""]
        if not self.items:
            lines.append("No adversarial review items recorded.")
            return "\n".join(lines)
        lines.append("| Area | Question | Finding | Risk | Action |")
        lines.append("|------|----------|---------|------|--------|")
        for i in self.items:
            lines.append(f"| {i.area} | {i.question} | {i.finding} | {i.risk} | {i.action} |")
        return "\n".join(lines)
