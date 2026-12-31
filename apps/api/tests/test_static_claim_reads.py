"""Claim payloads are read through their pointer by emit and stage derivation, and fail closed (S17, D-43, D-52, D-53)."""

from __future__ import annotations

import uuid

import pytest
from app.features.discovery.domain import errors as discovery_errors
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services import emit
from app.features.discovery.services.emit import DiscoveryEmitService
from app.features.discovery.services.stage_sync import derive_stage_for
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.promotion import DocumentPromotion
from app.features.events.repository import EventLogRepository
from app.features.events.service import EventLogService
from app.features.suggestions.repository import SuggestionRepository
from app.features.taxonomy.repository import TaxonomyRepository
from app.features.taxonomy.service import TaxonomyService
from app.models.api_key import ApiKey
from app.models.discovery import DiscoveryClaim, DiscoveryClaimKind, DiscoveryEntity
from app.models.suggestion import Suggestion
from app.shared.object_store import InMemoryObjectStore, ObjectNotFoundError
from sqlalchemy.orm import Session

from claim_blob_support import add_blob_claim
from discovery_support import _catalogue
from suggestion_support import compose_suggestion_service

NEW_DOCUMENT_PAYLOAD = {"title_i18n": {"de": "Ausweis"}, "official_url": "https://example.gov/doc"}


def _service(db_session: Session, store: InMemoryObjectStore) -> DiscoveryEmitService:
    taxonomy = TaxonomyService(TaxonomyRepository(db_session))
    documents = DocumentPromotion(DocumentRepository(db_session), object_store=store)
    events = EventLogService(EventLogRepository(db_session))
    suggestions = compose_suggestion_service(SuggestionRepository(db_session), documents, taxonomy, events)
    return DiscoveryEmitService(DiscoveryRepository(db_session), suggestions, store)


def _api_key(db_session: Session) -> ApiKey:
    row = ApiKey(name="crawler", key_hash=uuid.uuid4().hex, key_prefix=uuid.uuid4().hex[:8])
    db_session.add(row)
    db_session.flush()
    return row


def _entity(db_session: Session, catalogue_id: uuid.UUID, url: str = "https://example.gov/doc") -> DiscoveryEntity:
    entity = DiscoveryEntity(catalogue_service_id=catalogue_id, canonical_url=url, label="Doc")
    db_session.add(entity)
    db_session.flush()
    return entity


def _unpointed_claim(db_session: Session, entity: DiscoveryEntity) -> DiscoveryClaim:
    """Add a claim with no pointer, as a row looks once its inline payload is gone and its blob never landed."""
    claim = DiscoveryClaim(
        discovery_entity_id=entity.id,
        kind=DiscoveryClaimKind.NEW_DOCUMENT,
        payload_fingerprint=uuid.uuid4().hex * 2,
        payload_pointer=None,
    )
    db_session.add(claim)
    db_session.flush()
    return claim


def test_emit_creates_suggestion_from_the_claim_blob(db_session: Session) -> None:
    """Happy path (S17): a new_document claim emits from its blob, and the suggestion carries the blob payload."""
    store = InMemoryObjectStore()
    catalogue = _catalogue(db_session)
    entity = _entity(db_session, catalogue.id)
    add_blob_claim(db_session, store, entity, DiscoveryClaimKind.NEW_DOCUMENT, NEW_DOCUMENT_PAYLOAD)
    response = _service(db_session, store).emit_catalogue(catalogue.id, api_key=_api_key(db_session))

    assert response.created_count == 1
    suggestion = db_session.query(Suggestion).one()
    assert suggestion.payload["title_i18n"] == {"de": "Ausweis"}


def test_claim_without_pointer_raises_typed_error_naming_the_claim(db_session: Session) -> None:
    """Negative path (D-52): a claim with a NULL pointer raises the typed error that names its id, and no payload is returned."""
    store = InMemoryObjectStore()
    catalogue = _catalogue(db_session)
    claim = _unpointed_claim(db_session, _entity(db_session, catalogue.id))

    with pytest.raises(discovery_errors.ClaimPayloadMissingError) as raised:
        emit.claim_payload_for_emit(claim, store)

    assert str(claim.id) in str(raised.value)


def test_emit_writes_nothing_when_a_claim_has_no_pointer(db_session: Session) -> None:
    """Negative path (D-52): a catalogue with an unpointed claim emits nothing, and no suggestion is created."""
    store = InMemoryObjectStore()
    catalogue = _catalogue(db_session)
    _unpointed_claim(db_session, _entity(db_session, catalogue.id))
    with pytest.raises(discovery_errors.ClaimPayloadMissingError):
        _service(db_session, store).emit_catalogue(catalogue.id, api_key=_api_key(db_session))

    assert db_session.query(Suggestion).count() == 0


def test_stage_derivation_reads_the_blob_and_reaches_T4(db_session: Session) -> None:
    """Happy path (D-53): a new_document blob that resolves gives the same stage as its inline payload did, T4."""
    store = InMemoryObjectStore()
    catalogue = _catalogue(db_session)
    entity = _entity(db_session, catalogue.id)
    add_blob_claim(db_session, store, entity, DiscoveryClaimKind.NEW_DOCUMENT, NEW_DOCUMENT_PAYLOAD)

    assert derive_stage_for(DiscoveryRepository(db_session), catalogue.id, store).value == "T4"


def test_stage_derivation_fails_closed_on_a_missing_blob(db_session: Session) -> None:
    """Negative path (D-43): a pointer whose blob is gone fails the derivation; it does not fall back to T3."""
    store = InMemoryObjectStore()
    catalogue = _catalogue(db_session)
    entity = _entity(db_session, catalogue.id)
    claim = add_blob_claim(db_session, store, entity, DiscoveryClaimKind.NEW_DOCUMENT, NEW_DOCUMENT_PAYLOAD)
    pointer = claim.payload_pointer
    assert pointer is not None
    store.delete(pointer["storage_key"])

    with pytest.raises(ObjectNotFoundError):
        derive_stage_for(DiscoveryRepository(db_session), catalogue.id, store)
