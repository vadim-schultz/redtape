"""Candidate resolver: plans the outcome for one candidate and applies it. Placeholder until the implementation lands."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.features.resolution.domain.calibration import Calibration
from app.features.resolution.domain.settings import ResolutionSettings
from app.features.resolution.repositories.ports import VectorScanSetup
from app.features.resolution.services.known_links import KnownLinks
from app.features.resolution.services.outcomes import ResolutionPlan
from app.features.resolution.services.policy import ResolutionPolicy
from app.models.resolution import ResolutionRun


class CandidateResolver:
    """Plan and apply the resolution of one candidate. Placeholder until the implementation lands."""

    def __init__(
        self,
        *,
        policy: ResolutionPolicy,
        weights: ResolutionSettings,
        calibration: Calibration,
        known: KnownLinks,
        scan: VectorScanSetup,
    ) -> None:
        """Hold the injected policy, signal weights, calibration, known links and vector scan setup."""
        self.policy = policy
        self.weights = weights
        self.calibration = calibration
        self.known = known
        self.scan = scan

    def plan(self, session: Session, candidate_id: uuid.UUID) -> ResolutionPlan:
        """Return the plan for ``candidate_id``, writing nothing."""
        raise NotImplementedError

    def apply(self, session: Session, plan: ResolutionPlan, run: ResolutionRun) -> bool:
        """Write the outcome of ``plan`` under ``run``; return whether a decision was written."""
        raise NotImplementedError
