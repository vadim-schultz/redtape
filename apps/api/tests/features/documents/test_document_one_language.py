"""One language per response: a neighbour, and a document card with its detail, serve English only when every translated text has English."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from app.features.documents.services.promotion import store_description_texts, store_notes_texts
from app.models.discovery import CatalogueService, DiscoveryDocumentCandidate
from app.models.document import Document, DocumentRequirement
from app.models.resolution import DocumentGroup
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document
from search_support import search_store
from translation_support import stored_row, unit_hash

DOCUMENTS = "/api/v1/documents"
SENTENCE_EXCERPT = "Bitte bringen Sie Ihren Personalausweis und eine Geburtsurkunde mit."
PASSPORT_EXCERPT = "Der Reisepass gilt zehn Jahre und wird bei der Behörde gegen eine Gebühr ausgestellt."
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
    store_description_texts(search_store(), far_document, {"de": "Beschreibung", "en": "Description"})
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
    store_description_texts(search_store(), far_document, {"de": "Beschreibung", "en": "Description"})
    db_session.flush()

    detail = client.get(f"{DOCUMENTS}/{own_document.id}", headers={"Accept-Language": "en"}).json()

    [ingress] = detail["ingress"]
    assert (ingress["title"], ingress["description"], ingress["procedure_title"]) == (
        "Fernes Verfahren",
        "Beschreibung",
        "Fernleistung",
    )
    assert ingress["text_locale"] == "de"


def _store_english(session: Session, candidate: DiscoveryDocumentCandidate, title: str = ENGLISH_TITLE) -> None:
    """Add the English index row of ``candidate`` with ``title`` and the English description."""
    row = stored_row(session, candidate, "en", unit_hash(session, candidate))
    row.title, row.description = title, ENGLISH_DESCRIPTION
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
    requirement = DocumentRequirement(
        parent_document_id=parent.id,
        required_document_id=required.id,
        jurisdiction_id=scene.jurisdiction.id,
    )
    session.add(requirement)
    session.flush()
    store_notes_texts(search_store(), requirement, notes)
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
    """A document with one requirement note that has no English value serves German on its detail, with the note in German."""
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

    assert (detail["text_locale"], detail["group"]) == (
        "en",
        {"code": "ausweise", "label": "Identity documents", "text_locale": "en"},
    )


def test_group_label_is_german_in_a_german_response(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A detail whose own title has no English value is German, so its group label is German although the request asks for English."""
    group = _group(db_session, {"de": "Ausweise", "en": "Identity documents"})
    document = _member_document(db_session, scene, title={"de": "Personalausweis"}, group=group)

    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()

    assert (detail["text_locale"], detail["group"]) == (
        "de",
        {"code": "ausweise", "label": "Ausweise", "text_locale": "de"},
    )


def _memberless_document(
    session: Session, scene: Scene, *, title: dict[str, str], description: dict[str, str]
) -> Document:
    """Return a document with no member, so its card shows its own title and description."""
    document = resolved_document(session, scene, "suchtitel")
    document.title_i18n = title
    store_description_texts(search_store(), document, description)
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


def _list_card(client: TestClient[Litestar], document: Document) -> dict[str, object]:
    """Return the card of ``document`` in the English list, found by its id."""
    items = client.get(DOCUMENTS, headers={"Accept-Language": "en"}).json()["items"]
    return next(item for item in items if item["id"] == str(document.id))


def _mentioned_candidate(scene: Scene, procedure: CatalogueService, key: str, title: str) -> DiscoveryDocumentCandidate:
    """Return a candidate with a German title and one mention of ``procedure``, so its card has a German excerpt."""
    candidate = scene.candidate(key, title={"de": title})
    scene.mention(candidate, procedure, excerpt=SENTENCE_EXCERPT)
    return candidate


def test_list_card_serves_german_group_label_when_one_text_lacks_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A group label with no English value makes the list card German, as its detail is, not its English title."""
    group = _group(db_session, {"de": "Ausweise"})
    document = _member_document(db_session, scene, title={"de": "Personalausweis", "en": ENGLISH_TITLE}, group=group)

    card = _list_card(client, document)
    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()

    assert (
        (card["title"], card["description"])
        == (detail["title"], detail["description"])
        == (
            "Personalausweis",
            SENTENCE_EXCERPT,
        )
    )
    assert card["group"]["label"] == "Ausweise"


def test_list_card_serves_english_when_every_text_is_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A list card whose title, group label and requirement note all have English values serves English."""
    group = _group(db_session, {"de": "Ausweise", "en": "Identity documents"})
    document = _member_document(db_session, scene, title={"de": "Personalausweis", "en": ENGLISH_TITLE}, group=group)
    _requirement_note(db_session, scene, document, {"de": "Pass mitbringen", "en": "Bring a passport"})

    card = _list_card(client, document)

    assert card["group"]["label"] == "Identity documents"
    assert (card["title"], card["text_locale"]) == (ENGLISH_TITLE, "en")


