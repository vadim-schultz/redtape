"""Candidate resolver: plans the outcome for one candidate and applies it. Planning reads and writes nothing."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from pydantic import JsonValue
from sqlalchemy.orm import Session

from app.features.resolution.domain.calibration import Calibration
from app.features.resolution.domain.fragments import is_document_name
from app.features.resolution.domain.settings import ResolutionSettings
from app.features.resolution.repositories.ports import VectorScanSetup
from app.features.resolution.services.apply import write_outcome
from app.features.resolution.services.decide import choose
from app.features.resolution.services.errors import CandidateRejected, RunVersionMismatch
from app.features.resolution.services.evidence import DocumentScore, ScoringContext, score_documents
from app.features.resolution.services.identity import CandidateIdentity, identify
from app.features.resolution.services.known_links import KnownLinks
from app.features.resolution.services.outcomes import Fragment, ResolutionPlan
from app.features.resolution.services.policy import ResolutionPolicy
from app.features.resolution.services.retrieval import Retriever
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.resolution import DocumentMember, ResolutionRun
from app.shared.object_store.port import ObjectStore
from app.shared.static_content import StaticContentStore


@dataclass(frozen=True, slots=True)
class ResolverCollaborators:
    """The collaborators of one :class:`CandidateResolver`: policy, weights, calibration, known links, scan and store."""

    policy: ResolutionPolicy
    weights: ResolutionSettings
    calibration: Calibration
    known: KnownLinks
    scan: VectorScanSetup
    object_store: ObjectStore


class CandidateResolver:
    """Plan and apply the resolution of one candidate, with its collaborators injected."""

    def __init__(self, collaborators: ResolverCollaborators) -> None:
        """Hold the injected collaborators and build the retriever over their policy and vector scan."""
        self.policy = collaborators.policy
        self.weights = collaborators.weights
        self.calibration = collaborators.calibration
        self.known = collaborators.known
        self.object_store = collaborators.object_store
        self.static_store = StaticContentStore(collaborators.object_store)
        self.retriever = Retriever(policy=collaborators.policy, scan=collaborators.scan)

    def plan(self, session: Session, candidate_id: uuid.UUID) -> ResolutionPlan:
        """Return the plan for ``candidate_id``. It writes no row. A fragment plans no outcome and no retrieval."""
        candidate = _load_candidate(session, candidate_id)
        identity = identify(candidate, self.known)
        if not is_document_name(identity.source_title):
            return ResolutionPlan(candidate_id=candidate.id, identity=identity, raw_score=0.0, outcome=Fragment())
        scores = self._score(session, candidate, identity)
        current = session.get(DocumentMember, candidate.id)
        return ResolutionPlan(
            candidate_id=candidate.id,
            identity=identity,
            raw_score=scores[0].raw_score if scores else 0.0,
            outcome=choose(candidate.id, scores, self.policy, current),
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
            known=self.known,
        )
        return score_documents(session, context)

    def apply(
        self, session: Session, plan: ResolutionPlan, run: ResolutionRun, *, adjudication: JsonValue = None
    ) -> bool:
        """Write the outcome of ``plan`` under ``run``, once per candidate and run; return whether this call wrote it.

        A run of another algorithm version is refused. The write is :func:`write_outcome`: it puts the evidence blob,
        claims the decision of the run and candidate, then sets the membership and copies the representative's title in
        the same transaction. A second apply of the same run and candidate, or an apply that loses the claim, writes
        nothing. ``adjudication`` is the verdict that decided the plan, or ``None`` when no verdict was posted.
        """
        if run.algorithm_version != self.policy.algorithm_version:
            raise RunVersionMismatch(
                f"run {run.id} is {run.algorithm_version!r}, not {self.policy.algorithm_version!r}"
            )
        return write_outcome(session, self.static_store, plan, run, adjudication=adjudication)


def _load_candidate(session: Session, candidate_id: uuid.UUID) -> DiscoveryDocumentCandidate:
    """Return the candidate row, or raise :class:`CandidateRejected` when no such candidate exists."""
    candidate = session.get(DiscoveryDocumentCandidate, candidate_id)
    if candidate is None:
        raise CandidateRejected(f"no candidate {candidate_id}")
    return candidate
