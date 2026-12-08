"""Decisions: the append-only record of what one run decided for one candidate, read back to make a run idempotent."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from pydantic import JsonValue
from sqlalchemy import select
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


def decision_exists(session: Session, run_id: uuid.UUID, candidate_id: uuid.UUID) -> bool:
    """Return whether ``run_id`` has already decided ``candidate_id``."""
    row = session.scalar(
        select(ResolutionDecision.id)
        .where(ResolutionDecision.run_id == run_id, ResolutionDecision.candidate_id == candidate_id)
        .limit(1)
    )
    return row is not None


def record_decision(session: Session, decision: Decision) -> None:
    """Append ``decision`` to the decision log."""
    session.add(
        ResolutionDecision(
            run_id=decision.run_id,
            candidate_id=decision.candidate_id,
            outcome=decision.outcome,
            raw_score=decision.raw_score,
            confidence=decision.confidence,
            evidence=decision.evidence,
        )
    )
    session.flush()
