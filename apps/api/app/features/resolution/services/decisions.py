"""Decisions: the append-only record of what one run decided for one candidate. The claim of a decision is the idempotency key."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from pydantic import JsonValue
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.resolution import ResolutionDecision, ResolutionOutcome


@dataclass(frozen=True, slots=True)
class Decision:
    """What one run decided for one candidate: the outcome, the confidence, and the evidence behind it."""

    run_id: uuid.UUID
    candidate_id: uuid.UUID
    outcome: ResolutionOutcome
    raw_score: float
    confidence: float
    evidence: dict[str, JsonValue]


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
