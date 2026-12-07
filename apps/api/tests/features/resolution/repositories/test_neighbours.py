"""Neighbours: the nearest assigned members of a candidate, read from the candidate embedding index."""

from __future__ import annotations

import pytest
from app.features.resolution.repositories.neighbours import NeighbourQuery, nearest_assigned_members
from app.features.search.repositories.vector_scan import apply_vector_scan
from app.models.search import CANONICAL_LOCALE
from sqlalchemy.orm import Session

from features.resolution.repositories.support import (
    EMBEDDING_MODEL,
    assign,
    embed,
    make_candidate,
    make_document,
    make_jurisdiction,
    make_run,
    unit_vector,
)


def test_neighbours_return_documents_of_nearest_assigned_members(db_session: Session) -> None:
    """Happy path: the nearest assigned members come back nearest first, each with its document and cosine."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    query = make_candidate(db_session, jurisdiction)
    embed(db_session, query, unit_vector(1.0))
    first_doc = make_document(db_session, jurisdiction)
    second_doc = make_document(db_session, jurisdiction)
    nearest = make_candidate(db_session, jurisdiction)
    embed(db_session, nearest, unit_vector(0.9))
    assign(db_session, nearest, first_doc, run)
    second = make_candidate(db_session, jurisdiction)
    embed(db_session, second, unit_vector(0.6))
    assign(db_session, second, second_doc, run)
    cut_off = make_candidate(db_session, jurisdiction)
    embed(db_session, cut_off, unit_vector(0.3))
    assign(db_session, cut_off, first_doc, run)

    found = nearest_assigned_members(
        db_session, NeighbourQuery(candidate_id=query.id, model=EMBEDDING_MODEL, limit=2), scan=apply_vector_scan
    )

    assert [(row.candidate_id, row.document_id) for row in found] == [
        (nearest.id, first_doc.id),
        (second.id, second_doc.id),
    ]
    assert [row.similarity for row in found] == pytest.approx([0.9, 0.6], abs=1e-2)


def test_neighbours_exclude_the_candidate_itself_and_unassigned_candidates(db_session: Session) -> None:
    """Negative path: the query candidate and a candidate without a membership never appear, even when nearest."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    document = make_document(db_session, jurisdiction)
    query = make_candidate(db_session, jurisdiction)
    embed(db_session, query, unit_vector(1.0))
    assign(db_session, query, document, run)
    unassigned = make_candidate(db_session, jurisdiction)
    embed(db_session, unassigned, unit_vector(0.95))
    member = make_candidate(db_session, jurisdiction)
    embed(db_session, member, unit_vector(0.5))
    assign(db_session, member, document, run)

    found = nearest_assigned_members(
        db_session, NeighbourQuery(candidate_id=query.id, model=EMBEDDING_MODEL, limit=5), scan=apply_vector_scan
    )

    assert [(row.candidate_id, row.document_id) for row in found] == [(member.id, document.id)]


def test_missing_embedding_returns_no_neighbours_without_error(db_session: Session) -> None:
    """Negative path: a candidate without an embedding has no neighbours, and the call does not raise."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    document = make_document(db_session, jurisdiction)
    query = make_candidate(db_session, jurisdiction)
    member = make_candidate(db_session, jurisdiction)
    embed(db_session, member, unit_vector(0.5))
    assign(db_session, member, document, run)

    found = nearest_assigned_members(
        db_session, NeighbourQuery(candidate_id=query.id, model=EMBEDDING_MODEL, limit=5), scan=apply_vector_scan
    )

    assert found == []


def test_canonical_locale_vectors_are_used(db_session: Session) -> None:
    """Happy path: the query and the neighbour are compared by their canonical vectors, not by their English ones."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    document = make_document(db_session, jurisdiction)
    query = make_candidate(db_session, jurisdiction)
    embed(db_session, query, unit_vector(1.0), locale=CANONICAL_LOCALE)
    embed(db_session, query, unit_vector(0.0), locale="en")
    member = make_candidate(db_session, jurisdiction)
    embed(db_session, member, unit_vector(0.8), locale=CANONICAL_LOCALE)
    embed(db_session, member, unit_vector(0.99), locale="en")
    assign(db_session, member, document, run)

    found = nearest_assigned_members(
        db_session,
        NeighbourQuery(candidate_id=query.id, model=EMBEDDING_MODEL, limit=5),
        scan=apply_vector_scan,
    )

    assert [(row.candidate_id, row.document_id) for row in found] == [(member.id, document.id)]
    assert found[0].similarity == pytest.approx(0.8, abs=1e-2)


def test_non_canonical_locale_vectors_are_ignored(db_session: Session) -> None:
    """Negative path: a candidate with only an English vector is no neighbour, however near that vector is."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    document = make_document(db_session, jurisdiction)
    query = make_candidate(db_session, jurisdiction)
    embed(db_session, query, unit_vector(1.0), locale=CANONICAL_LOCALE)
    english_only = make_candidate(db_session, jurisdiction)
    embed(db_session, english_only, unit_vector(0.99), locale="en")
    assign(db_session, english_only, document, run)
    german = make_candidate(db_session, jurisdiction)
    embed(db_session, german, unit_vector(0.4), locale=CANONICAL_LOCALE)
    assign(db_session, german, document, run)

    found = nearest_assigned_members(
        db_session,
        NeighbourQuery(candidate_id=query.id, model=EMBEDDING_MODEL, limit=5),
        scan=apply_vector_scan,
    )

    assert [row.candidate_id for row in found] == [german.id]
