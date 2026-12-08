"""Ambiguous band: a candidate between the floor and accept goes to the adjudicator with at most five documents."""

from __future__ import annotations

from app.features.resolution.services.outcomes import Adjudicate, Create
from app.models.resolution import DocumentMember
from sqlalchemy.orm import Session

from features.resolution.repositories.support import (
    assign,
    embed,
    make_candidate,
    make_document,
    make_jurisdiction,
    make_run,
    unit_vector,
)
from features.resolution.services.support import make_resolver, make_titled_candidate, row_counts

BAND_COSINES = (0.78, 0.75, 0.72, 0.70, 0.65, 0.60)
"""Six member cosines between the floor (0.5) and accept (0.8) of the test policy, in descending order."""


def test_ambiguous_band_returns_an_adjudication_packet_of_at_most_five_documents(db_session: Session) -> None:
    """Happy path: six documents in the band give a packet of the five highest, and the candidate waits unwritten."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    documents = []
    for cosine in BAND_COSINES:
        document = make_document(db_session, jurisdiction)
        member = make_candidate(db_session, jurisdiction)
        embed(db_session, member, unit_vector(cosine))
        assign(db_session, member, document, run)
        documents.append(document)
    candidate = make_titled_candidate(db_session, jurisdiction, "Heiratsurkunde")
    embed(db_session, candidate, unit_vector(1.0))
    resolver = make_resolver()
    before = row_counts(db_session)

    plan = resolver.plan(db_session, candidate.id)

    assert isinstance(plan.outcome, Adjudicate)
    packet = plan.outcome.packet
    assert packet.candidate_id == candidate.id
    assert [entry.document_id for entry in packet.documents] == [document.id for document in documents[:5]]
    assert [round(entry.raw_score, 2) for entry in packet.documents] == [0.78, 0.75, 0.72, 0.7, 0.65]
    assert resolver.apply(db_session, plan, run) is False
    assert db_session.get(DocumentMember, candidate.id) is None
    assert row_counts(db_session)[2:] == before[2:]


def test_ambiguous_band_with_no_candidate_documents_returns_no_packet(db_session: Session) -> None:
    """Negative path: when no retrieved document reaches the floor, there is no packet and no adjudication."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    document = make_document(db_session, jurisdiction)
    member = make_candidate(db_session, jurisdiction)
    embed(db_session, member, unit_vector(0.3))
    assign(db_session, member, document, run)
    candidate = make_titled_candidate(db_session, jurisdiction, "Heiratsurkunde")
    embed(db_session, candidate, unit_vector(1.0))

    plan = make_resolver().plan(db_session, candidate.id)

    assert isinstance(plan.outcome, Create)
