"""The document detail carries the standing fields of its members, so a singleton reads like its candidate (I2).

A document with no members shows its own category links and text, and no member fields. The group and the aliases
are the document's own: the group it belongs to, and the names it is called by, each with its locale. The client and
scene fixtures come from this folder's conftest.
"""

from __future__ import annotations

from app.features.documents.repository import DocumentRepository
from app.features.documents.services.promotion import store_description_texts
from app.models.document import Document
from app.models.resolution import DocumentAlias, DocumentGroup, DocumentOrigin
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document
from search_support import search_store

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
            origin=DocumentOrigin.RESOLVED,
        ),
        category_scores={HOME: 0.7},
    )
    store_description_texts(search_store(), document, {"de": "Eigener Text"})
    db_session.flush()

    response = client.get(f"{DOCUMENTS}/{document.id}")

    assert response.status_code == 200
    body = response.json()
    assert [(tag["code"], tag["confidence"]) for tag in body["categories"]] == [(HOME, 0.7)]
    assert body["description"] == "Eigener Text"
    assert body["mention_count"] == 0
    assert body["representative_candidate_id"] is None
    assert body["description_source"] is None


def test_detail_reports_group_and_aliases_of_its_group(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A document in a group reports the group's code and label, and its own aliases with their locale."""
    group = DocumentGroup(code="ausweisdokument", label_i18n={"de": "Ausweisdokument"})
    db_session.add(group)
    db_session.flush()
    document = resolved_document(db_session, scene, "personalausweis", [scene.candidate("personalausweis-form")])
    document.group_id = group.id
    db_session.add(
        DocumentAlias(
            document_id=document.id,
            locale="de",
            text="Ausweis",
            normalized_text="ausweis",
            source="test",
            confidence=0.9,
        )
    )
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{document.id}").json()

    assert body["group"] == {"code": "ausweisdokument", "label": "Ausweisdokument", "text_locale": "de"}
    assert body["aliases"] == [{"text": "Ausweis", "text_locale": "de"}]


def test_detail_without_a_group_reports_no_group_and_no_aliases(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A document with no group reports no group, and no alias of another document leaks into its detail."""
    document = resolved_document(db_session, scene, "passport", [scene.candidate("passport-form")])
    other = resolved_document(db_session, scene, "other", [scene.candidate("other-form")])
    db_session.add(
        DocumentAlias(
            document_id=other.id,
            locale="de",
            text="Anderer Name",
            normalized_text="anderer name",
            source="test",
            confidence=0.9,
        )
    )
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{document.id}").json()

    assert body["group"] is None
    assert body["aliases"] == []
