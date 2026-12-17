"""Resolution evidence: a decision stores its evidence and verdict as one blob, and apply refuses a decision without one."""

from __future__ import annotations

import pytest
from app.features.resolution.services import apply as apply_service
from app.features.resolution.services import decisions as decisions_service
from app.models.document import Document
from app.models.resolution import DocumentAlias, DocumentMember, ResolutionDecision
from app.shared.object_store import InMemoryObjectStore, ObjectStoreUnavailableError
from app.shared.static_content import StaticContentStore
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from features.resolution.repositories.support import make_jurisdiction, make_run
from features.resolution.services.support import make_resolver, make_titled_candidate


class _LosingStore(InMemoryObjectStore):
    """A store that acknowledges every put and keeps no bytes, so a pointer names a blob that does not exist."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Acknowledge the put and drop the bytes."""


class _UnavailableStore(InMemoryObjectStore):
    """A store whose every put is refused, as an unconfigured or unreachable bucket refuses it."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Refuse the put with the unavailable error that the routes answer with 503."""
        raise ObjectStoreUnavailableError("Object storage is not configured")


def _document_rows(session: Session) -> tuple[int, int, int]:
    """Return the counts of documents, aliases and memberships, to show that a refused apply wrote no document row."""
    models = (Document, DocumentAlias, DocumentMember)
    return tuple(session.scalar(select(func.count()).select_from(model)) or 0 for model in models)


def _decision_count(session: Session) -> int:
    """Return how many resolution decisions exist."""
    return session.scalar(select(func.count()).select_from(ResolutionDecision)) or 0


def test_decision_stores_blob_and_apply_reads_it_back(db_session: Session) -> None:
    """Happy path: a decision stores its evidence and verdict as one blob, and apply reads back the same two values."""
    store = StaticContentStore(InMemoryObjectStore())
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    candidate = make_titled_candidate(db_session, jurisdiction, "Geburtsurkunde")
    plan = make_resolver().plan(db_session, candidate.id)

    apply_service.write_outcome(db_session, store, plan, run, adjudication={"verdict": "new"})

    decision = db_session.scalars(
        select(ResolutionDecision).where(ResolutionDecision.candidate_id == candidate.id)
    ).one()
    assert decision.evidence_pointer is not None
    blob = apply_service.read_decision_blob(db_session, store, decision)
    assert blob == decisions_service.DecisionBlob(evidence={"method": "singleton"}, adjudication={"verdict": "new"})


def test_apply_raises_missing_blob_error_and_applies_nothing(db_session: Session) -> None:
    """Negative path: a decision whose pointer has no blob raises ResolutionBlobMissingError, and no document row changes."""
    store = StaticContentStore(_LosingStore())
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    candidate = make_titled_candidate(db_session, jurisdiction, "Geburtsurkunde")
    plan = make_resolver().plan(db_session, candidate.id)
    before = _document_rows(db_session)

    with pytest.raises(apply_service.ResolutionBlobMissingError):
        apply_service.write_outcome(db_session, store, plan, run, adjudication={"verdict": "new"})

    assert _document_rows(db_session) == before


def test_decision_answers_503_and_writes_no_pointer_when_store_unavailable(db_session: Session) -> None:
    """Negative path: when the store refuses the put, the decision raises the unavailable error and writes no pointer row."""
    store = StaticContentStore(_UnavailableStore())
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    candidate = make_titled_candidate(db_session, jurisdiction, "Geburtsurkunde")
    plan = make_resolver().plan(db_session, candidate.id)
    decisions_before = _decision_count(db_session)

    with pytest.raises(ObjectStoreUnavailableError):
        apply_service.write_outcome(db_session, store, plan, run, adjudication=None)

    assert _decision_count(db_session) == decisions_before
