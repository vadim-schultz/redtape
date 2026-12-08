"""The members of a document: the candidates behind it, each with its own confidence and assignment method."""

from __future__ import annotations

import uuid

from app.models.resolution import AssignmentMethod
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import assign, resolved_document

DOCUMENTS = "/api/v1/documents"


def test_members_endpoint_lists_candidates_with_confidence_and_method(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """Each member is listed with its own assignment confidence and method, the strongest first."""
    strong = scene.candidate("strong-candidate")
    absorbed = scene.candidate("absorbed-candidate", title={"de": "Ausweis"})
    document = resolved_document(db_session, scene, "identity-card")
    assign(db_session, document, strong, confidence=0.9, method=AssignmentMethod.SCORE)
    assign(db_session, document, absorbed, confidence=0.55, method=AssignmentMethod.ALIAS)
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{document.id}/members").json()

    assert [(item["id"], item["confidence"], item["method"]) for item in body["items"]] == [
        (str(strong.id), 0.9, "score"),
        (str(absorbed.id), 0.55, "alias"),
    ]


def test_unknown_id_is_404(client: TestClient[Litestar]) -> None:
    """A members request for an id that no document has is a 404 with the document message."""
    response = client.get(f"{DOCUMENTS}/{uuid.uuid4()}/members")

    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found"


def test_members_of_a_tombstoned_id_redirect_to_survivor_members(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A tombstoned id redirects in one hop, with 307, to the members of its live survivor (partner, happy path)."""
    survivor = resolved_document(db_session, scene, "survivor", [scene.candidate("kept-candidate")])
    loser = resolved_document(db_session, scene, "loser", merged_into=survivor)
    db_session.flush()

    response = client.get(f"{DOCUMENTS}/{loser.id}/members", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == f"{DOCUMENTS}/{survivor.id}/members"


def test_members_of_a_chained_tombstone_are_not_served(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A tombstone whose survivor is itself a tombstone answers 404, never a redirect to a tombstone."""
    final = resolved_document(db_session, scene, "final", [scene.candidate("final-candidate")])
    middle = resolved_document(db_session, scene, "middle", merged_into=final)
    first = resolved_document(db_session, scene, "first", merged_into=middle)
    db_session.flush()

    response = client.get(f"{DOCUMENTS}/{first.id}/members", follow_redirects=False)

    assert response.status_code == 404
    assert "location" not in response.headers
