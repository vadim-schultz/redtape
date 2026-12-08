"""Fragments in the resolver: a fragment plans no outcome, so it writes no document and its claim settles without a packet."""

from __future__ import annotations

from app.models.document import Document
from app.models.resolution import DocumentMember
from app.models.search import WorkTaskStatus
from sqlalchemy.orm import Session

from features.resolution.controllers.support import make_queue, new_key_id, run_count, task_for
from features.resolution.repositories.support import (
    EMBEDDING_MODEL,
    TEXT_HASH,
    embed,
    make_jurisdiction,
    make_run,
    unit_vector,
)
from features.resolution.services.support import make_resolver, make_titled_candidate, row_counts

FRAGMENT_TITLE = "auf Anforderung weitere Unterlagen"
"""A clause that names no document type, so the classifier flags it."""


def test_document_candidate_resolves_as_before(db_session: Session) -> None:
    """Happy path: a document-like candidate with no match still becomes a singleton document with one member."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    candidate = make_titled_candidate(db_session, jurisdiction, "Reisepass")
    resolver = make_resolver()

    written = resolver.apply(db_session, resolver.plan(db_session, candidate.id), run)

    membership = db_session.get(DocumentMember, candidate.id)
    assert written is True
    assert membership is not None
    document = db_session.get(Document, membership.document_id)
    assert document is not None
    assert document.slug == "reisepass"


def test_fragment_candidate_writes_no_document_alias_membership_or_decision(db_session: Session) -> None:
    """Negative path: a fragment plans no outcome, so apply writes no document, alias, membership or decision."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    candidate = make_titled_candidate(db_session, jurisdiction, FRAGMENT_TITLE)
    embed(db_session, candidate, unit_vector(1.0))
    resolver = make_resolver()
    before = row_counts(db_session)

    written = resolver.apply(db_session, resolver.plan(db_session, candidate.id), run)

    assert written is False
    assert row_counts(db_session) == before
    assert db_session.get(DocumentMember, candidate.id) is None


def test_fragment_task_settles_without_a_verdict(db_session: Session) -> None:
    """Happy path, partner: the claim of a fragment settles its task with no packet, and opens no run or document."""
    jurisdiction = make_jurisdiction(db_session)
    candidate = make_titled_candidate(db_session, jurisdiction, FRAGMENT_TITLE)
    embed(db_session, candidate, unit_vector(1.0))
    queue = make_queue(db_session)
    queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)
    before = row_counts(db_session)

    response = queue.claim(new_key_id(db_session), limit=5)

    assert response.items == []
    assert task_for(db_session, candidate.id).status == WorkTaskStatus.COMPLETED
    assert row_counts(db_session) == before
    assert run_count(db_session) == 0
