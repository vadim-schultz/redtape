"""Edge neighbourhood: the documents at the far ends of the requirement edges of a candidate, in both directions."""

from __future__ import annotations

from app.features.resolution.repositories.edges import edge_neighbourhood
from sqlalchemy.orm import Session

from features.resolution.repositories.support import (
    assign,
    make_candidate,
    make_document,
    make_edge,
    make_jurisdiction,
    make_run,
    make_service,
)


def test_edge_neighbourhood_maps_far_ends_to_documents(db_session: Session) -> None:
    """Happy path: a required candidate and a dependent candidate each map to the document they belong to."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    service = make_service(db_session, jurisdiction)
    center = make_candidate(db_session, jurisdiction)
    required_doc = make_document(db_session, jurisdiction)
    required = make_candidate(db_session, jurisdiction)
    assign(db_session, required, required_doc, run)
    dependent_doc = make_document(db_session, jurisdiction)
    dependent = make_candidate(db_session, jurisdiction)
    assign(db_session, dependent, dependent_doc, run)
    make_edge(db_session, center, required, service)
    make_edge(db_session, dependent, center, service)

    found = edge_neighbourhood(db_session, candidate_ids=[center.id])

    assert len(found) == 2
    assert {(row.near_candidate_id, row.far_candidate_id, row.document_id) for row in found} == {
        (center.id, required.id, required_doc.id),
        (center.id, dependent.id, dependent_doc.id),
    }


def test_edge_to_unassigned_candidate_is_dropped(db_session: Session) -> None:
    """Negative path: an edge whose far end has no membership is dropped; the edge to an assigned end is kept."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    service = make_service(db_session, jurisdiction)
    center = make_candidate(db_session, jurisdiction)
    unassigned = make_candidate(db_session, jurisdiction)
    assigned_doc = make_document(db_session, jurisdiction)
    assigned = make_candidate(db_session, jurisdiction)
    assign(db_session, assigned, assigned_doc, run)
    make_edge(db_session, center, unassigned, service)
    make_edge(db_session, center, assigned, service)

    found = edge_neighbourhood(db_session, candidate_ids=[center.id])

    assert [(row.far_candidate_id, row.document_id) for row in found] == [(assigned.id, assigned_doc.id)]
