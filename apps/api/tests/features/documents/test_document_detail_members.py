"""The document detail lists its members as cards, its sources once per procedure and its representative's captures."""

from __future__ import annotations

from app.models.discovery import DiscoveryArtifactKind
from app.models.resolution import AssignmentMethod
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import assign, resolved_document

DOCUMENTS = "/api/v1/documents"
MEMBER_CARD_FIELDS = {
    "id",
    "key",
    "title",
    "description",
    "text_locale",
    "categories",
    "flags",
    "rating",
    "method",
    "confidence",
}
MEMBER_CAP = 50


def test_document_detail_lists_each_member_as_a_card(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """Each member is a card with its candidate's fields, its assignment method and confidence, the strongest first."""
    strong = scene.candidate("strong-candidate", title={"de": "Ausweis"})
    absorbed = scene.candidate("absorbed-candidate")
    document = resolved_document(db_session, scene, "identity-card")
    assign(db_session, document, strong, confidence=0.9, method=AssignmentMethod.SCORE)
    assign(db_session, document, absorbed, confidence=0.55, method=AssignmentMethod.ALIAS)
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{document.id}").json()

    assert [(item["id"], item["key"], item["method"], item["confidence"]) for item in body["members"]] == [
        (str(strong.id), "strong-candidate", "score", 0.9),
        (str(absorbed.id), "absorbed-candidate", "alias", 0.55),
    ]
    assert body["members"][0]["title"] == "Ausweis"
    assert all(set(item) == MEMBER_CARD_FIELDS for item in body["members"])


def test_members_are_capped_and_flagged_truncated(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A document with 51 members returns 50 member cards and says that the list is truncated."""
    members = [scene.candidate(f"member-{index:02d}") for index in range(MEMBER_CAP + 1)]
    document = resolved_document(db_session, scene, "crowded", members)
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{document.id}").json()

    assert len(body["members"]) == MEMBER_CAP
    assert body["members_truncated"] is True


def test_sources_are_deduplicated_per_procedure(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """Two members that cite one procedure give one source for it; a third member's other procedure adds one more."""
    shared = scene.procedure("Personalausweis beantragen")
    other = scene.procedure("Passfoto einreichen")
    first = scene.candidate("passport-form")
    second = scene.candidate("passport-photo")
    third = scene.candidate("passport-fee")
    scene.mention(first, shared, excerpt="Antragsformular")
    scene.mention(second, shared, excerpt="Passfoto")
    scene.mention(third, other, excerpt="Gebühr")
    document = resolved_document(db_session, scene, "passport", [first, second, third])
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{document.id}").json()

    assert sorted(source["procedure_title"] for source in body["sources"]) == [
        "Passfoto einreichen",
        "Personalausweis beantragen",
    ]


def test_member_without_capture_gives_empty_captures(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A representative with no screenshot gives an empty capture list and no error."""
    member = scene.candidate("bare-candidate")
    scene.mention(member, scene.procedure())
    document = resolved_document(db_session, scene, "bare", [member])
    document.representative_candidate_id = member.id
    db_session.flush()

    response = client.get(f"{DOCUMENTS}/{document.id}")

    assert response.status_code == 200
    assert response.json()["screenshots"] == []


def test_captures_are_the_representatives_history_newest_first(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """The captures are the representative's screenshots, newest first, each on the candidate capture route."""
    member = scene.candidate("captured-candidate")
    procedure = scene.procedure()
    scene.mention(member, procedure)
    older = scene.artifact(procedure, DiscoveryArtifactKind.SCREENSHOT, days_old=2)
    newer = scene.artifact(procedure, DiscoveryArtifactKind.SCREENSHOT, days_old=1)
    document = resolved_document(db_session, scene, "captured", [member])
    document.representative_candidate_id = member.id
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{document.id}").json()

    assert [shot["url"] for shot in body["screenshots"]] == [
        f"/api/v1/candidates/{member.id}/screenshots/{newer.id}",
        f"/api/v1/candidates/{member.id}/screenshots/{older.id}",
    ]
