"""Item names: a registry item with only a name shows its translated name in the response language (D4a, step 2)."""

from __future__ import annotations

from app.models.jurisdiction import Jurisdiction
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from features.items.support import item

DOCUMENTS = "/api/v1/documents"
NAME = "Geburtsurkunde"


def test_an_item_without_a_description_shows_its_translated_name(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
) -> None:
    """Happy path: a name-only item with a stored English name answers in English, with that name."""
    owner = item(db_session, country, NAME)
    owner.title_i18n = {"de": NAME, "en": "Birth certificate"}
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{owner.id}", params={"locale": "en"}).json()

    assert body["title"] == "Birth certificate"
    assert body["text_locale"] == "en"


def test_an_item_without_a_translated_name_stays_german(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
) -> None:
    """Negative path: a name-only item without an English name answers in German, with the German name."""
    owner = item(db_session, country, NAME)

    body = client.get(f"{DOCUMENTS}/{owner.id}", params={"locale": "en"}).json()

    assert body["title"] == NAME
    assert body["text_locale"] == "de"
