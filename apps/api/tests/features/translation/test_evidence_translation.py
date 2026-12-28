"""Evidence text in the request locale: a source or neighbour shows its stored translation, or German with ``de`` (L4, D-8)."""

from __future__ import annotations

from collections.abc import Iterator
from uuid import UUID

import pytest
from app.features.translation.domain.source_hash import evidence_key
from app.main import create_app
from app.models.discovery import CatalogueService, DiscoveryDocumentCandidate
from app.models.translation import EvidenceTranslation
from app.shared.object_store import InMemoryObjectStore
from litestar import Litestar
from litestar.testing import TestClient
from scripts.seed_taxonomy import seed_canonical_taxonomy
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from search_support import search_store
from translation_support import stored_row, unit_hash

URL = "/api/v1/candidates"
GERMAN_TITLE = "Kindergeldantrag"
GERMAN_PROCEDURE = "Antrag"
ENGLISH_PROCEDURE = "Application"
GERMAN_EXCERPT = "Bitte Ausweis mitbringen"
ENGLISH_EXCERPT = "Please bring your ID"
GERMAN_CONDITION = "Nur mit Nachweis"
ENGLISH_CONDITION = "Only with proof"
GERMAN_NEEDED_TITLE = "Personalausweis"
ENGLISH_NEEDED_TITLE = "Identity card"
ENGLISH_NEEDED_DESCRIPTION = "Please bring your ID"


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    """A client with no auth patches and no token: the candidate routes under test are public."""
    seed_canonical_taxonomy(db_session)
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def bundle_store(monkeypatch: pytest.MonkeyPatch) -> InMemoryObjectStore:
    """Serve the shared search store to the candidate routes; the scene writes its bundles there."""
    store = search_store()
    monkeypatch.setattr("app.features.discovery.dependencies.get_object_store", lambda *_args, **_kwargs: store)
    return store


@pytest.fixture
def scene(db_session: Session, bundle_store: InMemoryObjectStore) -> Scene:
    """The rows of one test, in one jurisdiction, with their bundles in ``bundle_store``."""
    return Scene(db_session, bundle_store)


def _english_procedure(scene: Scene, german: str, english: str) -> CatalogueService:
    """Return a procedure whose catalogue title has a German and an English value."""
    procedure = scene.procedure(german)
    procedure.title_i18n = {"de": german, "en": english}
    return procedure


def _store(session: Session, german: str, translated: str) -> None:
    """Store the English translation of the German evidence text ``german``."""
    session.add(EvidenceTranslation(text_sha256=evidence_key(german), locale="en", text=translated))
    session.flush()


def _detail(client: TestClient[Litestar], candidate_id: UUID, locale: str) -> dict[str, object]:
    """Return the public detail of a candidate for a reader of ``locale``, as the API serves it."""
    response = client.get(f"{URL}/{candidate_id}", params={"locale": locale})
    assert response.status_code == 200
    body: dict[str, object] = response.json()
    return body


def _ingress(client: TestClient[Litestar], candidate_id: UUID, locale: str) -> list[dict[str, object]]:
    """Return the ingress neighbours of the candidate ``candidate_id``, for a reader of ``locale``."""
    ingress = _detail(client, candidate_id, locale)["ingress"]
    assert isinstance(ingress, list)
    return [neighbour for neighbour in ingress if isinstance(neighbour, dict)]


def _first_source(client: TestClient[Litestar], candidate_id: UUID, locale: str) -> dict[str, object]:
    """Return the one source of the candidate ``candidate_id``, for a reader of ``locale``."""
    sources = _detail(client, candidate_id, locale)["sources"]
    assert isinstance(sources, list)
    [source] = sources
    assert isinstance(source, dict)
    return source


def _english_neighbour_row(session: Session, needed: DiscoveryDocumentCandidate) -> None:
    """Give the candidate ``needed`` a complete English card pair, so the neighbour is served in English when its evidence is."""
    row = stored_row(session, needed, "en", unit_hash(session, needed))
    row.title, row.description = ENGLISH_NEEDED_TITLE, ENGLISH_NEEDED_DESCRIPTION
    session.flush()