def test_list_group_label_agrees_with_the_detail_when_the_summary_is_composed(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A two-source document composes its summary from German excerpts, so its card is German; its list group label agrees."""
    group = _group(db_session, {"de": "Ausweise", "en": "Identity documents"})
    first = _mentioned_candidate(scene, scene.procedure("Ausweis beantragen"), "personalausweis", "Personalausweis")
    second = scene.candidate("reisepass", title={"de": "Reisepass"})
    scene.mention(second, scene.procedure("Reisepass beantragen"), excerpt=PASSPORT_EXCERPT)
    _store_english(db_session, first)
    _store_english(db_session, second, title="Passport")
    document = resolved_document(db_session, scene, "ausweise", [first, second])
    document.representative_candidate_id = first.id
    document.title_i18n = {"de": "Personalausweis", "en": ENGLISH_TITLE}
    document.group_id = group.id
    db_session.flush()

    card = _list_card(client, document)
    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()

    assert card["group"] == detail["group"]
    assert card["group"]["text_locale"] == card["text_locale"] == detail["text_locale"]


def test_list_group_label_stays_english_for_a_single_source_document(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A single-source document keeps its English text, so its list group label is English, as its detail's is (anchor)."""
    group = _group(db_session, {"de": "Ausweise", "en": "Identity documents"})
    document = _member_document(db_session, scene, title={"de": "Personalausweis", "en": ENGLISH_TITLE}, group=group)

    card = _list_card(client, document)
    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()

    assert card["group"] == detail["group"] == {"code": "ausweise", "label": "Identity documents", "text_locale": "en"}


def test_detail_serves_german_throughout_when_a_member_lacks_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A detail with two members, one without an English title, serves German: its own text and both member titles."""
    procedure = scene.procedure("Ausweis beantragen")
    english = _mentioned_candidate(scene, procedure, "personalausweis", "Personalausweis")
    other = _mentioned_candidate(scene, procedure, "reisepass", "Reisepass")
    _store_english(db_session, english, title="Identity card")
    document = resolved_document(db_session, scene, "ausweise", [english, other])
    document.representative_candidate_id = english.id
    document.title_i18n = {"de": "Personalausweis", "en": ENGLISH_TITLE}
    db_session.flush()

    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()

    assert (detail["text_locale"], detail["title"]) == ("de", "Personalausweis")
    assert sorted(member["title"] for member in detail["members"]) == ["Personalausweis", "Reisepass"]


def test_detail_serves_english_when_every_member_has_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A detail whose members all have English titles serves English: its member titles are English too."""
    procedure = scene.procedure("Ausweis beantragen")
    first = _mentioned_candidate(scene, procedure, "personalausweis", "Personalausweis")
    second = _mentioned_candidate(scene, procedure, "reisepass", "Reisepass")
    _store_english(db_session, first, title="Identity card")
    _store_english(db_session, second, title="Passport")
    document = resolved_document(db_session, scene, "ausweise", [first, second])
    document.representative_candidate_id = first.id
    document.title_i18n = {"de": "Personalausweis", "en": ENGLISH_TITLE}
    db_session.flush()

    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()

    assert sorted(member["title"] for member in detail["members"]) == ["Identity card", "Passport"]
    assert (detail["text_locale"], detail["title"]) == ("en", ENGLISH_TITLE)


@contextmanager
def _statements(session: Session) -> Iterator[list[str]]:
    """Collect the SQL statements that run on the session's connection while the block runs."""
    statements: list[str] = []
    connection = session.connection()

    def _record(*args: object) -> None:
        statements.append(str(args[2]))

    event.listen(connection, "before_cursor_execute", _record)
    try:
        yield statements
    finally:
        event.remove(connection, "before_cursor_execute", _record)


def test_member_translations_are_read_in_one_statement_per_detail(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A detail reads the translations of its members in one statement, however many members it has (partner added at implementation)."""
    procedure = scene.procedure("Ausweis beantragen")
    members = [_mentioned_candidate(scene, procedure, f"member-{number}", f"Mitglied {number}") for number in range(3)]
    document = resolved_document(db_session, scene, "sammelverfahren", members)
    db_session.flush()

    with _statements(db_session) as statements:
        response = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"})

    member_reads = [sql for sql in statements if "document_member" in sql and "candidate_translation" in sql]
    assert response.status_code == 200
    assert len(member_reads) == 1


def test_members_endpoint_serves_english_titles_when_every_member_has_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """The members of a document, all with English titles, are listed in English."""
    procedure = scene.procedure("Ausweis beantragen")
    first = _mentioned_candidate(scene, procedure, "personalausweis", "Personalausweis")
    second = _mentioned_candidate(scene, procedure, "reisepass", "Reisepass")
    _store_english(db_session, first, title="Identity card")
    _store_english(db_session, second, title="Passport")
    document = resolved_document(db_session, scene, "ausweise", [first, second])
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{document.id}/members", headers={"Accept-Language": "en"}).json()

    assert sorted(item["title"] for item in body["items"]) == ["Identity card", "Passport"]


def test_members_endpoint_serves_german_titles_when_one_member_lacks_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """When one member has no English title, every member is listed in German, the English one included."""
    procedure = scene.procedure("Ausweis beantragen")
    first = _mentioned_candidate(scene, procedure, "personalausweis", "Personalausweis")
    second = _mentioned_candidate(scene, procedure, "reisepass", "Reisepass")
    _store_english(db_session, first, title="Identity card")
    document = resolved_document(db_session, scene, "ausweise", [first, second])
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{document.id}/members", headers={"Accept-Language": "en"}).json()

    assert sorted(item["title"] for item in body["items"]) == ["Personalausweis", "Reisepass"]


def test_member_cards_and_rows_carry_english_when_every_member_has_english(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """An English response labels each member card and member row "en", the locale of its title (happy path)."""
    procedure = scene.procedure("Ausweis beantragen")
    first = _mentioned_candidate(scene, procedure, "personalausweis", "Personalausweis")
    second = _mentioned_candidate(scene, procedure, "reisepass", "Reisepass")
    _store_english(db_session, first, title="Identity card")
    _store_english(db_session, second, title="Passport")
    document = resolved_document(db_session, scene, "ausweise", [first, second])
    document.representative_candidate_id = first.id
    document.title_i18n = {"de": "Personalausweis", "en": ENGLISH_TITLE}
    db_session.flush()

    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()
    rows = client.get(f"{DOCUMENTS}/{document.id}/members", headers={"Accept-Language": "en"}).json()["items"]

    assert (detail["text_locale"], {member["text_locale"] for member in detail["members"]}) == ("en", {"en"})
    assert {row["text_locale"] for row in rows} == {"en"}


def test_member_cards_and_rows_carry_german_when_the_response_is_german(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A German response labels each member card and member row "de", the locale of its German title (happy path)."""
    procedure = scene.procedure("Ausweis beantragen")
    first = _mentioned_candidate(scene, procedure, "personalausweis", "Personalausweis")
    second = _mentioned_candidate(scene, procedure, "reisepass", "Reisepass")
    document = resolved_document(db_session, scene, "ausweise", [first, second])
    document.representative_candidate_id = first.id
    document.title_i18n = {"de": "Personalausweis", "en": ENGLISH_TITLE}
    db_session.flush()

    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()
    rows = client.get(f"{DOCUMENTS}/{document.id}/members", headers={"Accept-Language": "en"}).json()["items"]

    assert (detail["text_locale"], {member["text_locale"] for member in detail["members"]}) == ("de", {"de"})
    assert {row["text_locale"] for row in rows} == {"de"}


def test_member_without_english_is_labelled_german_in_a_german_response(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """In a German response a member with no English title is labelled "de", never "en" (negative path).

    The other member has an English title, but the response is German, so its title is German and labelled "de" too.
    """
    procedure = scene.procedure("Ausweis beantragen")
    first = _mentioned_candidate(scene, procedure, "personalausweis", "Personalausweis")
    second = _mentioned_candidate(scene, procedure, "reisepass", "Reisepass")
    _store_english(db_session, first, title="Identity card")
    document = resolved_document(db_session, scene, "ausweise", [first, second])
    document.representative_candidate_id = first.id
    document.title_i18n = {"de": "Personalausweis", "en": ENGLISH_TITLE}
    db_session.flush()

    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()
    rows = client.get(f"{DOCUMENTS}/{document.id}/members", headers={"Accept-Language": "en"}).json()["items"]

    expected = {"Personalausweis": "de", "Reisepass": "de"}
    assert {member["title"]: member["text_locale"] for member in detail["members"]} == expected
    assert {row["title"]: row["text_locale"] for row in rows} == expected


def test_group_label_and_requirement_notes_carry_text_locale(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """An English response names the language of its group label and of its requirement note (I3)."""
    group = _group(db_session, {"de": "Ausweise", "en": "Identity documents"})
    document = _member_document(db_session, scene, title={"de": "Personalausweis", "en": ENGLISH_TITLE}, group=group)
    _requirement_note(db_session, scene, document, {"de": "Pass mitbringen", "en": "Bring a passport"})

    detail = client.get(f"{DOCUMENTS}/{document.id}", headers={"Accept-Language": "en"}).json()
    card = _list_card(client, document)

    assert (detail["group"]["text_locale"], card["group"]["text_locale"]) == ("en", "en")
    assert [requirement["text_locale"] for requirement in detail["requirements"]] == ["en"]


def test_document_without_group_has_no_group_text_locale(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A document without a group serves no group and so no group text_locale; the grouped document names its locale (anchor)."""
    group = _group(db_session, {"de": "Ausweise", "en": "Identity documents"})
    grouped = _member_document(db_session, scene, title={"de": "Personalausweis", "en": ENGLISH_TITLE}, group=group)
    ungrouped = resolved_document(db_session, scene, "passport", [scene.candidate("passport-form")])
    db_session.flush()

    grouped_detail = client.get(f"{DOCUMENTS}/{grouped.id}", headers={"Accept-Language": "en"}).json()
    ungrouped_detail = client.get(f"{DOCUMENTS}/{ungrouped.id}", headers={"Accept-Language": "en"}).json()

    assert grouped_detail["group"]["text_locale"] == "en"
    assert ungrouped_detail["group"] is None
