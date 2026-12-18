"""Decisions: the append-only record of what one run decided for one candidate. The claim of a decision is the idempotency key."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Final

from pydantic import BaseModel, ConfigDict, JsonValue
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.features.resolution.services.errors import ResolutionBlobMissingError
from app.features.resolution.services.outcomes import Adjudicate, Create, Fragment, Hold, Join, ResolutionPlan
from app.models.resolution import AssignmentMethod, ResolutionDecision, ResolutionOutcome
from app.shared.object_store import ObjectNotFoundError
from app.shared.static_content import StaticContentInvalidError, StaticContentPointer, StaticContentStore

DECISION_BLOB_KIND: Final = "resolution"
"""Key kind of every decision blob; the key is ``resolution/v1/decision/{sha256}.json``."""

DECISION_BLOB_ENTITY: Final = "decision"
"""Key entity of every decision blob."""


class DecisionBlob(BaseModel):
    """The evidence and the adjudication of one decision: the two values that its one R2 blob holds."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence: dict[str, JsonValue]
    adjudication: JsonValue = None


@dataclass(frozen=True, slots=True)
class Decision:
    """What one run decided for one candidate: the outcome, the confidence, and the pointer to its evidence blob."""

    run_id: uuid.UUID
    candidate_id: uuid.UUID
    outcome: ResolutionOutcome
    raw_score: float
    confidence: float
    pointer: StaticContentPointer


@dataclass(frozen=True, slots=True)
class Recorded:
    """What a plan records for one candidate: the outcome, its confidence, and the blob that holds its evidence and verdict."""

    outcome: ResolutionOutcome
    confidence: float
    blob: DecisionBlob


def describe(plan: ResolutionPlan, *, adjudication: JsonValue) -> Recorded | None:
    """Return what ``plan`` records, with its blob, without touching the database. A fragment records nothing."""
    match plan.outcome:
        case Join() as join:
            return _join_record(join, adjudication)
        case Hold() as hold:
            return _hold_record(hold, adjudication)
        case Create():
            return _create_record(adjudication)
        case Adjudicate() | Fragment():
            return None


def _join_record(join: Join, adjudication: JsonValue) -> Recorded:
    """Return the record of a join: its confidence, and the blob of its evidence and the posted verdict."""
    evidence = _join_evidence(join)
    return Recorded(
        ResolutionOutcome.JOINED, join.confidence, DecisionBlob(evidence=evidence, adjudication=adjudication)
    )


def _hold_record(hold: Hold, adjudication: JsonValue) -> Recorded:
    """Return the record of a hold: a joined outcome that names the document it holds."""
    evidence: dict[str, JsonValue] = {"held": True, "document": str(hold.document_id)}
    return Recorded(
        ResolutionOutcome.JOINED, hold.confidence, DecisionBlob(evidence=evidence, adjudication=adjudication)
    )


def _create_record(adjudication: JsonValue) -> Recorded:
    """Return the record of a singleton: a created outcome with full confidence, and the posted verdict."""
    evidence: dict[str, JsonValue] = {"method": AssignmentMethod.SINGLETON.value}
    return Recorded(ResolutionOutcome.CREATED, 1.0, DecisionBlob(evidence=evidence, adjudication=adjudication))


def _join_evidence(join: Join) -> dict[str, JsonValue]:
    """Return the evidence of a join: the method, the document it left, and the documents it bridged."""
    return {
        "method": join.method.value,
        "moved_from": None if join.moved_from is None else str(join.moved_from),
        "merged": [str(loser_id) for loser_id in join.merge_ids],
    }


def put_decision_blob(store: StaticContentStore, blob: DecisionBlob) -> StaticContentPointer:
    """Put ``blob``, read it back and compare it with what was written, and return its pointer.

    A read-back that finds no object, or bytes other than ``blob``, raises :class:`ResolutionBlobMissingError`. The
    caller writes the pointer row only after this returns, so no row names a blob that the store did not confirm.
    """
    pointer = store.put_json(DECISION_BLOB_KIND, DECISION_BLOB_ENTITY, blob.model_dump(mode="json"))
    if read_blob(store, pointer) != blob:
        raise ResolutionBlobMissingError(pointer.storage_key)
    return pointer


def read_blob(store: StaticContentStore, pointer: StaticContentPointer) -> DecisionBlob:
    """Return the decision blob behind ``pointer``; raise :class:`ResolutionBlobMissingError` when the store has no match."""
    try:
        payload = store.get_json(pointer)
    except (ObjectNotFoundError, StaticContentInvalidError) as error:
        raise ResolutionBlobMissingError(pointer.storage_key) from error
    return DecisionBlob.model_validate(payload)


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
            storage_key=decision.pointer.storage_key,
            content_sha256=decision.pointer.content_sha256,
            size_bytes=decision.pointer.size_bytes,
        )
        .on_conflict_do_nothing(index_elements=["run_id", "candidate_id"])
        .returning(ResolutionDecision.id)
    ).scalar()
    return claimed is not None
