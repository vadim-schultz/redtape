"""A document neighbour serves one language: English only when its title, description and procedure title all have English."""

from __future__ import annotations

from app.models.discovery import CatalogueService, DiscoveryDocumentCandidate
from app.models.document import Document
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document

DOCUMENTS = "/api/v1/documents"


def _linked_documents(session: Session, scene: Scene, procedure: CatalogueService) -> tuple[Document, Document]:
    """Return the own and the far document, joined by an edge each way through ``procedure``."""
    own: DiscoveryDocumentCandidate = scene.candidate("own")
    far: DiscoveryDocumentCandidate = scene.candidate("far")
    own_document = resolved_document(session, scene, "own", [own])
    far_document = resolved_document(session, scene, "far", [far])
    scene.edge(own, far, procedure, days_old=1)
    scene.edge(far, own, procedure, days_old=1)
    session.flush()
    return own_document, far_document


def test_neighbour_serves_english_when_title_description_and_procedure_title_are_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A neighbour whose title, description and procedure title all have English values serves English."""
    procedure = scene.procedure("Fernleistung")
    procedure.title_i18n = {"de": "Fernleistung", "en": "Remote service"}
    own_document, far_document = _linked_documents(db_session, scene, procedure)
    far_document.title_i18n = {"de": "Fernes Verfahren", "en": "Far procedure"}
    far_document.description_i18n = {"de": "Beschreibung", "en": "Description"}
    db_session.flush()

    detail = client.get(f"{DOCUMENTS}/{own_document.id}", headers={"Accept-Language": "en"}).json()

    [ingress] = detail["ingress"]
    assert (ingress["title"], ingress["description"], ingress["procedure_title"]) == (
        "Far procedure",
        "Description",
        "Remote service",
    )
    assert ingress["text_locale"] == "en"


def test_neighbour_serves_german_for_all_three_when_any_text_lacks_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A neighbour whose procedure title has no English value serves German for its title, description and procedure title."""
    procedure = scene.procedure("Fernleistung")
    procedure.title_i18n = {"de": "Fernleistung"}
    own_document, far_document = _linked_documents(db_session, scene, procedure)
    far_document.title_i18n = {"de": "Fernes Verfahren", "en": "Far procedure"}
    far_document.description_i18n = {"de": "Beschreibung", "en": "Description"}
    db_session.flush()

    detail = client.get(f"{DOCUMENTS}/{own_document.id}", headers={"Accept-Language": "en"}).json()

    [ingress] = detail["ingress"]
    assert (ingress["title"], ingress["description"], ingress["procedure_title"]) == (
        "Fernes Verfahren",
        "Beschreibung",
        "Fernleistung",
    )
    assert ingress["text_locale"] == "de"
