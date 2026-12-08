"""Candidate resolver: plans the outcome for one candidate and applies it. Planning reads and writes nothing."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.features.resolution.domain.calibration import Calibration
from app.features.resolution.domain.settings import ResolutionSettings
from app.features.resolution.repositories.ports import VectorScanSetup
from app.features.resolution.services.apply import write_outcome
from app.features.resolution.services.decide import choose
from app.features.resolution.services.errors import CandidateRejected
from app.features.resolution.services.evidence import DocumentScore, ScoringContext, score_documents
from app.features.resolution.services.identity import CandidateIdentity, identify
from app.features.resolution.services.known_links import KnownLinks
from app.features.resolution.services.outcomes import ResolutionPlan
from app.features.resolution.services.policy import ResolutionPolicy
from app.features.resolution.services.retrieval import Retriever
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.resolution import ResolutionRun


class CandidateResolver:
    """Plan and apply the resolution of one candidate, with its policy, weights, calibration and known links injected."""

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
        self.retriever = Retriever(policy=policy, scan=scan)

    def plan(self, session: Session, candidate_id: uuid.UUID) -> ResolutionPlan:
        """Return the plan for ``candidate_id``. It reads the database and writes no row."""
        candidate = _load_candidate(session, candidate_id)
        identity = identify(candidate)
        scores = self._score(session, candidate, identity)
        return ResolutionPlan(
            candidate_id=candidate.id,
            name=identity.name,
            source_title=identity.source_title,
            key=identity.key,
            raw_score=scores[0].raw_score if scores else 0.0,
            outcome=choose(scores, self.policy),
        )

    def _score(
        self, session: Session, candidate: DiscoveryDocumentCandidate, identity: CandidateIdentity
    ) -> list[DocumentScore]:
        """Return the scores of the documents that retrieval finds for ``candidate``."""
        retrieved = self.retriever.retrieve(session, candidate.id, identity.name)
        context = ScoringContext(
            candidate=candidate,
            identity=identity,
            retrieved=retrieved,
            weights=self.weights,
            calibration=self.calibration,
        )
        return score_documents(session, context)

    def apply(self, session: Session, plan: ResolutionPlan, run: ResolutionRun) -> bool:
        """Write the outcome of ``plan`` under ``run``; return whether a membership was written."""
        return write_outcome(session, plan, run)


def _load_candidate(session: Session, candidate_id: uuid.UUID) -> DiscoveryDocumentCandidate:
    """Return the candidate row, or raise :class:`CandidateRejected` when no such candidate exists."""
    candidate = session.get(DiscoveryDocumentCandidate, candidate_id)
    if candidate is None:
        raise CandidateRejected(f"no candidate {candidate_id}")
    return candidate
