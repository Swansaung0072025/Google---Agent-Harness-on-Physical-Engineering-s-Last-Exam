"""Quality review / adversarial review pass.

Prompts the model to challenge its own conclusions: identify the most likely
wrong assumption, overlooked document, incorrect conversion, unchecked
constraint, and any unresolved conflicts.
"""

from __future__ import annotations

from dataclasses import dataclass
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


# Standard adversarial review questions (Task 9).
ADVERSARIAL_QUESTIONS = [
    ("units", "Which unit conversion could be wrong?", "high"),
    ("assumptions", "Which input was assumed rather than measured?", "high"),
    ("standards", "Which code clause was applied without verification?", "medium"),
    ("geometry", "Which dimension or coordinate could be misread?", "medium"),
    ("revisions", "Which document revision might be superseded?", "high"),
    ("calculation", "Which arithmetic step could have a sign or decimal error?", "high"),
    ("deliverables", "Which required file might be missing or empty?", "medium"),
    ("safety", "Which mandatory safety check might be unverified?", "high"),
    ("feasibility", "Which design element might be infeasible to build?", "medium"),
    ("conflicts", "Which conflicting values across documents were not resolved?", "high"),
]


def run_adversarial_review(
    quality_review: QualityReview,
    constraints_verified: int = 0,
    constraints_total: int = 0,
    deliverables_missing: int = 0,
    unverified_inputs: int = 0,
) -> QualityReview:
    """Populate a QualityReview with standard adversarial questions.

    Task 9 from the backlog. Adjusts risk levels based on actual verification
    state: more unverified constraints raise risk, missing deliverables raise
    risk, etc.
    """
    for area, question, base_risk in ADVERSARIAL_QUESTIONS:
        risk = base_risk
        finding = "Checked during execution; see final summary."
        action = "Re-check any item the summary lists as uncertain."

        if area == "deliverables" and deliverables_missing > 0:
            risk = "high"
            finding = f"{deliverables_missing} deliverable(s) missing."
            action = "Create all missing deliverables before finalizing."
        elif area == "constraints" and constraints_total > 0:
            unverified_pct = (constraints_total - constraints_verified) / constraints_total
            if unverified_pct > 0.5:
                risk = "high"
                finding = f"{constraints_total - constraints_verified} of {constraints_total} constraints unverified."
                action = "Verify all constraints before finalizing."
        elif area == "assumptions" and unverified_inputs > 0:
            risk = "high"
            finding = f"{unverified_inputs} input(s) not independently verified."
            action = "Verify all engineering inputs against source documents."

        quality_review.add(
            area=area,
            question=question,
            finding=finding,
            risk=risk,
            action=action,
        )
    return quality_review
