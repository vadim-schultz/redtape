"""Document resolution schema (D1): the resolution tables, the new document columns and their constraints."""

from __future__ import annotations

import uuid

import pytest
from app.models.discovery import DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import (
    AssignmentMethod,
    DocumentAlias,
    DocumentGroup,
    DocumentMember,
    DocumentOrigin,
    ResolutionDecision,
    ResolutionOutcome,
    ResolutionRun,
    ResolutionRunStatus,
    ResolutionTask,
    ResolutionTaskKind,
)
from app.models.search import CANONICAL_LOCALE, WorkTaskStatus
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

HASH = "a" * 64


def _jurisdiction(session: Session) -> Jurisdiction:
    """Insert and return a country with a unique code."""
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, code=f"T{uuid.uuid4().hex[:8]}")
    session.add(row)
    session.flush()
    return row


def _candidate(session: Session, jurisdiction: Jurisdiction) -> DiscoveryDocumentCandidate:
    """Insert and return a candidate in ``jurisdiction``."""
    row = DiscoveryDocumentCandidate(jurisdiction_id=jurisdiction.id, key=uuid.uuid4().hex, title_i18n={"de": "Antrag"})
    session.add(row)
    session.flush()
    return row


def _document(session: Session, jurisdiction: Jurisdiction, slug: str) -> Document:
    """Insert and return a document with the given slug."""
    row = Document(jurisdiction_id=jurisdiction.id, slug=slug)
    session.add(row)
    session.flush()
    return row


def _run(session: Session) -> ResolutionRun:
    """Insert and return a resolution run."""
    row = ResolutionRun(algorithm_version="v1", calibration_version="c1", status=ResolutionRunStatus.RUNNING)
    session.add(row)
    session.flush()
    return row


def _member_count(session: Session, candidate_id: uuid.UUID) -> int:
    """Count the membership rows of one candidate."""
    return session.execute(
        select(func.count()).select_from(DocumentMember).where(DocumentMember.candidate_id == candidate_id)
    ).scalar_one()


def test_resolution_rows_round_trip(db_session: Session) -> None:
    """Happy path: one row in every resolution table, and the new document columns, read back unchanged."""
    jurisdiction = _jurisdiction(db_session)
    candidate = _candidate(db_session, jurisdiction)
    group = DocumentGroup(code="residence-permit", label_i18n={"de": "Aufenthaltstitel"})
    db_session.add(group)
    db_session.flush()
    document = Document(
        jurisdiction_id=jurisdiction.id,
        slug="residence-permit",
        group_id=group.id,
        resolution_confidence=0.75,
        origin=DocumentOrigin.RESOLVED,
        representative_candidate_id=candidate.id,
    )
    db_session.add(document)
    db_session.flush()
    run = ResolutionRun(
        algorithm_version="v1",
        calibration_version="c1",
        params={"accept": 0.9, "floor": 0.4},
        counts={"joined": 0, "created": 1},
        status=ResolutionRunStatus.COMPLETED,
    )
    db_session.add(run)
    db_session.flush()
    decision = ResolutionDecision(
        run_id=run.id,
        candidate_id=candidate.id,
        outcome=ResolutionOutcome.CREATED,
        raw_score=0.1,
        confidence=0.4,
        evidence={"alias_hit": False},
        adjudication=None,
    )
    task = ResolutionTask(
        candidate_id=candidate.id,
        kind=ResolutionTaskKind.CANDIDATE,
        model="embed-model",
        locale=CANONICAL_LOCALE,
        text_hash=HASH,
        status=WorkTaskStatus.PENDING,
    )
    member = DocumentMember(
        candidate_id=candidate.id,
        document_id=document.id,
        confidence=0.4,
        method=AssignmentMethod.SINGLETON,
        run_id=run.id,
    )
    alias = DocumentAlias(
        document_id=document.id,
        locale=CANONICAL_LOCALE,
        text="Aufenthaltstitel",
        normalized_text="aufenthaltstitel",
        source="manual",
        confidence=0.9,
    )
    db_session.add_all([decision, task, member, alias])
    db_session.flush()
    db_session.expire_all()

    stored_document = db_session.get(Document, document.id)
    assert stored_document is not None
    assert (
        stored_document.group_id,
        stored_document.merged_into_id,
        stored_document.resolution_confidence,
        stored_document.origin,
        stored_document.representative_candidate_id,
    ) == (group.id, None, 0.75, DocumentOrigin.RESOLVED, candidate.id)
    stored_run = db_session.get(ResolutionRun, run.id)
    assert stored_run is not None
    assert (stored_run.params, stored_run.counts, stored_run.status) == (
        {"accept": 0.9, "floor": 0.4},
        {"joined": 0, "created": 1},
        ResolutionRunStatus.COMPLETED,
    )
    stored_decision = db_session.get(ResolutionDecision, decision.id)
    assert stored_decision is not None
    assert (stored_decision.outcome, stored_decision.raw_score, stored_decision.evidence) == (
        ResolutionOutcome.CREATED,
        0.1,
        {"alias_hit": False},
    )
    stored_task = db_session.get(ResolutionTask, task.id)
    assert stored_task is not None
    assert (stored_task.kind, stored_task.status, stored_task.attempt_count) == (
        ResolutionTaskKind.CANDIDATE,
        WorkTaskStatus.PENDING,
        0,
    )
    stored_member = db_session.get(DocumentMember, candidate.id)
    assert stored_member is not None
    assert (stored_member.document_id, stored_member.method, stored_member.run_id) == (
        document.id,
        AssignmentMethod.SINGLETON,
        run.id,
    )
    stored_group = db_session.get(DocumentGroup, group.id)
    assert stored_group is not None
    assert (stored_group.code, stored_group.label_i18n) == ("residence-permit", {"de": "Aufenthaltstitel"})
    stored_alias = db_session.get(DocumentAlias, alias.id)
    assert stored_alias is not None
    assert (stored_alias.document_id, stored_alias.normalized_text, stored_alias.confidence) == (
        document.id,
        "aufenthaltstitel",
        0.9,
    )


