"""A neighbour's description is read through its pointer; its three texts take one language, or German (S14, D-40)."""

from __future__ import annotations

import uuid

import pytest
from app.features.documents.domain.neighbours import Neighbour
from app.features.documents.services.document_links import DocumentLinkMapper, served_neighbour
from app.features.documents.services.promotion import store_description_texts
from app.features.documents.services.static_text import StaticTextReader
from app.models.discovery import DiscoveryEdgeBasis
from app.models.document import Document
from app.shared.locale import ResolvedLocale
from app.shared.object_store import InMemoryObjectStore, ObjectNotFoundError

ENGLISH = ResolvedLocale(code="en", enabled={"de", "en"})


def _document(title: dict[str, str], description: dict[str, str] | None, store: InMemoryObjectStore) -> Document:
    """Return an unsaved document whose description, when given, sits behind a pointer into ``store``."""
    document = Document(id=uuid.uuid4(), slug="neighbour", title_i18n=title)
    if description is not None:
        store_description_texts(store, document, description)
    return document


def _fact(procedure_title: dict[str, str]) -> Neighbour:
    """Return one neighbour fact with ``procedure_title`` and no condition."""
    return Neighbour(
        document_id=uuid.uuid4(),
        excerpt="Bitte bringen Sie Ihren Personalausweis mit.",
        condition=None,
        is_optional=False,
        basis=DiscoveryEdgeBasis.EXPLICIT,
        procedure_title_i18n=procedure_title,
    )


def test_served_neighbour_takes_english_when_all_three_texts_are_english() -> None:
    """Happy path (_in_locale): a title, a description and a procedure title that all have English serve English."""
    document = _document(
        {"de": "Ausweis", "en": "ID card"}, {"de": "Beschreibung", "en": "Description"}, InMemoryObjectStore()
    )
    fact = _fact({"de": "Fernleistung", "en": "Remote service"})
    descriptions = {"de": "Beschreibung", "en": "Description"}

    text = served_neighbour(document, fact, ENGLISH, descriptions)

    assert (text.title, text.description, text.procedure_title, text.locale) == (
        "ID card",
        "Description",
        "Remote service",
        "en",
    )


def test_served_neighbour_takes_german_for_all_three_when_the_description_lacks_english() -> None:
    """Negative path (_in_locale, then _in_german): one text without English moves all three to German."""
    document = _document({"de": "Ausweis", "en": "ID card"}, {"de": "Beschreibung"}, InMemoryObjectStore())
    fact = _fact({"de": "Fernleistung", "en": "Remote service"})

    text = served_neighbour(document, fact, ENGLISH, {"de": "Beschreibung"})

    assert (text.title, text.description, text.procedure_title, text.locale) == (
        "Ausweis",
        "Beschreibung",
        "Fernleistung",
        "de",
    )


def test_mapper_reads_the_description_through_its_pointer() -> None:
    """Happy path (D-40): the mapper serves the description that the pointer's blob holds, in the request locale."""
    store = InMemoryObjectStore()
    document = _document({"de": "Ausweis", "en": "ID card"}, {"de": "Beschreibung", "en": "Description"}, store)
    fact = _fact({"de": "Fernleistung", "en": "Remote service"})

    mapped = DocumentLinkMapper(StaticTextReader(store)).neighbour(fact, document, ENGLISH)

    assert (mapped.title, mapped.description, mapped.text_locale) == ("ID card", "Description", "en")


def test_mapper_with_a_missing_description_blob_fails_closed() -> None:
    """Negative path (D-40, D-39): a set description pointer whose blob is gone raises; no German or empty fallback."""
    store = InMemoryObjectStore()
    document = _document({"de": "Ausweis", "en": "ID card"}, {"de": "Beschreibung", "en": "Description"}, store)
    assert document.description_storage_key is not None
    store.delete(document.description_storage_key)
    fact = _fact({"de": "Fernleistung", "en": "Remote service"})

    with pytest.raises(ObjectNotFoundError):
        DocumentLinkMapper(StaticTextReader(store)).neighbour(fact, document, ENGLISH)
