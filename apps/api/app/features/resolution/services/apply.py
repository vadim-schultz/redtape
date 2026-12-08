"""Apply: claim the decision of a plan, then write its outcome in the same transaction. Each outcome has its own writer."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from pydantic import JsonValue
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.features.resolution.services.decisions import Decision, claim_decision
from app.features.resolution.services.documents import create_singleton
from app.features.resolution.services.errors import CandidateRejected
from app.features.resolution.services.merge import merge_documents
from app.features.resolution.services.outcomes import Adjudicate, Create, Hold, Join, ResolutionPlan
from app.features.resolution.services.representative import reselect
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.resolution import AssignmentMethod, DocumentMember, ResolutionOutcome, ResolutionRun


@dataclass(frozen=True, slots=True)
class Recorded:
    """What a plan records for one candidate: the outcome, its confidence and the evidence that supports it."""

    outcome: ResolutionOutcome
    confidence: float
    evidence: dict[str, JsonValue]


def write_outcome(session: Session, plan: ResolutionPlan, run: ResolutionRun) -> bool:
    """Claim the decision of ``plan`` under ``run``, then write its outcome. Return whether this call wrote it.

    The claim comes first, and the writes follow in the same transaction. A claim that another writer won writes
    nothing. For a join, the write sets the membership, reselects the representative of each affected document, in id
    order, and then merges the bridged documents. The stored title of a document follows its representative inside
    that write, and only when the representative changes. A hold writes no membership. An adjudication has no decision.
    """
    recorded = describe(plan)
    if recorded is None:
        return False
    decision = Decision(
        run_id=run.id,
        candidate_id=plan.candidate_id,
        outcome=recorded.outcome,
        raw_score=plan.raw_score,
        confidence=recorded.confidence,
        evidence=recorded.evidence,
    )
    if not claim_decision(session, decision):
        return False
    _write(session, plan, run)
    return True


def describe(plan: ResolutionPlan) -> Recorded | None:
    """Return what ``plan`` records, without touching the database. An adjudication records nothing."""
    match plan.outcome:
        case Join() as join:
            return Recorded(ResolutionOutcome.JOINED, join.confidence, _join_evidence(join))
        case Hold(document_id=document_id, confidence=confidence):
            return Recorded(ResolutionOutcome.JOINED, confidence, {"held": True, "document": str(document_id)})
        case Create():
            return Recorded(ResolutionOutcome.CREATED, 1.0, {"method": AssignmentMethod.SINGLETON.value})
        case Adjudicate():
            return None


def _write(session: Session, plan: ResolutionPlan, run: ResolutionRun) -> None:
    """Dispatch the plan to the writer of its outcome. A hold and an adjudication write no membership."""
    match plan.outcome:
        case Join() as join:
            _write_join(session, plan.candidate_id, join, run)
        case Create():
            _write_singleton(session, plan, run)
        case Hold() | Adjudicate():
            return


def _join_evidence(join: Join) -> dict[str, JsonValue]:
    """Return the evidence of a join: the method, the document it left, and the documents it bridged."""
    return {
        "method": join.method.value,
        "moved_from": None if join.moved_from is None else str(join.moved_from),
        "merged": [str(loser_id) for loser_id in join.merge_ids],
    }


def _affected_documents(join: Join) -> tuple[uuid.UUID, ...]:
    """Return the documents whose members a join changes, in id order, so that concurrent writers lock them in one order."""
    moved = () if join.moved_from is None else (join.moved_from,)
    return tuple(sorted({join.target_id, *moved}))


def _write_join(session: Session, candidate_id: uuid.UUID, join: Join, run: ResolutionRun) -> None:
    """Set the candidate's membership to the target, reselect the affected documents, and merge the bridged ones."""
    _set_membership(session, candidate_id, join, run)
    for document_id in _affected_documents(join):
        reselect(session, document_id)
    for loser_id in join.merge_ids:
        merge_documents(session, survivor_id=join.target_id, loser_id=loser_id)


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


def _write_singleton(session: Session, plan: ResolutionPlan, run: ResolutionRun) -> None:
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