def test_candidate_cannot_join_two_documents(db_session: Session) -> None:
    """Negative path: a second membership for a candidate is rejected and leaves the first one in place."""
    jurisdiction = _jurisdiction(db_session)
    candidate = _candidate(db_session, jurisdiction)
    first = _document(db_session, jurisdiction, "first")
    second = _document(db_session, jurisdiction, "second")
    run = _run(db_session)
    db_session.add(
        DocumentMember(
            candidate_id=candidate.id,
            document_id=first.id,
            confidence=0.9,
            method=AssignmentMethod.ALIAS,
            run_id=run.id,
        )
    )
    db_session.flush()

    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.add(
            DocumentMember(
                candidate_id=candidate.id,
                document_id=second.id,
                confidence=0.5,
                method=AssignmentMethod.SCORE,
                run_id=run.id,
            )
        )
        db_session.flush()

    assert _member_count(db_session, candidate.id) == 1


def _document_count(session: Session, jurisdiction: Jurisdiction) -> int:
    """Count the documents of one jurisdiction."""
    return session.execute(
        select(func.count()).select_from(Document).where(Document.jurisdiction_id == jurisdiction.id)
    ).scalar_one()


def test_confidence_at_bounds_is_stored(db_session: Session) -> None:
    """Happy path: a resolution confidence of exactly 0 and exactly 1 is stored unchanged."""
    jurisdiction = _jurisdiction(db_session)
    db_session.add_all(
        [
            Document(jurisdiction_id=jurisdiction.id, slug="low", resolution_confidence=0.0),
            Document(jurisdiction_id=jurisdiction.id, slug="high", resolution_confidence=1.0),
        ]
    )
    db_session.flush()

    stored = dict(
        db_session.execute(
            select(Document.slug, Document.resolution_confidence).where(Document.jurisdiction_id == jurisdiction.id)
        ).all()
    )
    assert stored == {"low": 0.0, "high": 1.0}


@pytest.mark.parametrize("confidence", [-0.01, 1.01])
def test_confidence_outside_unit_interval_is_rejected(db_session: Session, confidence: float) -> None:
    """Negative path: a resolution confidence outside [0, 1] is rejected and no document row is written."""
    jurisdiction = _jurisdiction(db_session)

    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.add(Document(jurisdiction_id=jurisdiction.id, slug="out", resolution_confidence=confidence))
        db_session.flush()

    assert _document_count(db_session, jurisdiction) == 0


