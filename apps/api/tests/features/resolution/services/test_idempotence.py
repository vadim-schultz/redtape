"""Idempotence and hysteresis: one decision per candidate and run, and a member moves only past the margin."""

from __future__ import annotations

import uuid

import pytest
from app.features.resolution.services.errors import RunVersionMismatch
from app.models.document import Document
from app.models.resolution import (
    AssignmentMethod,
    DocumentAlias,
    DocumentMember,
    ResolutionDecision,
    ResolutionOutcome,
    ResolutionRun,
    ResolutionRunStatus,
)
from app.models.search import CANONICAL_LOCALE
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from features.resolution.repositories.support import (
    make_alias,
    make_document,
    make_jurisdiction,
    make_run,
)
from features.resolution.services.support import CALIBRATION, make_resolver, make_titled_candidate, row_counts


def _decisions_for(session: Session, run_id: uuid.UUID, candidate_id: uuid.UUID) -> list[ResolutionDecision]:
    """Return the decisions that ``run_id`` wrote for ``candidate_id``."""
    return list(
        session.scalars(
            select(ResolutionDecision).where(
                ResolutionDecision.run_id == run_id,
                ResolutionDecision.candidate_id == candidate_id,
            )
        ).all()
    )


def _alias_candidate(session: Session, jurisdiction_title: str) -> tuple[uuid.UUID, Document, uuid.UUID]:
    """Return a document with the alias of ``jurisdiction_title``, a candidate of the same name, and the jurisdiction."""
    jurisdiction = make_jurisdiction(session)
    document = make_document(session, jurisdiction)
    make_alias(session, document, locale=CANONICAL_LOCALE, normalized_text=jurisdiction_title.lower())
    candidate = make_titled_candidate(session, jurisdiction, jurisdiction_title)
    return candidate.id, document, jurisdiction.id


def test_first_apply_writes_one_decision_per_candidate(db_session: Session) -> None:
    """Happy path: one apply writes one decision for the candidate and run, with the outcome and the confidence."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    candidate = make_titled_candidate(db_session, jurisdiction, "Geburtsurkunde")
    resolver = make_resolver()

    resolver.apply(db_session, resolver.plan(db_session, candidate.id), run)

    decisions = _decisions_for(db_session, run.id, candidate.id)
    assert len(decisions) == 1
    assert decisions[0].outcome == ResolutionOutcome.CREATED
    assert decisions[0].confidence == pytest.approx(1.0)


def test_reapply_is_idempotent(db_session: Session) -> None:
    """Negative path (I12): a second apply of the same run writes no row: no decision, membership or document."""
    candidate_id, _document, _jurisdiction_id = _alias_candidate(db_session, "Reisepass")
    run = make_run(db_session)
    resolver = make_resolver()
    resolver.apply(db_session, resolver.plan(db_session, candidate_id), run)
    before = row_counts(db_session)

    written = resolver.apply(db_session, resolver.plan(db_session, candidate_id), run)

    assert written is False
    assert row_counts(db_session) == before


def test_candidate_moves_when_it_beats_hysteresis_margin(db_session: Session) -> None:
    """Happy path: a new document whose confidence beats the current one by the margin takes the candidate."""
    jurisdiction = make_jurisdiction(db_session)
    old_run = make_run(db_session)
    run = make_run(db_session)
    current = make_document(db_session, jurisdiction)
    candidate = make_titled_candidate(db_session, jurisdiction, "Reisepass")
    db_session.add(
        DocumentMember(
            candidate_id=candidate.id,
            document_id=current.id,
            confidence=0.5,
            method=AssignmentMethod.SCORE,
            run_id=old_run.id,
        )
    )
    db_session.flush()
    target = make_document(db_session, jurisdiction)
    make_alias(db_session, target, locale=CANONICAL_LOCALE, normalized_text="reisepass")
    resolver = make_resolver()

    resolver.apply(db_session, resolver.plan(db_session, candidate.id), run)

    membership = db_session.get(DocumentMember, candidate.id)
    assert membership is not None
    assert membership.document_id == target.id
    assert membership.confidence == pytest.approx(CALIBRATION.precision_for(1.0))
    assert membership.run_id == run.id


def test_candidate_moves_only_when_it_beats_hysteresis(db_session: Session) -> None:
    """Negative path: a new document that beats the current one by less than the margin leaves the candidate in place."""
    jurisdiction = make_jurisdiction(db_session)
    old_run = make_run(db_session)
    run = make_run(db_session)
    current = make_document(db_session, jurisdiction)
    candidate = make_titled_candidate(db_session, jurisdiction, "Reisepass")
    db_session.add(
        DocumentMember(
            candidate_id=candidate.id,
            document_id=current.id,
            confidence=0.85,
            method=AssignmentMethod.SCORE,
            run_id=old_run.id,
        )
    )
    db_session.flush()
    target = make_document(db_session, jurisdiction)
    make_alias(db_session, target, locale=CANONICAL_LOCALE, normalized_text="reisepass")
    resolver = make_resolver()

    resolver.apply(db_session, resolver.plan(db_session, candidate.id), run)

    membership = db_session.get(DocumentMember, candidate.id)
    assert membership is not None
    assert membership.document_id == current.id
    assert len(_decisions_for(db_session, run.id, candidate.id)) == 1


def test_apply_refuses_a_run_of_another_algorithm_version(db_session: Session) -> None:
    """Negative path: a run created under another algorithm version is refused, and nothing is written."""
    jurisdiction = make_jurisdiction(db_session)
    candidate = make_titled_candidate(db_session, jurisdiction, "Geburtsurkunde")
    other = ResolutionRun(
        algorithm_version="other",
        calibration_version="test",
        status=ResolutionRunStatus.COMPLETED,
    )
    db_session.add(other)
    db_session.flush()
    resolver = make_resolver()
    before = row_counts(db_session)

    with pytest.raises(RunVersionMismatch):
        resolver.apply(db_session, resolver.plan(db_session, candidate.id), other)

    assert row_counts(db_session) == before
    assert db_session.scalar(select(func.count()).select_from(DocumentAlias)) == before[1]


def test_apply_skips_a_candidate_another_writer_already_claimed(db_session: Session) -> None:
    """Negative path (DD13, DD14): a decision that another writer claimed first stops this apply before any write."""
    candidate_id, _document, _jurisdiction_id = _alias_candidate(db_session, "Reisepass")
    run = make_run(db_session)
    resolver = make_resolver()
    plan = resolver.plan(db_session, candidate_id)
    db_session.add(
        ResolutionDecision(
            run_id=run.id,
            candidate_id=candidate_id,
            outcome=ResolutionOutcome.JOINED,
            raw_score=1.0,
            confidence=1.0,
            evidence={},
        )
    )
    db_session.flush()
    before = row_counts(db_session)

    assert resolver.apply(db_session, plan, run) is False
    assert row_counts(db_session) == before
    assert db_session.get(DocumentMember, candidate_id) is None


def test_claim_writes_the_membership_with_its_decision(db_session: Session) -> None:
    """Happy path (DD14): one claim writes the membership and the decision of the same run and candidate together."""
    candidate_id, document, _jurisdiction_id = _alias_candidate(db_session, "Reisepass")
    run = make_run(db_session)
    resolver = make_resolver()

    assert resolver.apply(db_session, resolver.plan(db_session, candidate_id), run) is True

    membership = db_session.get(DocumentMember, candidate_id)
    assert membership is not None
    assert membership.document_id == document.id
    assert [decision.outcome for decision in _decisions_for(db_session, run.id, candidate_id)] == [
        ResolutionOutcome.JOINED
    ]
