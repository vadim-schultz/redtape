"""Document description moves to the object store behind a pointer; the title and the slug stay in Postgres (S7)."""

from __future__ import annotations

import uuid

import pytest
from app.features.candidates.repositories import PublicCandidateRepository
from app.features.documents.dependencies import provide_document_cards
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.promotion import DocumentPromotion
from app.features.resolution.services.documents import SummaryWrite, write_summary
from app.features.taxonomy.repository import TaxonomyRepository
from app.features.taxonomy.service import TaxonomyService
from app.features.translation.repositories.document_translation import DocumentTranslationRepository
from app.models.document import Document, DocumentRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.schema.suggestion.payload import NewDocumentPayload
from app.shared.locale import ResolvedLocale
from app.shared.object_store import InMemoryObjectStore, ObjectStoreUnavailableError
from app.shared.static_content import StaticContentStore, canonical_json, content_sha256
from sqlalchemy import func, select
from sqlalchemy.orm import Session

LOCALE = ResolvedLocale(code="de", enabled={"de"})
SLUG = "personalausweis"
TITLE = {"de": "Personalausweis"}
DESCRIPTION = {"de": "Der Personalausweis weist Ihre Identität nach."}
NOTES = {"de": "Bitte den Nachweis vorab einreichen."}


class _UnavailableStore(InMemoryObjectStore):
    """An object store whose every put fails as if the bucket could not be reached."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Reject the write with the typed outage error."""
        raise ObjectStoreUnavailableError("bucket unreachable")


@pytest.fixture
def jurisdiction(db_session: Session) -> Jurisdiction:
    """Return a fresh jurisdiction for one test."""
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, name_i18n={"en": "Testland"}, code=f"T{uuid.uuid4().hex[:8]}")
    db_session.add(row)
    db_session.flush()
    return row


def _payload() -> NewDocumentPayload:
    """Return a valid `new_document` payload with a title and a description and no categories."""
    return NewDocumentPayload(title_i18n=TITLE, description_i18n=DESCRIPTION)


def test_promotion_stores_description_blob_and_card_reads_it(
    db_session: Session, jurisdiction: Jurisdiction, in_memory_object_store: InMemoryObjectStore
) -> None:
    """A promoted document holds its description in a blob behind a pointer, and its card shows that description."""
    promotion = DocumentPromotion(DocumentRepository(db_session), object_store=in_memory_object_store)

    document = promotion.create_document(_payload(), jurisdiction.id, SLUG)

    body = canonical_json(DESCRIPTION)
    assert in_memory_object_store.get(document.description_storage_key) == body
    assert document.description_sha256 == content_sha256(body)
    assert document.description_size_bytes == len(body)
    cards = provide_document_cards(
        DocumentRepository(db_session),
        TaxonomyService(TaxonomyRepository(db_session)),
        PublicCandidateRepository(db_session),
        object_store=in_memory_object_store,
    )
    (card,) = cards.cards([document], locale=LOCALE, category_codes=[])
    assert card.description == DESCRIPTION["de"]


def test_store_unavailable_rejects_promotion_and_creates_no_document(
    db_session: Session, jurisdiction: Jurisdiction
) -> None:
    """A store outage answers the typed error and leaves no document row behind."""
    promotion = DocumentPromotion(DocumentRepository(db_session), object_store=_UnavailableStore())

    with pytest.raises(ObjectStoreUnavailableError):
        promotion.create_document(_payload(), jurisdiction.id, SLUG)

    count = db_session.scalar(
        select(func.count()).select_from(Document).where(Document.jurisdiction_id == jurisdiction.id)
    )
    assert count == 0


def _promoted_pair(
    session: Session, jurisdiction: Jurisdiction, store: InMemoryObjectStore
) -> tuple[Document, Document]:
    """Return a parent and a required document, both promoted into ``jurisdiction`` with ``store``."""
    promotion = DocumentPromotion(DocumentRepository(session), object_store=store)
    parent = promotion.create_document(_payload(), jurisdiction.id, "antrag")
    required = promotion.create_document(_payload(), jurisdiction.id, "nachweis")
    return parent, required


def test_requirement_notes_round_trip_through_pointer(
    db_session: Session, jurisdiction: Jurisdiction, in_memory_object_store: InMemoryObjectStore
) -> None:
    """A requirement reads its notes back from the blob behind its pointer, and its column keeps the same text."""
    parent, required = _promoted_pair(db_session, jurisdiction, in_memory_object_store)
    promotion = DocumentPromotion(DocumentRepository(db_session), object_store=in_memory_object_store)

    requirement = promotion.create_requirement(parent.id, required.id, jurisdiction.id, NOTES)

    pointer = requirement.notes_pointer
    assert pointer is not None
    assert StaticContentStore(in_memory_object_store).get_json(pointer) == NOTES
    assert requirement.notes_i18n == NOTES


