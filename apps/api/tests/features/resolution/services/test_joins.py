"""Joins: a close alias joins its document at the calibrated confidence, and a candidate below the floor never merges."""

from __future__ import annotations

import pytest
from app.models.document import Document
from app.models.resolution import AssignmentMethod, DocumentAlias, DocumentMember, ResolutionDecision
from app.models.search import CANONICAL_LOCALE
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from features.resolution.repositories.support import (
    assign,
    embed,
    make_alias,
    make_candidate,
    make_document,
    make_jurisdiction,
    make_run,
    unit_vector,
)
from features.resolution.services.support import CALIBRATION, make_resolver, make_titled_candidate


def test_close_alias_candidate_joins_existing_document_with_calibrated_confidence(db_session: Session) -> None:
    """Happy path: a name that matches an alias of a live document joins it, at the calibrated confidence."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    document = make_document(db_session, jurisdiction)
    make_alias(db_session, document, locale=CANONICAL_LOCALE, normalized_text="reisepass")
    candidate = make_titled_candidate(db_session, jurisdiction, "Antrag auf Reisepass")
    resolver = make_resolver()

    written = resolver.apply(db_session, resolver.plan(db_session, candidate.id), run)

    membership = db_session.get(DocumentMember, candidate.id)
    assert written is True
    assert membership is not None
    assert membership.document_id == document.id
    assert membership.method == AssignmentMethod.ALIAS
    assert membership.confidence == pytest.approx(CALIBRATION.precision_for(1.0))


def test_candidate_below_the_floor_never_merges(db_session: Session) -> None:
    """Negative path: a best member cosine below the floor proposes no merge, so the candidate becomes a singleton."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    document = make_document(db_session, jurisdiction)
    member = make_candidate(db_session, jurisdiction)
    embed(db_session, member, unit_vector(1.0))
    assign(db_session, member, document, run)
    candidate = make_titled_candidate(db_session, jurisdiction, "Heiratsurkunde")
    embed(db_session, candidate, unit_vector(0.1))
    resolver = make_resolver()

    resolver.apply(db_session, resolver.plan(db_session, candidate.id), run)

    membership = db_session.get(DocumentMember, candidate.id)
    assert membership is not None
    assert membership.document_id != document.id
    assert db_session.scalars(
        select(DocumentMember.candidate_id).where(DocumentMember.document_id == document.id)
    ).all() == [member.id]


def test_plan_writes_no_rows(db_session: Session) -> None:
    """Negative path: planning writes no document, alias, membership or decision row, whatever the outcome."""
    jurisdiction = make_jurisdiction(db_session)
    document = make_document(db_session, jurisdiction)
    make_alias(db_session, document, locale=CANONICAL_LOCALE, normalized_text="reisepass")
    candidate = make_titled_candidate(db_session, jurisdiction, "Reisepass")
    before = _row_counts(db_session)

    make_resolver().plan(db_session, candidate.id)

    assert _row_counts(db_session) == before


def _row_counts(session: Session) -> tuple[int, int, int, int]:
    """Return the row counts of documents, aliases, memberships and decisions."""
    models = (Document, DocumentAlias, DocumentMember, ResolutionDecision)
    return tuple(session.scalar(select(func.count()).select_from(model)) or 0 for model in models)
