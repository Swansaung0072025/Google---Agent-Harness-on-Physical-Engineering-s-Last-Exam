"""Verification engine: coordinates numerical, constraint, geometry,
deliverable, and adversarial review passes (master prompt section 9 & 7).
"""

from __future__ import annotations

from typing import Any

from ple_agent.verification.numerical import NumericalVerifier, verify_calc_result
from ple_agent.verification.constraints import ConstraintVerifier
from ple_agent.verification.geometry import GeometryVerifier
from ple_agent.verification.deliverables import DeliverableVerifier
from ple_agent.verification.quality_review import QualityReview


class VerificationEngine:
    """Runs Pass A (numerical), Pass B (engineering constraints), Pass C
    (deliverables), Pass D (adversarial review) from master prompt section 6."""

    def __init__(self):
        self.numerical = NumericalVerifier()
        self.constraints = ConstraintVerifier()
        self.geometry = GeometryVerifier()
        self.deliverables = DeliverableVerifier()
        self.quality = QualityReview()

    def run_all(self) -> dict[str, Any]:
        return {
            "numerical": self.numerical.summary(),
            "constraints": self.constraints.summary(),
            "geometry": self.geometry.summary(),
            "deliverables": self.deliverables.summary(),
            "quality": self.quality.summary(),
        }

    def critical_unresolved(self) -> int:
        return self.constraints.summary()["critical_unresolved"]