def test_document_can_merge_into_another_live_document(db_session: Session) -> None:
    """Happy path: a document names a different document as its merge target, and that target is still live."""
    jurisdiction = _jurisdiction(db_session)
    survivor = _document(db_session, jurisdiction, "survivor")
    loser = Document(jurisdiction_id=jurisdiction.id, slug="loser", merged_into_id=survivor.id)
    db_session.add(loser)
    db_session.flush()
    db_session.expire_all()

    stored_loser = db_session.get(Document, loser.id)
    assert stored_loser is not None
    assert stored_loser.merged_into_id == survivor.id
    stored_survivor = db_session.get(Document, survivor.id)
    assert stored_survivor is not None
    assert stored_survivor.merged_into_id is None


def test_document_cannot_merge_into_itself(db_session: Session) -> None:
    """Negative path: a document cannot name itself as its merge target, and its row keeps no merge target."""
    jurisdiction = _jurisdiction(db_session)
    document = _document(db_session, jurisdiction, "self")

    with pytest.raises(IntegrityError), db_session.begin_nested():
        document.merged_into_id = document.id
        db_session.flush()

    stored = db_session.execute(select(Document.merged_into_id).where(Document.id == document.id)).scalar_one()
    assert stored is None


def _decision(run: ResolutionRun, candidate: DiscoveryDocumentCandidate) -> ResolutionDecision:
    """Return a new decision of ``run`` for ``candidate``, not yet added to the session."""
    return ResolutionDecision(
        run_id=run.id,
        candidate_id=candidate.id,
        outcome=ResolutionOutcome.CREATED,
        raw_score=0.1,
        confidence=0.4,
        evidence={},
    )


def _decision_count(session: Session, candidate_id: uuid.UUID) -> int:
    """Count the decisions recorded for one candidate across all runs."""
    return session.execute(
        select(func.count()).select_from(ResolutionDecision).where(ResolutionDecision.candidate_id == candidate_id)
    ).scalar_one()


def test_candidate_is_decided_once_in_each_run(db_session: Session) -> None:
    """Happy path: one candidate gets one decision in each of two runs, and both decisions are stored."""
    jurisdiction = _jurisdiction(db_session)
    candidate = _candidate(db_session, jurisdiction)
    first_run = _run(db_session)
    second_run = _run(db_session)

    db_session.add_all([_decision(first_run, candidate), _decision(second_run, candidate)])
    db_session.flush()

    assert _decision_count(db_session, candidate.id) == 2


def test_candidate_cannot_be_decided_twice_in_one_run(db_session: Session) -> None:
    """Negative path: a second decision for one candidate in one run is rejected and the first one stays."""
    jurisdiction = _jurisdiction(db_session)
    candidate = _candidate(db_session, jurisdiction)
    run = _run(db_session)
    db_session.add(_decision(run, candidate))
    db_session.flush()

    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.add(_decision(run, candidate))
        db_session.flush()

    assert _decision_count(db_session, candidate.id) == 1


def _alias_documents(session: Session, locale: str, normalized_text: str) -> list[uuid.UUID]:
    """Return the ids of the documents that carry ``normalized_text`` as an alias in ``locale``."""
    return list(
        session.execute(
            select(DocumentAlias.document_id).where(
                DocumentAlias.locale == locale, DocumentAlias.normalized_text == normalized_text
            )
        ).scalars()
    )


def test_alias_lookup_is_served_by_an_index_on_locale_and_text(db_session: Session) -> None:
    """Happy path: the exact alias lookup by locale and normalized text finds the document, and an index serves it."""
    jurisdiction = _jurisdiction(db_session)
    document = _document(db_session, jurisdiction, "residence-permit")
    db_session.add(
        DocumentAlias(
            document_id=document.id,
            locale="de",
            text="Aufenthaltstitel",
            normalized_text="aufenthaltstitel",
            source="manual",
            confidence=0.9,
        )
    )
    db_session.flush()

    assert _alias_documents(db_session, "de", "aufenthaltstitel") == [document.id]
    indexes = inspect(db_session.connection()).get_indexes("document_alias")
    assert ["locale", "normalized_text"] in [index["column_names"] for index in indexes]


def test_alias_lookup_does_not_match_another_locale(db_session: Session) -> None:
    """Negative path: an alias in one locale is not found by the same normalized text in another locale."""
    jurisdiction = _jurisdiction(db_session)
    document = _document(db_session, jurisdiction, "residence-permit")
    db_session.add(
        DocumentAlias(
            document_id=document.id,
            locale="de",
            text="Aufenthaltstitel",
            normalized_text="aufenthaltstitel",
            source="manual",
            confidence=0.9,
        )
    )
    db_session.flush()

    assert _alias_documents(db_session, "en", "aufenthaltstitel") == []
