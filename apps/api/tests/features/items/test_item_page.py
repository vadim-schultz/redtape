"""Item page of the document detail: source levels, page lines, source links and the used-for route (D3a, step 6)."""

from __future__ import annotations

import pytest
from app.features.items.domain.source_link import public_source_url
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin
from app.schema.items.level import ordered_levels, source_level_of
from app.schema.items.page import ItemLine
from litestar import Litestar
from litestar.testing import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from features.items.support import assign_key, entry, item, link, service

DOCUMENTS = "/api/v1/documents"
FEDERAL_PORTAL = "https://www.bund.example/ausweis"
FORM_URL = "https://formular.bund.example/antrag.pdf"


def test_source_level_of_a_district_is_its_state() -> None:
    """A district gives its state, a country gives DE, and the levels order DE first then the state codes."""
    assert source_level_of(JurisdictionKind.REGION, "09162") == "09"
    assert source_level_of(JurisdictionKind.COUNTRY, "DE") == "DE"
    assert ordered_levels(["09", "DE", "05", "09"]) == ["DE", "05", "09"]


def test_source_level_of_a_region_without_code_is_rejected() -> None:
    """A region row without a usable state code has no level, so the rule raises ValueError."""
    with pytest.raises(ValueError, match="no state code"):
        source_level_of(JurisdictionKind.REGION, None)


@pytest.mark.parametrize("url", ["https://www.example.de/antrag", "https://93.184.216.34/antrag"])
def test_a_public_portal_address_is_the_source_link(url: str) -> None:
    """A public http or https address with a host that has a dot is shown as the source link, unchanged."""
    assert public_source_url(url) == url


@pytest.mark.parametrize("url", ["http://portal/deeplink?x=1", "http://Nein", "http://127.0.0.1/x", None])
def test_a_placeholder_portal_url_is_not_shown_as_a_source_link(url: str | None) -> None:
    """A placeholder host, a host with no dot, a private address or no address gives no source link."""
    assert public_source_url(url) is None


def test_an_item_page_line_without_a_level_is_rejected() -> None:
    """A line must hold at least one level and each evidence one valid level; anything else is a ValidationError."""
    evidence = {"text": "Ein Lichtbild.", "level": "DE", "service_title": "Ausweis", "source_url": None}
    with pytest.raises(ValidationError):
        ItemLine(title="Lichtbild", entry_kind="requirement", levels=[], evidence=[evidence], service_count=1)
    with pytest.raises(ValidationError):
        ItemLine(
            title="Lichtbild",
            entry_kind="requirement",
            levels=["17"],
            evidence=[{**evidence, "level": "17"}],
            service_count=1,
        )


def test_item_page_lists_linked_entries_plain_entries_and_forms_as_needs(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
) -> None:
    """The needs list the linked entries first, then the plain entries and forms, each sorted by title."""
    ausweis = item(db_session, country, "Personalausweis")
    birth = item(db_session, country, "Geburtsurkunde")
    assign_key(db_session, "99115005104000", ausweis)
    federal = service(
        db_session,
        country,
        external_id="pvog:leika:99115005104000",
        key="99115005104000",
        title="Personalausweis beantragen",
        portal_url=FEDERAL_PORTAL,
    )
    entry(db_session, federal, "Geburtsurkunde vorlegen", position=0)
    entry(db_session, federal, "Ein Lichtbild", position=1)
    entry(db_session, federal, "Antragsformular", position=2, kind="form", url=FORM_URL)
    link(db_session, "Geburtsurkunde vorlegen", birth)

    body = client.get(f"{DOCUMENTS}/{ausweis.id}").json()

    needs = body["item"]["needs"]
    assert [(line["title"], line["entry_kind"]) for line in needs] == [
        ("Geburtsurkunde", "requirement"),
        ("Antragsformular", "form"),
        ("Ein Lichtbild", "requirement"),
    ]
    assert needs[0]["item_id"] == str(birth.id)
    assert needs[0]["levels"] == ["DE"]
    assert needs[0]["evidence"] == [
        {
            "text": "Geburtsurkunde vorlegen",
            "condition": None,
            "level": "DE",
            "service_title": "Personalausweis beantragen",
            "source_url": FEDERAL_PORTAL,
            "form_url": None,
        }
    ]
    assert needs[1]["item_id"] is None
    assert needs[1]["evidence"][0]["form_url"] == FORM_URL


def test_item_page_lists_the_items_that_use_it(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
) -> None:
    """A used-for line names the item of the service that holds the entry; a self-link is a plain need, not a use."""
    ausweis = item(db_session, country, "Personalausweis")
    task = item(db_session, country, "Ausweis abholen", item_kind="task")
    assign_key(db_session, "99115005104000", ausweis)
    own = service(db_session, country, external_id="pvog:leika:1", key="99115005104000", title="Ausweis")
    entry(db_session, own, "Personalausweis vorlegen", position=0)
    link(db_session, "Personalausweis vorlegen", ausweis)
    assign_key(db_session, "99115005200000", task)
    using = service(db_session, country, external_id="pvog:leika:2", key="99115005200000", title="Termin buchen")
    entry(db_session, using, "Personalausweis vorlegen", position=0)
    db_session.flush()
    link(db_session, "Personalausweis vorlegen", ausweis)

    body = client.get(f"{DOCUMENTS}/{ausweis.id}").json()

    assert body["item"]["used_for_total"] == 1
    assert body["item"]["used_for"] == [
        {
            "title": "Ausweis abholen",
            "item_id": str(task.id),
            "entry_kind": "requirement",
            "levels": ["DE"],
            "evidence": [
                {
                    "text": "Personalausweis vorlegen",
                    "condition": None,
                    "level": "DE",
                    "service_title": "Termin buchen",
                    "source_url": None,
                    "form_url": None,
                }
            ],
            "service_count": 1,
        }
    ]
    assert [line["title"] for line in body["item"]["needs"]] == ["Personalausweis vorlegen"]


