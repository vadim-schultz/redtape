"""Document description moves to the object store behind a pointer; the title and the slug stay in Postgres (S7)."""

from __future__ import annotations

import uuid

import pytest
from app.features.candidates.repositories import PublicCandidateRepository
from app.features.documents.dependencies import provide_document_cards
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.promotion import DocumentPromotion
from app.features.taxonomy.repository import TaxonomyRepository
from app.features.taxonomy.service import TaxonomyService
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
