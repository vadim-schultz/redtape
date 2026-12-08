"""The document detail lifts the candidate edges to the documents at their ends, as ingress and egress."""

from __future__ import annotations

from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document

DOCUMENTS = "/api/v1/documents"


def test_detail_lifts_ingress_and_egress_to_documents_and_merges_duplicates(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """Two edges from one document to the same document are one ingress entry, with the oldest edge's excerpt.

    The passport needs the birth certificate by two candidate edges, so the birth certificate appears once in
    ingress. The residence proof needs the passport, so it is one egress entry.
    """
    passport_form = scene.candidate("passport-form")
    passport_photo = scene.candidate("passport-photo")
    birth = scene.candidate("birth-certificate")
    residence = scene.candidate("residence-proof")
    passport = resolved_document(db_session, scene, "passport", [passport_form, passport_photo])
    birth_document = resolved_document(db_session, scene, "birth-certificate", [birth])
    residence_document = resolved_document(db_session, scene, "residence-proof", [residence])
    scene.edge(passport_form, birth, excerpt="Geburtsurkunde (alt)", days_old=5)
    scene.edge(passport_photo, birth, excerpt="Geburtsurkunde", days_old=1)
    scene.edge(passport_form, residence, excerpt="Meldebescheinigung", days_old=2)
    scene.edge(residence, passport_photo, excerpt="Reisepass", days_old=3)
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{passport.id}").json()

    assert sorted(item["id"] for item in body["ingress"]) == sorted(
        [str(birth_document.id), str(residence_document.id)]
    )
    assert [item["id"] for item in body["egress"]] == [str(residence_document.id)]
    birth_entry = next(item for item in body["ingress"] if item["id"] == str(birth_document.id))
    assert birth_entry["excerpt"] == "Geburtsurkunde (alt)"


def test_edge_between_two_members_of_one_document_is_not_a_self_requirement(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """An edge whose two ends are members of the same document lifts to no neighbour of that document."""
    first = scene.candidate("first-part")
    second = scene.candidate("second-part")
    passport = resolved_document(db_session, scene, "passport", [first, second])
    scene.edge(first, second, excerpt="Teil B")
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{passport.id}").json()

    assert body["ingress"] == []
    assert body["egress"] == []
