"""Document search: ``GET /api/v1/documents?q=`` runs the fused legs and the alias leg, and lists each document once."""

from __future__ import annotations

from collections.abc import Iterator, Sequence

import pytest
from app.config import settings
from app.features.candidates.dependencies import provide_search_planner
from app.features.documents.dependencies import provide_document_search
from app.features.search.domain.query import normalise_query
from app.main import create_app
from app.models.document import Document
from app.models.resolution import DocumentAlias
from litestar import Litestar
from litestar.testing import TestClient
from scripts.seed_taxonomy import seed_canonical_taxonomy
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document
from query_embedder_support import FakeQueryEmbedder
from search_query_world import query_vector
from search_support import search_service

URL = "/api/v1/documents"


@pytest.fixture
def search_client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    """A client with hybrid search on and an embedder that embeds no query, so search runs its lexical legs."""
    seed_canonical_taxonomy(db_session)
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    monkeypatch.setattr("app.features.search.dependencies.get_query_embedder", lambda: FakeQueryEmbedder())
    monkeypatch.setattr(settings, "search_hybrid_enabled", True)
    with TestClient(create_app()) as test_client:
        yield test_client


def _resolved_with_text(
    session: Session, scene: Scene, slug: str, titles: Sequence[str], *, aliases: Sequence[str] = ()
) -> Document:
    """Persist a resolved document whose members carry the search text of ``titles``, and its English aliases."""
    members = [scene.candidate(f"{slug}-{index}", title={"de": title}) for index, title in enumerate(titles)]
    for member in members:
        search_service(session).refresh(member.id)
    document = resolved_document(session, scene, slug, members)
    for alias in aliases:
        session.add(
            DocumentAlias(
                document_id=document.id,
                locale="en",
                text=alias,
                normalized_text=alias.lower(),
                source="test",
                confidence=1.0,
            )
        )
    session.flush()
    return document


def test_query_passport_finds_the_reisepass_document_through_the_alias_leg(
    search_client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """The English alias "Passport" finds the Reisepass document, though no title or member text says "passport"."""
    _resolved_with_text(db_session, scene, "reisepass", ["Reisepass beantragen"], aliases=["Passport"])

    body = search_client.get(URL, params={"q": "passport"}).json()

    assert [item["slug"] for item in body["items"]] == ["reisepass"]
    assert body["total"] == 1


def test_two_matching_members_return_their_document_once(
    search_client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """Two members of one document that both match the query list the document once; an unrelated one stays out."""
    _resolved_with_text(db_session, scene, "reisepass", ["Reisepass beantragen", "Reisepass verlängern"])
    _resolved_with_text(db_session, scene, "personalausweis", ["Personalausweis beantragen"])

    body = search_client.get(URL, params={"q": "reisepass"}).json()

    assert [item["slug"] for item in body["items"]] == ["reisepass"]
    assert body["total"] == 1


def test_search_mode_and_cutoffs_match_the_candidate_search(monkeypatch: pytest.MonkeyPatch) -> None:
    """For each query the document planner picks the candidate planner's mode and its exact retrieval parameters."""
    monkeypatch.setattr(settings, "search_hybrid_enabled", True)
    embedder = FakeQueryEmbedder(vectors={"reisepass": query_vector()})
    candidates, documents = provide_search_planner(embedder), provide_document_search(embedder)

    for text in ("reisepass", "passport"):
        candidate = candidates.retrieval_for(normalise_query(text, "de"))
        document = documents.retrieval_for(text, "de")

        assert document is not None
        assert (document.mode, document.params) == (candidate.mode, candidate.params)


def test_the_document_whose_best_member_matches_best_ranks_first(
    search_client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A document ranks by its best member: a title match beats a text-only match listed earlier by slug.

    Added at implementation (partner of the grouping loop): the rank order had no test of its own.
    """
    weak = scene.candidate("alpha-member", title={"de": "Ausweisantrag"})
    scene.mention(weak, scene.procedure(), excerpt="Reisepass")
    search_service(db_session).refresh(weak.id)
    resolved_document(db_session, scene, "alpha", [weak])
    _resolved_with_text(db_session, scene, "zeta", ["Reisepass beantragen"])

    body = search_client.get(URL, params={"q": "reisepass"}).json()

    assert [item["slug"] for item in body["items"]] == ["zeta", "alpha"]