def test_source_excerpt_is_served_in_the_request_locale(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """An English reader gets the stored English excerpt and procedure title, and ``en`` names the language."""
    candidate = scene.candidate("kindergeld", title={"de": GERMAN_TITLE})
    scene.mention(candidate, _english_procedure(scene, GERMAN_PROCEDURE, ENGLISH_PROCEDURE), excerpt=GERMAN_EXCERPT)
    _store(db_session, GERMAN_EXCERPT, ENGLISH_EXCERPT)

    source = _first_source(client, candidate.id, "en")

    assert (source["excerpt"], source["procedure_title"], source["text_locale"]) == (
        ENGLISH_EXCERPT,
        ENGLISH_PROCEDURE,
        "en",
    )


def test_untranslated_excerpt_falls_back_to_german_with_text_locale_de(
    client: TestClient[Litestar], scene: Scene
) -> None:
    """An English reader of a source whose excerpt has no translation gets German for both, and ``de`` names the language."""
    candidate = scene.candidate("kindergeld", title={"de": GERMAN_TITLE})
    scene.mention(candidate, _english_procedure(scene, GERMAN_PROCEDURE, ENGLISH_PROCEDURE), excerpt=GERMAN_EXCERPT)

    source = _first_source(client, candidate.id, "en")

    assert (source["excerpt"], source["procedure_title"], source["text_locale"]) == (
        GERMAN_EXCERPT,
        GERMAN_PROCEDURE,
        "de",
    )


def test_neighbour_excerpt_and_condition_are_served_in_the_request_locale(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """An English neighbour whose edge excerpt and condition are translated shows them in English, and ``en`` names the language."""
    needs = scene.candidate("needs")
    needed = scene.candidate("personalausweis", title={"de": GERMAN_NEEDED_TITLE})
    scene.mention(needed, scene.procedure("Ausweis"), excerpt=GERMAN_EXCERPT)
    scene.edge(
        needs,
        needed,
        _english_procedure(scene, "Ausweis", "Identity document"),
        condition=GERMAN_CONDITION,
        excerpt=GERMAN_EXCERPT,
    )
    _english_neighbour_row(db_session, needed)
    _store(db_session, GERMAN_EXCERPT, ENGLISH_EXCERPT)
    _store(db_session, GERMAN_CONDITION, ENGLISH_CONDITION)

    [neighbour] = _ingress(client, needs.id, "en")

    assert (neighbour["excerpt"], neighbour["condition"], neighbour["text_locale"]) == (
        ENGLISH_EXCERPT,
        ENGLISH_CONDITION,
        "en",
    )


def test_neighbour_with_an_untranslated_condition_falls_back_to_german(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """An English neighbour whose condition has no translation shows German for its evidence and title, and ``de`` names the language."""
    needs = scene.candidate("needs")
    needed = scene.candidate("personalausweis", title={"de": GERMAN_NEEDED_TITLE})
    scene.mention(needed, scene.procedure("Ausweis"), excerpt=GERMAN_EXCERPT)
    scene.edge(
        needs,
        needed,
        _english_procedure(scene, "Ausweis", "Identity document"),
        condition=GERMAN_CONDITION,
        excerpt=GERMAN_EXCERPT,
    )
    _english_neighbour_row(db_session, needed)
    _store(db_session, GERMAN_EXCERPT, ENGLISH_EXCERPT)

    [neighbour] = _ingress(client, needs.id, "en")

    assert (neighbour["excerpt"], neighbour["condition"], neighbour["title"], neighbour["text_locale"]) == (
        GERMAN_EXCERPT,
        GERMAN_CONDITION,
        GERMAN_NEEDED_TITLE,
        "de",
    )


def test_a_blank_excerpt_is_served_as_stored_in_an_english_response(client: TestClient[Litestar], scene: Scene) -> None:
    """A blank excerpt has no translation to find, so an English reader still gets the source, with the blank excerpt as stored."""
    candidate = scene.candidate("kindergeld", title={"de": GERMAN_TITLE})
    scene.mention(candidate, _english_procedure(scene, GERMAN_PROCEDURE, ENGLISH_PROCEDURE), excerpt="")

    source = _first_source(client, candidate.id, "en")

    assert (source["excerpt"], source["procedure_title"], source["text_locale"]) == ("", ENGLISH_PROCEDURE, "en")
