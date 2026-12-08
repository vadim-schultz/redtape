"""Apply: write the outcome of a plan, once per candidate and run. Each outcome has its own writer, chosen by a match."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from pydantic import JsonValue
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.features.resolution.services.decisions import Decision, record_decision
from app.features.resolution.services.documents import create_singleton
from app.features.resolution.services.errors import CandidateRejected
from app.features.resolution.services.merge import merge_documents
from app.features.resolution.services.outcomes import Adjudicate, Create, Hold, Join, ResolutionPlan
from app.features.resolution.services.representative import reselect
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.resolution import AssignmentMethod, DocumentMember, ResolutionOutcome, ResolutionRun


@dataclass(frozen=True, slots=True)
class Recorded:
    """What a writer did for one candidate: the outcome, its confidence and the evidence that supports it."""

    outcome: ResolutionOutcome
    confidence: float
    evidence: dict[str, JsonValue]


def write_outcome(session: Session, plan: ResolutionPlan, run: ResolutionRun) -> bool:
    """Write the outcome of ``plan`` under ``run``, and record its decision. Return whether a decision was recorded.

    One write does the membership change, the representative reselection and the title copy. For a join, the write
    sets the membership, reselects the representative of the target and of the document the candidate left, then
    merges the bridged documents (each merge reselects its survivor). The stored title of a document follows its
    representative inside that write, and only when the representative changes. A hold writes no membership. An
    adjudication writes nothing.
    """
    recorded = _write(session, plan, run)
    if recorded is None:
        return False
    record_decision(
        session,
        Decision(
            run_id=run.id,
            candidate_id=plan.candidate_id,
            outcome=recorded.outcome,
            raw_score=plan.raw_score,
            confidence=recorded.confidence,
            evidence=recorded.evidence,
        ),
    )
    return True


def _write(session: Session, plan: ResolutionPlan, run: ResolutionRun) -> Recorded | None:
    """Dispatch the plan to the writer of its outcome. An adjudication has no writer and no decision."""
    match plan.outcome:
        case Join() as join:
            return _write_join(session, plan, join, run)
        case Hold(document_id=document_id, confidence=confidence):
            return Recorded(ResolutionOutcome.JOINED, confidence, {"held": True, "document": str(document_id)})
        case Create():
            return _write_singleton(session, plan, run)
        case Adjudicate():
            return None


def _write_join(session: Session, plan: ResolutionPlan, join: Join, run: ResolutionRun) -> Recorded:
    """Set the candidate's membership to the target, reselect the affected documents, and merge the bridged ones."""
    _set_membership(session, plan.candidate_id, join, run)
    if join.moved_from is not None:
        reselect(session, join.moved_from)
    reselect(session, join.target_id)
    for loser_id in join.merge_ids:
        merge_documents(session, survivor_id=join.target_id, loser_id=loser_id)
    evidence: dict[str, JsonValue] = {
        "method": join.method.value,
        "moved_from": None if join.moved_from is None else str(join.moved_from),
        "merged": [str(loser_id) for loser_id in join.merge_ids],
    }
    return Recorded(ResolutionOutcome.JOINED, join.confidence, evidence)


def _set_membership(session: Session, candidate_id: uuid.UUID, join: Join, run: ResolutionRun) -> None:
    """Insert the candidate's membership, or move and re-score an existing one."""
    membership = session.get(DocumentMember, candidate_id)
    if membership is None:
        session.add(
            DocumentMember(
                candidate_id=candidate_id,
                document_id=join.target_id,
                confidence=join.confidence,
                method=join.method,
                run_id=run.id,
            )
        )
    else:
        membership.document_id = join.target_id
        membership.confidence = join.confidence
        membership.method = join.method
        membership.run_id = run.id
        membership.decided_at = func.now()
    session.flush()


def _write_singleton(session: Session, plan: ResolutionPlan, run: ResolutionRun) -> Recorded:
    """Create the singleton document, with its candidate as representative and title, and add the candidate as member."""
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
    return Recorded(ResolutionOutcome.CREATED, 1.0, {"method": AssignmentMethod.SINGLETON.value})
