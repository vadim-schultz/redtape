"""Decisions: the append-only record of what one run decided for one candidate. The claim of a decision is the idempotency key."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from pydantic import JsonValue
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.features.resolution.services.outcomes import Adjudicate, Create, Fragment, Hold, Join, ResolutionPlan
from app.models.resolution import AssignmentMethod, ResolutionDecision, ResolutionOutcome


@dataclass(frozen=True, slots=True)
class Decision:
    """What one run decided for one candidate: the outcome, the confidence, and the evidence behind it."""

    run_id: uuid.UUID
    candidate_id: uuid.UUID
    outcome: ResolutionOutcome
    raw_score: float
    confidence: float
    evidence: dict[str, JsonValue]


@dataclass(frozen=True, slots=True)
class Recorded:
    """What a plan records for one candidate: the outcome, its confidence and the evidence that supports it."""

    outcome: ResolutionOutcome
    confidence: float
    evidence: dict[str, JsonValue]


def describe(plan: ResolutionPlan) -> Recorded | None:
    """Return what ``plan`` records, without touching the database. An adjudication or a fragment records nothing."""
    match plan.outcome:
        case Join() as join:
            return Recorded(ResolutionOutcome.JOINED, join.confidence, _join_evidence(join))
        case Hold(document_id=document_id, confidence=confidence):
            return Recorded(ResolutionOutcome.JOINED, confidence, {"held": True, "document": str(document_id)})
        case Create():
            return Recorded(ResolutionOutcome.CREATED, 1.0, {"method": AssignmentMethod.SINGLETON.value})
        case Adjudicate() | Fragment():
            return None


def _join_evidence(join: Join) -> dict[str, JsonValue]:
    """Return the evidence of a join: the method, the document it left, and the documents it bridged."""
    return {
        "method": join.method.value,
        "moved_from": None if join.moved_from is None else str(join.moved_from),
        "merged": [str(loser_id) for loser_id in join.merge_ids],
    }


def claim_decision(session: Session, decision: Decision) -> bool:
    """Insert ``decision`` unless its run has already decided its candidate, and return whether this call claimed it.

    The unique index on (run, candidate) settles a race between two writers, so the claim needs no check before it
    (DD13, DD14). A claim that loses writes nothing, and a claim that wins must be followed by the writes of the same
    transaction, so both commit or neither does.
    """
    claimed = session.execute(
        insert(ResolutionDecision)
        .values(
            id=uuid.uuid4(),
            run_id=decision.run_id,
            candidate_id=decision.candidate_id,
            outcome=decision.outcome,
            raw_score=decision.raw_score,
            confidence=decision.confidence,
            evidence=decision.evidence,
        )
        .on_conflict_do_nothing(index_elements=["run_id", "candidate_id"])
        .returning(ResolutionDecision.id)
    ).scalar()
    return claimed is not None
