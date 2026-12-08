"""A tombstoned document id answers with a redirect to its live survivor, in one hop."""

from __future__ import annotations

from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document

DOCUMENTS = "/api/v1/documents"


def test_tombstoned_id_redirects_to_survivor_in_one_hop(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """The redirect names the survivor itself, so a client needs one request to reach the live document."""
    survivor = resolved_document(db_session, scene, "survivor", [scene.candidate("kept-candidate")])
    loser = resolved_document(db_session, scene, "loser", merged_into=survivor)
    db_session.flush()

    response = client.get(f"{DOCUMENTS}/{loser.id}", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == f"{DOCUMENTS}/{survivor.id}"


def test_merge_target_must_be_live(client: TestClient[Litestar], db_session: Session, scene: Scene) -> None:
    """A tombstone whose survivor is itself a tombstone gets no redirect: it is a 404, never a link to a tombstone."""
    final = resolved_document(db_session, scene, "final", [scene.candidate("final-candidate")])
    middle = resolved_document(db_session, scene, "middle", merged_into=final)
    first = resolved_document(db_session, scene, "first", merged_into=middle)
    db_session.flush()

    response = client.get(f"{DOCUMENTS}/{first.id}", follow_redirects=False)

    assert response.status_code == 404
    assert "location" not in response.headers
