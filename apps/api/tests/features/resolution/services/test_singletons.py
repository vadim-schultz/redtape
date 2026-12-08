"""Singletons and cannot-link: an unmatched name starts its own document, and seeded siblings never share one."""

from __future__ import annotations

import pytest
from app.features.resolution.domain.seed import CannotLink, ResolutionSeed
from app.features.resolution.services.errors import CandidateRejected
from app.features.resolution.services.known_links import KnownLinks
from app.models.document import Document
from app.models.resolution import AssignmentMethod, DocumentAlias, DocumentMember, DocumentOrigin
from app.models.search import CANONICAL_LOCALE
from sqlalchemy import select
from sqlalchemy.orm import Session

from features.resolution.repositories.support import (
    assign,
    embed,
    make_candidate,
    make_jurisdiction,
    make_run,
    unit_vector,
)
from features.resolution.services.support import (
    EDGE_WEIGHTS,
    make_resolver,
    make_slugged_document,
    make_titled_candidate,
    row_counts,
)


def test_unmatched_candidate_creates_singleton_document_and_alias(db_session: Session) -> None:
    """Happy path: an unmatched name becomes a suggestion document with its key as slug, one alias and one member."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    candidate = make_titled_candidate(db_session, jurisdiction, "Geburtsurkunde")
    resolver = make_resolver()

    written = resolver.apply(db_session, resolver.plan(db_session, candidate.id), run)

    membership = db_session.get(DocumentMember, candidate.id)
    assert written is True
    assert membership is not None
    assert membership.method == AssignmentMethod.SINGLETON
    assert membership.confidence == pytest.approx(1.0)
    document = db_session.get(Document, membership.document_id)
    assert document is not None
    assert document.slug == "geburtsurkunde"
    assert document.origin == DocumentOrigin.SUGGESTION
    assert document.jurisdiction_id == jurisdiction.id
    aliases = db_session.scalars(select(DocumentAlias).where(DocumentAlias.document_id == document.id)).all()
    assert [(alias.locale, alias.text, alias.normalized_text) for alias in aliases] == [
        (CANONICAL_LOCALE, "Geburtsurkunde", "geburtsurkunde")
    ]


def test_cannot_link_siblings_end_in_two_documents(db_session: Session) -> None:
    """Negative path: a seeded cannot-link pair keeps a near neighbour out of its sibling's document."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    birth = make_slugged_document(db_session, jurisdiction, "geburtsurkunde")
    member = make_candidate(db_session, jurisdiction)
    embed(db_session, member, unit_vector(0.95))
    assign(db_session, member, birth, run)
    candidate = make_titled_candidate(db_session, jurisdiction, "Heiratsurkunde")
    embed(db_session, candidate, unit_vector(1.0))
    seed = ResolutionSeed(
        document_keys=("geburtsurkunde", "heiratsurkunde"),
        cannot_link=(CannotLink(left="geburtsurkunde", right="heiratsurkunde"),),
    )
    resolver = make_resolver(KnownLinks.from_seed(seed))

    resolver.apply(db_session, resolver.plan(db_session, candidate.id), run)

    membership = db_session.get(DocumentMember, candidate.id)
    assert membership is not None
    assert membership.document_id != birth.id
    document = db_session.get(Document, membership.document_id)
    assert document is not None
    assert document.slug == "heiratsurkunde"


def test_unresolvable_title_is_rejected_without_writes(db_session: Session) -> None:
    """Negative path: a title with no usable text is rejected, and the database does not change."""
    jurisdiction = make_jurisdiction(db_session)
    candidate = make_titled_candidate(db_session, jurisdiction, "   ")
    before = row_counts(db_session)

    with pytest.raises(CandidateRejected, match="no usable name"):
        make_resolver().plan(db_session, candidate.id)

    assert row_counts(db_session) == before


def test_shared_edge_neighbourhood_raises_the_pair_score(db_session: Session) -> None:
    """Happy path: an edge that reaches the same far document as a member's edge adds its overlap to the score."""
    from features.resolution.repositories.support import make_document, make_edge, make_service

    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    near_doc = make_document(db_session, jurisdiction)
    far_doc = make_document(db_session, jurisdiction)
    member = make_candidate(db_session, jurisdiction)
    embed(db_session, member, unit_vector(1.0))
    assign(db_session, member, near_doc, run)
    far_member = make_candidate(db_session, jurisdiction)
    assign(db_session, far_member, far_doc, run)
    candidate = make_titled_candidate(db_session, jurisdiction, "Heiratsurkunde")
    embed(db_session, candidate, unit_vector(0.6))
    service = make_service(db_session, jurisdiction)
    make_edge(db_session, candidate, far_member, service)
    make_edge(db_session, member, far_member, service)

    plan = make_resolver(weights=EDGE_WEIGHTS).plan(db_session, candidate.id)

    assert plan.raw_score == pytest.approx((0.6 + 1.0) / 2, abs=1e-2)


def test_missing_edge_evidence_is_neutral_for_a_new_candidate(db_session: Session) -> None:
    """Negative path: a new candidate with no edges has no edge evidence, so the score is the member cosine alone."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    from features.resolution.repositories.support import make_document

    document = make_document(db_session, jurisdiction)
    member = make_candidate(db_session, jurisdiction)
    embed(db_session, member, unit_vector(1.0))
    assign(db_session, member, document, run)
    candidate = make_titled_candidate(db_session, jurisdiction, "Heiratsurkunde")
    embed(db_session, candidate, unit_vector(0.6))

    plan = make_resolver(weights=EDGE_WEIGHTS).plan(db_session, candidate.id)

    assert plan.raw_score == pytest.approx(0.6, abs=1e-2)


def test_slug_collision_gets_a_candidate_suffix(db_session: Session) -> None:
    """Negative path: a singleton whose key is taken in its jurisdiction gets a suffix, so the slug stays unique."""
    jurisdiction = make_jurisdiction(db_session)
    run = make_run(db_session)
    taken = make_slugged_document(db_session, jurisdiction, "pass-u")
    candidate = make_titled_candidate(db_session, jurisdiction, "Pass ü")
    resolver = make_resolver()

    resolver.apply(db_session, resolver.plan(db_session, candidate.id), run)

    membership = db_session.get(DocumentMember, candidate.id)
    assert membership is not None
    created = db_session.get(Document, membership.document_id)
    assert created is not None
    assert created.id != taken.id
    assert created.slug.startswith("pass-u-")
