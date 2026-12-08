"""Representative: a document's stored title is its representative's title, and a representative change copies it."""

from __future__ import annotations

import uuid

import pytest
from app.features.resolution.services.merge import merge_documents
from app.features.resolution.services.representative import reselect
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction
from app.models.resolution import DocumentMember
from app.models.search import CANONICAL_LOCALE
from sqlalchemy.orm import Session

from features.resolution.repositories.support import (
    assign,
    make_alias,
    make_document,
    make_jurisdiction,
    make_run,
    make_service,
)
from features.resolution.services.support import make_mentions, make_resolver, make_titled_candidate


def _member(session: Session, jurisdiction: Jurisdiction, title: str, mentions: int) -> DiscoveryDocumentCandidate:
    """Return a candidate in ``jurisdiction`` with ``title`` and ``mentions`` mentions."""
    candidate = make_titled_candidate(session, jurisdiction, title)
    make_mentions(session, candidate, make_service(session, jurisdiction), mentions)
    return candidate


def _represented_document(session: Session, representative: DiscoveryDocumentCandidate, document: Document) -> None:
    """Make ``representative`` the member and the representative of ``document``, with the document's title."""
    assign(session, representative, document, make_run(session))
    document.representative_candidate_id = representative.id
    document.title_i18n = dict(representative.title_i18n)
    session.flush()


def test_joined_document_title_follows_its_new_representative(db_session: Session) -> None:
    """Happy path: a joiner with more mentions becomes the representative, and the document title becomes its title."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    document = make_document(db_session, jurisdiction)
    make_alias(db_session, document, locale=CANONICAL_LOCALE, normalized_text="reisepass")
    representative = _member(db_session, jurisdiction, "Reisepass", mentions=1)
    _represented_document(db_session, representative, document)
    joiner = _member(db_session, jurisdiction, "Antrag auf Reisepass", mentions=3)
    resolver = make_resolver()

    resolver.apply(db_session, resolver.plan(db_session, joiner.id), run)

    db_session.refresh(document)
    assert document.representative_candidate_id == joiner.id
    assert document.title_i18n == joiner.title_i18n


def test_membership_change_that_keeps_the_representative_leaves_the_title(db_session: Session) -> None:
    """Negative path: a joiner with fewer mentions leaves the representative, and the stored title, unchanged."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    document = make_document(db_session, jurisdiction)
    make_alias(db_session, document, locale=CANONICAL_LOCALE, normalized_text="reisepass")
    representative = _member(db_session, jurisdiction, "Reisepass", mentions=3)
    _represented_document(db_session, representative, document)
    title_before = dict(document.title_i18n)
    joiner = _member(db_session, jurisdiction, "Antrag auf Reisepass", mentions=1)
    resolver = make_resolver()

    resolver.apply(db_session, resolver.plan(db_session, joiner.id), run)

    db_session.refresh(document)
    assert document.representative_candidate_id == representative.id
    assert document.title_i18n == title_before


def test_merged_survivor_title_follows_its_new_representative(db_session: Session) -> None:
    """Happy path: after a merge, the survivor takes the loser's member as representative, with that member's title."""
    jurisdiction = make_jurisdiction(db_session)
    survivor = make_document(db_session, jurisdiction)
    loser = make_document(db_session, jurisdiction)
    representative = _member(db_session, jurisdiction, "Reisepass", mentions=1)
    _represented_document(db_session, representative, survivor)
    bridged = _member(db_session, jurisdiction, "Reisepass Erwachsene", mentions=3)
    _represented_document(db_session, bridged, loser)

    merge_documents(db_session, survivor_id=survivor.id, loser_id=loser.id)

    db_session.refresh(survivor)
    assert survivor.representative_candidate_id == bridged.id
    assert survivor.title_i18n == bridged.title_i18n


def test_singleton_title_is_its_candidates_title(db_session: Session) -> None:
    """Happy path: a new singleton takes its candidate as representative, in the same write as its title."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    candidate = _member(db_session, jurisdiction, "Geburtsurkunde", mentions=2)
    resolver = make_resolver()

    resolver.apply(db_session, resolver.plan(db_session, candidate.id), run)

    membership_document_id = db_session.get(DocumentMember, candidate.id).document_id  # type: ignore[union-attr]
    document = db_session.get(Document, membership_document_id)
    assert document is not None
    assert document.representative_candidate_id == candidate.id
    assert document.title_i18n == candidate.title_i18n


def test_reselect_refuses_a_missing_document(db_session: Session) -> None:
    """Negative path (DD12): reselecting a document that does not exist raises and writes nothing."""
    with pytest.raises(LookupError):
        reselect(db_session, uuid.uuid4())
