"""Item page translations: an English page holds the stored translation beside each German evidence line (D4a, step 4)."""

from __future__ import annotations

from app.features.translation.domain.source_hash import evidence_key
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction
from app.models.translation import EvidenceTranslation
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from features.items.support import assign_key, entry, item, link, service

DOCUMENTS = "/api/v1/documents"
EVIDENCE_TEXT = "Geburtsurkunde vorlegen"
TRANSLATED = "Present the birth certificate"
FEDERAL_PORTAL = "https://www.bund.example/ausweis"
KEY = "99115005104000"


def _item_with_one_need(session: Session, country: Jurisdiction) -> Document:
    """Return a registry item whose service lists the German evidence ``EVIDENCE_TEXT`` as its need."""
    ausweis = item(session, country, "Personalausweis")
    birth = item(session, country, "Geburtsurkunde")
    assign_key(session, KEY, ausweis)
    federal = service(
        session,
        country,
        external_id=f"pvog:leika:{KEY}",
        key=KEY,
        title="Personalausweis beantragen",
        portal_url=FEDERAL_PORTAL,
    )
    entry(session, federal, EVIDENCE_TEXT, position=0)
    link(session, EVIDENCE_TEXT, birth)
    return ausweis


def _store_translation(session: Session, text: str, translated: str, locale: str = "en") -> None:
    """Store the translation of the German ``text`` into ``locale``, as the completion does."""
    session.add(EvidenceTranslation(text_sha256=evidence_key(text), locale=locale, text=translated))
    session.flush()


def test_an_item_page_in_english_holds_translation_and_german_evidence(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
) -> None:
    """Happy path: the English page keeps the German evidence and its source link, and adds the stored translation."""
    ausweis = _item_with_one_need(db_session, country)
    _store_translation(db_session, EVIDENCE_TEXT, TRANSLATED)

    body = client.get(f"{DOCUMENTS}/{ausweis.id}", params={"locale": "en"}).json()

    evidence = body["item"]["needs"][0]["evidence"][0]
    assert evidence["text"] == EVIDENCE_TEXT
    assert evidence["source_url"] == FEDERAL_PORTAL
    assert evidence["translation"] == {"text": TRANSLATED, "condition": None, "service_title": None}


def test_an_item_page_without_stored_translations_stays_german(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
) -> None:
    """Negative path: an English page without a stored translation shows the German line and no translation."""
    ausweis = _item_with_one_need(db_session, country)

    body = client.get(f"{DOCUMENTS}/{ausweis.id}", params={"locale": "en"}).json()

    evidence = body["item"]["needs"][0]["evidence"][0]
    assert evidence["text"] == EVIDENCE_TEXT
    assert evidence["translation"] is None


def test_the_used_for_route_holds_the_translations_of_its_lines(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
) -> None:
    """Happy path: a used-for line of the English route holds the stored translation of its German evidence."""
    target = item(db_session, country, "Geburtsurkunde")
    user = item(db_session, country, "Personalausweis")
    assign_key(db_session, KEY, user)
    using = service(db_session, country, external_id=f"pvog:leika:{KEY}", key=KEY, title="Personalausweis beantragen")
    entry(db_session, using, EVIDENCE_TEXT, position=0)
    link(db_session, EVIDENCE_TEXT, target)
    _store_translation(db_session, EVIDENCE_TEXT, TRANSLATED)

    rest = client.get(f"{DOCUMENTS}/{target.id}/used-for", params={"locale": "en"}).json()

    assert rest["lines"][0]["title"] == "Personalausweis"
    assert rest["lines"][0]["evidence"][0]["text"] == EVIDENCE_TEXT
    assert rest["lines"][0]["evidence"][0]["translation"]["text"] == TRANSLATED
