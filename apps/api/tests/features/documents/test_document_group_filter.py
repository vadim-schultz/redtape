"""The document list shows each card's group and filters by it; the group pass never changes membership.

The twins carry the same embedding, so their cosine is one and they form a group. The stranger carries an orthogonal
embedding, so it stays ungrouped. The client and scene fixtures come from this folder's conftest.
"""

from __future__ import annotations

import uuid

from app.features.resolution.services.groups import GroupPass
from app.models.document import Document
from app.models.resolution import DocumentGroup, DocumentMember
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document
from features.resolution.repositories.support import embed, unit_vector
from features.resolution.services.support import POLICY

URL = "/api/v1/documents"
IDENTITY = "identity-and-documents"


def _membership(session: Session) -> dict[uuid.UUID, uuid.UUID]:
    """Return the document of every candidate that has one, as the database holds it."""
    return {row.candidate_id: row.document_id for row in session.scalars(select(DocumentMember))}


def _group_code(session: Session, document: Document) -> str | None:
    """Return the code of the group of ``document``, or None when it has no group."""
    return session.scalar(
        select(DocumentGroup.code)
        .join(Document, Document.group_id == DocumentGroup.id)
        .where(Document.id == document.id)
    )


def test_cards_and_filter_expose_the_group(client: TestClient[Litestar], db_session: Session, scene: Scene) -> None:
    """Valid input: each card carries its group, and ``filter[document_group]`` keeps only the documents of that group."""
    group = DocumentGroup(code="ausweise", label_i18n={"de": "Ausweise"})
    db_session.add(group)
    db_session.flush()
    grouped = resolved_document(
        db_session, scene, "grouped", [scene.scored("grouped-candidate", categories={IDENTITY: 0.8})]
    )
    grouped.group_id = group.id
    resolved_document(db_session, scene, "plain", [scene.scored("plain-candidate", categories={IDENTITY: 0.7})])
    db_session.flush()

    response = client.get(URL, params={"filter[document_group]": "ausweise"})

    assert response.status_code == 200
    cards = response.json()["items"]
    assert [card["slug"] for card in cards] == ["grouped"]
    assert cards[0]["group"] == {"code": "ausweise", "label": "Ausweise", "text_locale": "de"}


def test_grouping_never_changes_membership(client: TestClient[Litestar], db_session: Session, scene: Scene) -> None:
    """Invalid input: the group pass keeps every membership and the list total, and the group filter then returns
    exactly the twins, not the stranger."""
    twin_a = scene.scored("twin-a-candidate", categories={IDENTITY: 0.8})
    twin_b = scene.scored("twin-b-candidate", categories={IDENTITY: 0.8})
    stranger = scene.scored("stranger-candidate", categories={IDENTITY: 0.8})
    embed(db_session, twin_a, unit_vector(1.0))
    embed(db_session, twin_b, unit_vector(1.0))
    embed(db_session, stranger, unit_vector(0.0))
    twin_a_doc = resolved_document(db_session, scene, "twin-a", [twin_a])
    resolved_document(db_session, scene, "twin-b", [twin_b])
    resolved_document(db_session, scene, "stranger", [stranger])
    membership_before = _membership(db_session)
    total_before = client.get(URL).json()["total"]

    GroupPass(POLICY, threshold=0.5).run(db_session)

    assert _membership(db_session) == membership_before
    assert client.get(URL).json()["total"] == total_before == 3
    code = _group_code(db_session, twin_a_doc)
    assert code is not None
    filtered = client.get(URL, params={"filter[document_group]": code})
    assert filtered.status_code == 200
    assert sorted(card["slug"] for card in filtered.json()["items"]) == ["twin-a", "twin-b"]
