"""The related section of a document: its group siblings as cards, most similar first, and the tombstone redirect.

The target carries the first axis as its embedding, so its centroid cosine with each sibling is the sibling's first
coordinate. The siblings sit at 0.9, 0.5 and 0.2. The client and scene fixtures come from this folder's conftest.
"""

from __future__ import annotations

from app.config import settings
from app.models.document import Document
from app.models.resolution import DocumentGroup
from app.models.search import CANONICAL_LOCALE, EMBEDDING_DIM, CandidateEmbedding
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document
from features.resolution.repositories.support import unit_vector

DOCUMENTS = "/api/v1/documents"
TEXT_HASH = "b" * 64


def _grouped_document(session: Session, scene: Scene, group: DocumentGroup, slug: str, cosine: float) -> Document:
    """Persist a document in ``group`` whose one member embeds with ``cosine`` to the first axis, for the app's model."""
    candidate = scene.candidate(f"{slug}-candidate")
    session.add(
        CandidateEmbedding(
            candidate_id=candidate.id,
            model=settings.embedding_model,
            locale=CANONICAL_LOCALE,
            dim=EMBEDDING_DIM,
            text_hash=TEXT_HASH,
            embedding=unit_vector(cosine),
        )
    )
    document = resolved_document(session, scene, slug, [candidate])
    document.group_id = group.id
    session.flush()
    return document


def test_related_returns_siblings_most_similar_first(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """Valid input: a group of four returns its three siblings ordered by centroid similarity, and the group size."""
    group = DocumentGroup(code="related-ausweise", label_i18n={"de": "Ausweise"})
    db_session.add(group)
    db_session.flush()
    target = _grouped_document(db_session, scene, group, "target", cosine=1.0)
    _grouped_document(db_session, scene, group, "far", cosine=0.2)
    _grouped_document(db_session, scene, group, "near", cosine=0.9)
    _grouped_document(db_session, scene, group, "middle", cosine=0.5)

    response = client.get(f"{DOCUMENTS}/{target.id}/related", params={"limit": 6})

    assert response.status_code == 200
    body = response.json()
    assert [item["slug"] for item in body["items"]] == ["near", "middle", "far"]
    assert body["group_total"] == 4


def test_document_without_group_has_no_related(client: TestClient[Litestar], db_session: Session, scene: Scene) -> None:
    """Invalid input: a document with no group has no related documents and a group size of zero."""
    solo = resolved_document(db_session, scene, "solo", [scene.candidate("solo-candidate")])
    db_session.flush()

    response = client.get(f"{DOCUMENTS}/{solo.id}/related")

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["group_total"] == 0


def test_tombstone_related_redirects(client: TestClient[Litestar], db_session: Session, scene: Scene) -> None:
    """Invalid input: a tombstoned id answers 307 to the related route of its live survivor, in one hop."""
    survivor = resolved_document(db_session, scene, "kept", [scene.candidate("kept-candidate")])
    loser = resolved_document(db_session, scene, "merged", merged_into=survivor)
    db_session.flush()

    response = client.get(f"{DOCUMENTS}/{loser.id}/related", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == f"{DOCUMENTS}/{survivor.id}/related"
