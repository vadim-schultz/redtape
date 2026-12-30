"""A document neighbour carries the title of the procedure of its oldest candidate edge, in the requested locale."""

from __future__ import annotations

from uuid import uuid4

import pytest
from app.features.documents.services.promotion import store_description_texts
from app.models.discovery import DiscoveryEdgeBasis
from app.schema.document.neighbours import DocumentNeighbour
from litestar import Litestar
from litestar.testing import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document
from search_support import search_store

DOCUMENTS = "/api/v1/documents"


def test_ingress_and_egress_neighbours_carry_the_title_of_their_oldest_edges_procedure(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """Two edges from two procedures link one far document; its neighbour takes the older procedure's title."""
    own = scene.candidate("own")
    far = scene.candidate("far")
    own_document = resolved_document(db_session, scene, "own", [own])
    far_document = resolved_document(db_session, scene, "far", [far])
    far_document.title_i18n = {"de": "far", "en": "Far"}
    store_description_texts(search_store(), far_document, {"de": "", "en": "Far description"})
    older = scene.procedure("Aeltere Leistung")
    older.title_i18n = {"de": "Aeltere Leistung", "en": "Older service"}
    newer = scene.procedure("Neuere Leistung")
    newer.title_i18n = {"de": "Neuere Leistung", "en": "Newer service"}
    scene.edge(own, far, older, days_old=4)
    scene.edge(own, far, newer, days_old=1)
    scene.edge(far, own, older, days_old=4)
    scene.edge(far, own, newer, days_old=1)
    db_session.flush()

    english = client.get(f"{DOCUMENTS}/{own_document.id}", headers={"Accept-Language": "en"}).json()
    german = client.get(f"{DOCUMENTS}/{own_document.id}", headers={"Accept-Language": "de"}).json()

    [ingress] = english["ingress"]
    [egress] = english["egress"]
    assert (ingress["id"], ingress["procedure_title"]) == (str(far_document.id), "Older service")
    assert (egress["id"], egress["procedure_title"]) == (str(far_document.id), "Older service")
    [german_ingress] = german["ingress"]
    assert german_ingress["procedure_title"] == "Aeltere Leistung"


def test_neighbour_without_procedure_title_is_rejected() -> None:
    """A neighbour read model built without ``procedure_title`` fails validation; no empty title is supplied."""
    with pytest.raises(ValidationError):
        DocumentNeighbour(
            id=uuid4(),
            slug="far",
            title="Far",
            description="",
            condition=None,
            is_optional=False,
            excerpt="Beleg",
            basis=DiscoveryEdgeBasis.EXPLICIT,
        )
