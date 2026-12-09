"""The document detail carries the standing fields of its members, so a singleton reads like its candidate (I2).

A document with no members shows its own category links and text, and no member fields. The client and scene
fixtures come from this folder's conftest.
"""

from __future__ import annotations

from app.features.documents.repository import DocumentRepository
from app.models.document import Document
from app.models.resolution import DocumentOrigin
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document

DOCUMENTS = "/api/v1/documents"
CANDIDATES = "/api/v1/candidates"
HOME = "home-and-housing"
PARITY_FIELDS = ("categories", "flags", "rating", "confidence", "description")


def _parity(body: dict[str, object]) -> dict[str, object]:
    """Return the fields that a singleton document and its candidate must share."""
    return {field: body[field] for field in PARITY_FIELDS}


def test_singleton_document_detail_matches_candidate_detail(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A singleton's detail shows the candidate's categories, flags, rating, confidence and description."""
    candidate = scene.scored("passport-form", categories={HOME: 0.8}, title={"de": "Reisepass"})
    scene.edge(candidate, scene.candidate("birth-certificate"))
    document = resolved_document(db_session, scene, "passport", [candidate])
    db_session.flush()

    detail = client.get(f"{DOCUMENTS}/{document.id}").json()
    candidate_detail = client.get(f"{CANDIDATES}/{candidate.id}").json()

    assert _parity(detail) == _parity(candidate_detail)


def test_memberless_document_detail_uses_its_own_row(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A document with no members answers 200 with its own categories and text, and no member fields."""
    document = DocumentRepository(db_session).add(
        Document(
            jurisdiction_id=scene.jurisdiction.id,
            slug="memberless",
            title_i18n={"de": "Eigener Titel"},
            description_i18n={"de": "Eigener Text"},
            origin=DocumentOrigin.RESOLVED,
        ),
        category_scores={HOME: 0.7},
    )
    db_session.flush()

    response = client.get(f"{DOCUMENTS}/{document.id}")

    assert response.status_code == 200
    body = response.json()
    assert [(tag["code"], tag["confidence"]) for tag in body["categories"]] == [(HOME, 0.7)]
    assert body["description"] == "Eigener Text"
    assert body["mention_count"] == 0
    assert body["representative_candidate_id"] is None
    assert body["description_source"] is None
