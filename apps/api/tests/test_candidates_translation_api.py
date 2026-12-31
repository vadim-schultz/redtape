"""The translation summary on candidate cards and details: availability and provenance.

The card's served text (title, description and ``text_locale``) is covered by the L2 tests in
``tests/features/translation/test_card_localized_text.py``.
"""

from __future__ import annotations

import pytest
from app.models.discovery import DiscoveryCandidateMention
from app.models.translation import CandidateTranslation, TranslationSource
from app.shared.object_store import InMemoryObjectStore, ObjectStoreUnavailableError
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from excerpt_bundle_support import remember_text, write_bundle
from translation_read_support import URL, StoreSlot, count_queries, translated

TURKISH = {"locale": "tr", "source": "mt", "stale": False}
TURKISH_TITLE = "Çocuk parası başvurusu"

PER_CARD_STATEMENTS = 2
"""Statements one card adds to a list page for its bundle read."""

PER_CARD_READS = 2
"""Object reads one translated card adds to a list page: its German bundle (the stale flag) and its translated object (D-46)."""

BASE_LIST_STATEMENTS = 8
"""Statements a list page issues whatever its size, measured on this module's fixtures."""


def _item(body: dict, key: str) -> dict:
    return next(item for item in body["items"] if item["key"] == key)


@pytest.fixture
def search_scene(db_session: Session, store_slot: StoreSlot) -> Scene:
    """The rows of one test; their bundles go to the store the routes read."""
    return Scene(db_session, store_slot.memory)


def test_a_turkish_reader_gets_the_translation_summary_on_list_and_detail(
    read_client: TestClient[Litestar], search_scene: Scene, store_slot: StoreSlot
) -> None:
    owner = translated(search_scene, store_slot, translated_title=TURKISH_TITLE)

    listed = _item(read_client.get(URL, params={"locale": "tr"}).json(), owner.key)
    detail = read_client.get(f"{URL}/{owner.id}", params={"locale": "tr"}).json()

    assert listed["translation"] == TURKISH
    assert detail["translation"] == TURKISH
    assert listed["title"] == TURKISH_TITLE
    assert listed["text_locale"] == "tr"
    assert detail["title"] == TURKISH_TITLE
    assert detail["text_locale"] == "tr"


def test_a_german_reader_gets_null_even_when_a_translation_is_stored(
    read_client: TestClient[Litestar], search_scene: Scene, store_slot: StoreSlot
) -> None:
    owner = translated(search_scene, store_slot)

    listed = _item(read_client.get(URL, params={"locale": "de"}).json(), owner.key)
    detail = read_client.get(f"{URL}/{owner.id}", params={"locale": "de"}).json()

    assert listed["translation"] is None
    assert detail["translation"] is None


def test_stale_is_true_after_the_german_description_changes(
    read_client: TestClient[Litestar], search_scene: Scene, store_slot: StoreSlot
) -> None:
    owner = translated(search_scene, store_slot)
    fresh = _item(read_client.get(URL, params={"locale": "tr"}).json(), owner.key)
    remember_text(search_scene.session.scalars(select(DiscoveryCandidateMention)).one().id, "Neuer Hinweis")
    search_scene.session.flush()
    write_bundle(store_slot.memory, search_scene.session, owner)

    changed = _item(read_client.get(URL, params={"locale": "tr"}).json(), owner.key)

    assert fresh["translation"]["stale"] is False
    assert changed["translation"] == {**TURKISH, "stale": True}


def test_stale_is_true_after_the_german_title_changes(
    read_client: TestClient[Litestar], search_scene: Scene, store_slot: StoreSlot
) -> None:
    owner = translated(search_scene, store_slot)
    owner.title_i18n = {"de": "Kindergeld beantragen"}
    search_scene.session.flush()

    detail = read_client.get(f"{URL}/{owner.id}", params={"locale": "tr"}).json()

    assert detail["translation"]["stale"] is True


def test_source_reflects_a_human_row(
    read_client: TestClient[Litestar], search_scene: Scene, store_slot: StoreSlot
) -> None:
    owner = translated(search_scene, store_slot)
    row = search_scene.session.scalars(select(CandidateTranslation)).one()
    row.source = TranslationSource.HUMAN
    search_scene.session.flush()

    detail = read_client.get(f"{URL}/{owner.id}", params={"locale": "tr"}).json()

    assert detail["translation"] == {**TURKISH, "source": "human"}


def test_no_translation_row_means_null_not_an_error(
    read_client: TestClient[Litestar], search_scene: Scene, store_slot: StoreSlot
) -> None:
    owner = search_scene.candidate("untranslated")

    listed = read_client.get(URL, params={"locale": "tr"})
    detail = read_client.get(f"{URL}/{owner.id}", params={"locale": "tr"})

    assert listed.status_code == detail.status_code == 200
    assert _item(listed.json(), owner.key)["translation"] is None
    assert detail.json()["translation"] is None
    assert store_slot.memory.reads == 0


def test_a_locale_without_a_stored_translation_never_falls_back_to_another_locale(
    read_client: TestClient[Litestar], search_scene: Scene, store_slot: StoreSlot
) -> None:
    owner = translated(search_scene, store_slot, locale="tr")

    english = read_client.get(f"{URL}/{owner.id}", params={"locale": "en"}).json()

    assert english["translation"] is None


def test_the_list_stays_within_its_statement_and_object_store_read_bound(
    read_client: TestClient[Litestar], search_scene: Scene, store_slot: StoreSlot, db_session: Session
) -> None:
    for index in range(10):
        translated(search_scene, store_slot, f"doc-{index:02d}", title=f"Antrag {index:02d}")

    reads_before = store_slot.memory.reads
    with count_queries(db_session) as small:
        small_page = read_client.get(URL, params={"locale": "tr", "limit": 2}).json()
    small_reads = store_slot.memory.reads - reads_before

    reads_before = store_slot.memory.reads
    with count_queries(db_session) as large:
        large_page = read_client.get(URL, params={"locale": "tr", "limit": 10}).json()
    large_reads = store_slot.memory.reads - reads_before

    assert (len(small_page["items"]), len(large_page["items"])) == (2, 10)
    assert all(item["translation"] == TURKISH for item in large_page["items"])
    assert len(small) <= BASE_LIST_STATEMENTS + PER_CARD_STATEMENTS * 2
    assert len(large) <= BASE_LIST_STATEMENTS + PER_CARD_STATEMENTS * 10
    assert small_reads <= PER_CARD_READS * 2
    assert large_reads <= PER_CARD_READS * 10


class RefusingStore(InMemoryObjectStore):
    """A store whose reads are refused, as an unavailable object store refuses them."""

    def get(self, key: str) -> bytes:
        raise ObjectStoreUnavailableError("object store unavailable")


def test_the_list_answers_200_with_empty_descriptions_when_the_store_refuses_reads(
    read_client: TestClient[Litestar], search_scene: Scene, store_slot: StoreSlot
) -> None:
    owner = search_scene.candidate("refused", title={"de": "Antrag"})
    search_scene.mention(owner, search_scene.procedure(), excerpt="Bitte Ausweis mitbringen")
    store_slot.store = RefusingStore()

    response = read_client.get(URL, params={"locale": "de"})

    assert response.status_code == 200
    assert _item(response.json(), owner.key)["description"] == ""
