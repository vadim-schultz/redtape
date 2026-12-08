"""Bridging merge: a candidate that bridges two documents folds the loser into the survivor and tombstones it."""

from __future__ import annotations

import pytest
from app.features.resolution.services.errors import MergeRefused
from app.features.resolution.services.merge import merge_documents
from app.models.document import Document
from app.models.resolution import DocumentAlias, DocumentMember
from app.models.search import CANONICAL_LOCALE
from sqlalchemy import select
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
from features.resolution.services.support import make_resolver, make_titled_candidate, row_counts


def test_bridging_candidate_merges_two_documents_and_tombstones_the_loser(db_session: Session) -> None:
    """Happy path: the candidate joins the survivor, the loser's member and alias move to it, and the loser is tombstoned."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    survivor = make_document(db_session, jurisdiction)
    make_alias(db_session, survivor, locale=CANONICAL_LOCALE, normalized_text="heiratsurkunde")
    loser = make_document(db_session, jurisdiction)
    loser_alias = make_alias(db_session, loser, locale=CANONICAL_LOCALE, normalized_text="standesamtsurkunde")
    loser_member = make_candidate(db_session, jurisdiction)
    embed(db_session, loser_member, unit_vector(0.95))
    assign(db_session, loser_member, loser, run)
    candidate = make_titled_candidate(db_session, jurisdiction, "Heiratsurkunde")
    embed(db_session, candidate, unit_vector(1.0))
    resolver = make_resolver()

    resolver.apply(db_session, resolver.plan(db_session, candidate.id), run)

    db_session.refresh(loser)
    membership = db_session.get(DocumentMember, candidate.id)
    assert membership is not None
    assert membership.document_id == survivor.id
    assert loser.merged_into_id == survivor.id
    assert db_session.get(DocumentMember, loser_member.id).document_id == survivor.id  # type: ignore[union-attr]
    moved_alias = db_session.get(DocumentAlias, loser_alias.id)
    assert moved_alias is not None
    assert moved_alias.document_id == survivor.id


def test_merge_into_a_tombstoned_document_is_refused(db_session: Session) -> None:
    """Negative path: a merge into a tombstoned survivor is refused, and no row moves (I3)."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    live = make_document(db_session, jurisdiction)
    tombstone = make_document(db_session, jurisdiction)
    tombstone.merged_into_id = live.id
    db_session.flush()
    loser = make_document(db_session, jurisdiction)
    member = make_candidate(db_session, jurisdiction)
    embed(db_session, member, unit_vector(0.9))
    assign(db_session, member, loser, run)
    before = row_counts(db_session)

    with pytest.raises(MergeRefused):
        merge_documents(db_session, survivor_id=tombstone.id, loser_id=loser.id)

    db_session.refresh(loser)
    assert loser.merged_into_id is None
    assert db_session.get(DocumentMember, member.id).document_id == loser.id  # type: ignore[union-attr]
    assert db_session.scalars(select(Document).where(Document.merged_into_id == tombstone.id)).all() == []
    assert row_counts(db_session) == before


def test_merge_of_a_tombstoned_loser_is_refused(db_session: Session) -> None:
    """Negative path (DD12): a loser that another merge already tombstoned is refused after the row lock, unchanged."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    survivor = make_document(db_session, jurisdiction)
    other = make_document(db_session, jurisdiction)
    loser = make_document(db_session, jurisdiction)
    loser.merged_into_id = other.id
    db_session.flush()
    member = make_candidate(db_session, jurisdiction)
    embed(db_session, member, unit_vector(0.9))
    assign(db_session, member, loser, run)
    before = row_counts(db_session)

    with pytest.raises(MergeRefused, match="tombstoned"):
        merge_documents(db_session, survivor_id=survivor.id, loser_id=loser.id)

    assert db_session.get(DocumentMember, member.id).document_id == loser.id  # type: ignore[union-attr]
    assert row_counts(db_session) == before
