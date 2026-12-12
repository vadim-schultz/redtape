"""One language per response: a neighbour, and a document card with its detail, serve English only when every translated text has English."""

from __future__ import annotations

from app.models.discovery import CatalogueService, DiscoveryDocumentCandidate
from app.models.document import Document, DocumentRequirement
from app.models.resolution import DocumentGroup
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document
from translation_support import stored_row, unit_hash

DOCUMENTS = "/api/v1/documents"
SENTENCE_EXCERPT = "Bitte bringen Sie Ihren Personalausweis und eine Geburtsurkunde mit."
ENGLISH_TITLE = "Identity card"
ENGLISH_DESCRIPTION = "Please bring your ID"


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


def _store_english(session: Session, candidate: DiscoveryDocumentCandidate) -> None:
    """Add the English index row of ``candidate`` with its English title and description."""
    row = stored_row(session, candidate, "en", unit_hash(session, candidate))
    row.title, row.description = ENGLISH_TITLE, ENGLISH_DESCRIPTION
    session.flush()


def _member_document(
    session: Session, scene: Scene, *, title: dict[str, str], group: DocumentGroup | None = None
) -> Document:
    """Return a document whose one member is its representative, with an English row and the given own title."""
    candidate = scene.candidate("personalausweis", title={"de": "Personalausweis"})
    scene.mention(candidate, scene.procedure("Ausweis beantragen"), excerpt=SENTENCE_EXCERPT)
    _store_english(session, candidate)
    document = resolved_document(session, scene, "personalausweis", [candidate])
    document.representative_candidate_id = candidate.id
    document.title_i18n = title
    document.group_id = None if group is None else group.id
    session.flush()
    return document


def _requirement_note(session: Session, scene: Scene, parent: Document, notes: dict[str, str]) -> None:
    """Make ``parent`` require a memberless document in the scene's jurisdiction, with ``notes`` on the edge."""
    required = resolved_document(session, scene, "fuehrungszeugnis")
    session.add(
        DocumentRequirement(
            parent_document_id=parent.id,
            required_document_id=required.id,
            jurisdiction_id=scene.jurisdiction.id,
            notes_i18n=notes,
        )
    )
    session.flush()


def _group(session: Session, label: dict[str, str]) -> DocumentGroup:
    """Add a document group with ``label`` and return it."""
    group = DocumentGroup(code="ausweise", label_i18n=label)
    session.add(group)
    session.flush()
    return group


def test_card_and_detail_serve_english_when_every_translated_text_is_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A document whose card, group label and requirement note all have English values serves English on card and detail."""
    group = _group(db_session, {"de": "Ausweise", "en": "Identity documents"})
    document = _member_document(db_session, scene, title={"de": "Personalausweis", "en": ENGLISH_TITLE}, group=group)
    _requirement_note(db_session, scene, document, {"de": "Pass mitbringen", "en": "Bring a passport"})

    card = client.get(DOCUMENTS, headers={"Accept-Language": "en"}).json()["items"][0]
    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()

    assert (card["text_locale"], detail["text_locale"]) == ("en", "en")
    assert (detail["title"], detail["description"]) == (ENGLISH_TITLE, ENGLISH_DESCRIPTION)
    assert [requirement["notes"] for requirement in detail["requirements"]] == ["Bring a passport"]


def test_card_and_detail_serve_german_when_one_detail_text_lacks_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A document with one requirement note that has no English value serves German on its detail, with the note in German.

    The list card cannot see requirement notes, so this test checks the detail only.
    """
    document = _member_document(db_session, scene, title={"de": "Personalausweis", "en": ENGLISH_TITLE})
    _requirement_note(db_session, scene, document, {"de": "Pass mitbringen"})

    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()

    assert detail["text_locale"] == "de"
    assert (detail["title"], detail["description"]) == ("Personalausweis", SENTENCE_EXCERPT)
    assert [requirement["notes"] for requirement in detail["requirements"]] == ["Pass mitbringen"]


def test_group_label_follows_the_response_language(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """An English detail shows the English group label, because its own texts are English too."""
    group = _group(db_session, {"de": "Ausweise", "en": "Identity documents"})
    document = _member_document(db_session, scene, title={"de": "Personalausweis", "en": ENGLISH_TITLE}, group=group)

    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()

    assert (detail["text_locale"], detail["group"]) == ("en", {"code": "ausweise", "label": "Identity documents"})


def test_group_label_is_german_in_a_german_response(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A detail whose own title has no English value is German, so its group label is German although the request asks for English."""
    group = _group(db_session, {"de": "Ausweise", "en": "Identity documents"})
    document = _member_document(db_session, scene, title={"de": "Personalausweis"}, group=group)

    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()

    assert (detail["text_locale"], detail["group"]) == ("de", {"code": "ausweise", "label": "Ausweise"})


def _memberless_document(
    session: Session, scene: Scene, *, title: dict[str, str], description: dict[str, str]
) -> Document:
    """Return a document with no member, so its card shows its own title and description."""
    document = resolved_document(session, scene, "suchtitel")
    document.title_i18n = title
    document.description_i18n = description
    session.flush()
    return document


def test_memberless_detail_serves_english_when_its_own_pair_and_note_are_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A memberless document whose own pair and requirement note all have English values serves English on its detail."""
    document = _memberless_document(
        db_session,
        scene,
        title={"de": "Suchtitel", "en": ENGLISH_TITLE},
        description={"de": SENTENCE_EXCERPT, "en": ENGLISH_DESCRIPTION},
    )
    _requirement_note(db_session, scene, document, {"de": "Pass mitbringen", "en": "Bring a passport"})

    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()

    assert (detail["text_locale"], detail["title"], detail["description"]) == (
        "en",
        ENGLISH_TITLE,
        ENGLISH_DESCRIPTION,
    )


def test_memberless_detail_serves_german_when_one_note_lacks_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A memberless document whose own pair is English, but whose requirement note has no English value, serves German."""
    document = _memberless_document(
        db_session,
        scene,
        title={"de": "Suchtitel", "en": ENGLISH_TITLE},
        description={"de": SENTENCE_EXCERPT, "en": ENGLISH_DESCRIPTION},
    )
    _requirement_note(db_session, scene, document, {"de": "Pass mitbringen"})

    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()

    assert (detail["text_locale"], detail["title"], detail["description"]) == (
        "de",
        "Suchtitel",
        SENTENCE_EXCERPT,
    )
