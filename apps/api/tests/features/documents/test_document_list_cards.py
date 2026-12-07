"""The document list returns cards of visible documents, with category filter, sort and paging."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from datetime import datetime

import pytest
from app.main import create_app
from app.models.discovery import DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.resolution import AssignmentMethod, DocumentMember, DocumentOrigin, ResolutionRun
from litestar import Litestar
from litestar.testing import TestClient
from scripts.seed_taxonomy import seed_canonical_taxonomy
from sqlalchemy.orm import Session

from candidates_public_world import HOUSING, MOVING, Scene

URL = "/api/v1/documents"


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    """A client with no auth patches: the document list is public."""
    seed_canonical_taxonomy(db_session)
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def scene(db_session: Session) -> Scene:
    """One jurisdiction with candidates and their category scores."""
    return Scene(db_session)


def _document(
    session: Session,
    scene: Scene,
    slug: str,
    members: Sequence[DiscoveryDocumentCandidate],
    *,
    merged_into: Document | None = None,
    origin: DocumentOrigin = DocumentOrigin.RESOLVED,
    created_at: datetime | None = None,
) -> Document:
    """Persist a document whose members are ``members``, one resolution run and one assignment per member."""
    document = Document(
        jurisdiction_id=scene.jurisdiction.id,
        slug=slug,
        title_i18n={"de": slug},
        description_i18n={"de": ""},
        merged_into_id=None if merged_into is None else merged_into.id,
        origin=origin,
    )
    if created_at is not None:
        document.created_at = created_at
    session.add(document)
    session.flush()
    run = ResolutionRun(algorithm_version="test", calibration_version="test")
    session.add(run)
    session.flush()
    for candidate in members:
        session.add(
            DocumentMember(
                candidate_id=candidate.id,
                document_id=document.id,
                confidence=1.0,
                method=AssignmentMethod.SINGLETON,
                run_id=run.id,
            )
        )
    session.flush()
    return document


def test_tombstoned_and_memberless_documents_are_not_listed(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """Only the live resolved document with a member is listed.

    A tombstone is hidden, and so is a resolved document with no member. Suggestion documents are outside this
    rule: one without members stays listed, as the partner test below checks.
    """
    live = _document(db_session, scene, "live", [scene.scored("live-candidate", categories={HOUSING: 0.8})])
    _document(
        db_session, scene, "tombstoned", [scene.scored("old-candidate", categories={HOUSING: 0.7})], merged_into=live
    )
    _document(db_session, scene, "memberless", [], origin=DocumentOrigin.RESOLVED)

    body = client.get(URL).json()

    assert [item["slug"] for item in body["items"]] == ["live"]
    assert body["total"] == 1


def test_suggestion_document_without_members_stays_listed(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A suggestion document with no members is listed, as before the resolver (partner added at implementation)."""
    _document(db_session, scene, "suggested", [], origin=DocumentOrigin.SUGGESTION)

    body = client.get(URL).json()

    assert [item["slug"] for item in body["items"]] == ["suggested"]
    assert body["total"] == 1


def test_list_supports_category_filter_sort_and_paging(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """The category filter matches member scores, sort and paging apply, and each item is a card."""
    _document(db_session, scene, "alpha", [scene.scored("alpha-candidate", categories={HOUSING: 0.9})])
    _document(db_session, scene, "beta", [scene.scored("beta-candidate", categories={MOVING: 0.9})])
    _document(db_session, scene, "gamma", [scene.scored("gamma-candidate", categories={HOUSING: 0.4})])
    db_session.flush()
    query = {"filter[category]": HOUSING, "sort_by": "slug", "sort_order": "desc", "limit": "1"}

    first = client.get(URL, params=query).json()
    second = client.get(URL, params={**query, "offset": "1"}).json()

    assert first["total"] == 2
    assert [item["slug"] for item in first["items"]] == ["gamma"]
    assert [item["slug"] for item in second["items"]] == ["alpha"]
    card = first["items"][0]
    assert {"confidence", "rating", "flags", "categories", "translation", "group"} <= set(card)
    assert [tag["code"] for tag in card["categories"]] == [HOUSING]
