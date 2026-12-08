"""Apply: write the outcome of a plan. Each outcome has its own writer, selected by a match on the outcome."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.features.resolution.services.documents import create_singleton
from app.features.resolution.services.errors import CandidateRejected
from app.features.resolution.services.merge import merge_documents
from app.features.resolution.services.outcomes import Adjudicate, Create, Join, ResolutionPlan
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.resolution import AssignmentMethod, DocumentMember, ResolutionRun


def write_outcome(session: Session, plan: ResolutionPlan, run: ResolutionRun) -> bool:
    """Write the outcome of ``plan`` under ``run``. Return whether the outcome wrote a membership."""
    match plan.outcome:
        case Join() as join:
            return _write_join(session, plan, join, run)
        case Create():
            return _write_singleton(session, plan, run)
        case Adjudicate():
            return False


def _write_join(session: Session, plan: ResolutionPlan, join: Join, run: ResolutionRun) -> bool:
    """Add the membership of the candidate in the target document, then fold the bridged documents into it."""
    session.add(
        DocumentMember(
            candidate_id=plan.candidate_id,
            document_id=join.target_id,
            confidence=join.confidence,
            method=join.method,
            run_id=run.id,
        )
    )
    session.flush()
    for loser_id in join.merge_ids:
        merge_documents(session, survivor_id=join.target_id, loser_id=loser_id)
    return True


def _write_singleton(session: Session, plan: ResolutionPlan, run: ResolutionRun) -> bool:
    """Create the singleton document under the plan's key, and add the candidate as its only member."""
    candidate = session.get(DiscoveryDocumentCandidate, plan.candidate_id)
    if candidate is None:
        raise CandidateRejected(f"no candidate {plan.candidate_id}")
    document = create_singleton(session, candidate, plan.identity)
    session.add(
        DocumentMember(
            candidate_id=candidate.id,
            document_id=document.id,
            confidence=1.0,
            method=AssignmentMethod.SINGLETON,
            run_id=run.id,
        )
    )
    session.flush()
    return True