def test_suggestion_notes_write_is_skipped_when_store_unavailable(
    db_session: Session, jurisdiction: Jurisdiction, in_memory_object_store: InMemoryObjectStore
) -> None:
    """A store outage rejects the requirement with the typed error and leaves no edge row behind."""
    parent, required = _promoted_pair(db_session, jurisdiction, in_memory_object_store)
    promotion = DocumentPromotion(DocumentRepository(db_session), object_store=_UnavailableStore())

    with pytest.raises(ObjectStoreUnavailableError):
        promotion.create_requirement(parent.id, required.id, jurisdiction.id, NOTES)

    count = db_session.scalar(
        select(func.count()).select_from(DocumentRequirement).where(DocumentRequirement.parent_document_id == parent.id)
    )
    assert count == 0


ENGLISH = "en"
ENGLISH_TEXT = "The identity card proves who you are."
ENGLISH_LOCALE = ResolvedLocale(code="en", enabled={"en", "de"})
SUMMARY = "Der Personalausweis ist ein Pflichtdokument."


def _summary() -> SummaryWrite:
    """Return a summary write with a fresh input hash for the promoted document."""
    return SummaryWrite(text=SUMMARY, origin="test", input_hash="hash-1")


def _pointer_and_column(document: Document) -> tuple[object, ...]:
    """Return the description pointer columns and the description column of ``document``."""
    return (
        document.description_storage_key,
        document.description_sha256,
        document.description_size_bytes,
        dict(document.description_i18n),
    )


def _card_description(
    session: Session, store: InMemoryObjectStore, document: Document, locale: ResolvedLocale
) -> str | None:
    """Return the description the card of ``document`` shows in ``locale``."""
    cards = provide_document_cards(
        DocumentRepository(session),
        TaxonomyService(TaxonomyRepository(session)),
        PublicCandidateRepository(session),
        object_store=store,
    )
    (card,) = cards.cards([document], locale=locale, category_codes=[])
    return card.description


def test_write_summary_puts_blob_and_card_reads_it(
    db_session: Session, jurisdiction: Jurisdiction, in_memory_object_store: InMemoryObjectStore
) -> None:
    """A summary write puts the description map as a blob, points the row at it, and the card shows the summary."""
    promotion = DocumentPromotion(DocumentRepository(db_session), object_store=in_memory_object_store)
    document = promotion.create_document(_payload(), jurisdiction.id, SLUG)

    written = write_summary(object_store=in_memory_object_store, document=document, summary=_summary())

    assert written is True
    pointer = document.description_pointer
    assert pointer is not None
    assert StaticContentStore(in_memory_object_store).get_json(pointer) == {"de": SUMMARY}
    assert document.description_i18n == {"de": SUMMARY}
    assert _card_description(db_session, in_memory_object_store, document, LOCALE) == SUMMARY


def test_write_summary_with_store_unavailable_changes_neither_pointer_nor_column(
    db_session: Session, jurisdiction: Jurisdiction, in_memory_object_store: InMemoryObjectStore
) -> None:
    """A store outage leaves the description pointer, the description column and the summary hash unchanged."""
    promotion = DocumentPromotion(DocumentRepository(db_session), object_store=in_memory_object_store)
    document = promotion.create_document(_payload(), jurisdiction.id, SLUG)
    before = _pointer_and_column(document)

    with pytest.raises(ObjectStoreUnavailableError):
        write_summary(object_store=_UnavailableStore(), document=document, summary=_summary())

    assert _pointer_and_column(document) == before
    assert document.summary_input_hash is None


def test_write_description_puts_blob_and_card_reads_it(
    db_session: Session, jurisdiction: Jurisdiction, in_memory_object_store: InMemoryObjectStore
) -> None:
    """A translation write puts the whole description map as a blob, and the card shows the new locale."""
    promotion = DocumentPromotion(DocumentRepository(db_session), object_store=in_memory_object_store)
    document = promotion.create_document(_payload(), jurisdiction.id, SLUG)

    written = DocumentTranslationRepository(db_session).write_description(
        object_store=in_memory_object_store, document_id=document.id, locale=ENGLISH, description=ENGLISH_TEXT
    )

    assert written is True
    pointer = document.description_pointer
    assert pointer is not None
    merged = {"de": DESCRIPTION["de"], ENGLISH: ENGLISH_TEXT}
    assert StaticContentStore(in_memory_object_store).get_json(pointer) == merged
    assert document.description_i18n == merged
    # The card decides its language from the title and the description in that locale, so the title needs English too.
    document.title_i18n = {**TITLE, ENGLISH: "Personalausweis (English)"}
    db_session.flush()
    assert _card_description(db_session, in_memory_object_store, document, ENGLISH_LOCALE) == ENGLISH_TEXT


def test_write_description_with_store_unavailable_changes_neither_pointer_nor_column(
    db_session: Session, jurisdiction: Jurisdiction, in_memory_object_store: InMemoryObjectStore
) -> None:
    """A store outage leaves the description pointer and the description column unchanged."""
    promotion = DocumentPromotion(DocumentRepository(db_session), object_store=in_memory_object_store)
    document = promotion.create_document(_payload(), jurisdiction.id, SLUG)
    before = _pointer_and_column(document)

    with pytest.raises(ObjectStoreUnavailableError):
        DocumentTranslationRepository(db_session).write_description(
            object_store=_UnavailableStore(), document_id=document.id, locale=ENGLISH, description=ENGLISH_TEXT
        )

    assert _pointer_and_column(document) == before