def test_item_page_merges_one_need_of_two_states_and_lists_de_first(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    state_09: Jurisdiction,
    registry_source: None,
) -> None:
    """A need that the federal and a state service state with different case and spaces is one line, DE first."""
    meldung = item(db_session, country, "Meldebescheinigung")
    assign_key(db_session, "99115005300000", meldung)
    federal = service(db_session, country, external_id="pvog:leika:3", key="99115005300000", title="Melden")
    state = service(db_session, state_09, external_id="pvog:09:lb:3", key="99115005300000", title="Melden Land")
    entry(db_session, federal, "Ein Lichtbild", position=0)
    entry(db_session, state, "ein  lichtbild", position=0)

    body = client.get(f"{DOCUMENTS}/{meldung.id}").json()

    [need] = body["item"]["needs"]
    assert need["title"] == "Ein Lichtbild"
    assert need["levels"] == ["DE", "09"]
    assert need["service_count"] == 2
    assert [evidence["level"] for evidence in need["evidence"]] == ["DE", "09"]


def test_item_page_holds_the_first_50_uses_and_the_total(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
) -> None:
    """The page holds the first 50 used-for lines and the total; the used-for route serves the rest."""
    target = item(db_session, country, "Bescheinigung")
    for number in range(51):
        user = item(db_session, country, f"Nutzer {number:02d}")
        key = f"99{number:012d}"
        assign_key(db_session, key, user)
        using = service(db_session, country, external_id=f"pvog:leika:u{number}", key=key, title=f"Dienst {number}")
        entry(db_session, using, f"Nachweis {number:02d} vorlegen", position=0)
        link(db_session, f"Nachweis {number:02d} vorlegen", target)

    body = client.get(f"{DOCUMENTS}/{target.id}").json()
    rest = client.get(f"{DOCUMENTS}/{target.id}/used-for", params={"offset": 50, "limit": 10}).json()

    assert body["item"]["used_for_total"] == 51
    assert len(body["item"]["used_for"]) == 50
    assert rest["total"] == 51
    assert [line["title"] for line in rest["lines"]] == ["Nutzer 50"]


def test_the_used_for_route_answers_404_for_a_resolved_document(
    client: TestClient[Litestar], db_session: Session, country: Jurisdiction
) -> None:
    """A resolved document has no used-for lines, so its route answers 404 as its detail has no item page."""
    resolved = Document(
        jurisdiction_id=country.id, slug="resolved-page", title_i18n={"de": "Aufgelöst"}, origin=DocumentOrigin.RESOLVED
    )
    db_session.add(resolved)
    db_session.flush()

    assert client.get(f"{DOCUMENTS}/{resolved.id}/used-for").status_code == 404


def test_a_resolved_document_has_no_item_page(
    client: TestClient[Litestar], db_session: Session, country: Jurisdiction
) -> None:
    """The detail of a resolved document holds ``item: null``."""
    resolved = Document(
        jurisdiction_id=country.id, slug="resolved-null", title_i18n={"de": "Aufgelöst"}, origin=DocumentOrigin.RESOLVED
    )
    db_session.add(resolved)
    db_session.flush()

    body = client.get(f"{DOCUMENTS}/{resolved.id}").json()

    assert body["item"] is None


def test_a_service_without_a_portal_url_gives_a_line_without_a_link(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
) -> None:
    """A service with no portal address still gives its need line, and the line has no source link."""
    ausweis = item(db_session, country, "Personalausweis")
    assign_key(db_session, "99115005400000", ausweis)
    no_portal = service(db_session, country, external_id="pvog:leika:4", key="99115005400000", title="Ausweis")
    entry(db_session, no_portal, "Ein Lichtbild", position=0)

    body = client.get(f"{DOCUMENTS}/{ausweis.id}").json()

    [need] = body["item"]["needs"]
    assert need["title"] == "Ein Lichtbild"
    assert need["evidence"][0]["source_url"] is None


def test_a_placeholder_portal_url_is_not_shown_as_a_source_link_on_the_page(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
) -> None:
    """A placeholder portal address keeps its need line and gives it no source link."""
    ausweis = item(db_session, country, "Personalausweis")
    assign_key(db_session, "99115005500000", ausweis)
    placeholder = service(
        db_session,
        country,
        external_id="pvog:leika:5",
        key="99115005500000",
        title="Ausweis",
        portal_url="http://portal/deeplink?x=1",
    )
    entry(db_session, placeholder, "Ein Lichtbild", position=0)

    body = client.get(f"{DOCUMENTS}/{ausweis.id}").json()

    [need] = body["item"]["needs"]
    assert need["title"] == "Ein Lichtbild"
    assert need["evidence"][0]["source_url"] is None
