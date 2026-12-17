"""Machine claim ingest: validate, store metadata payloads as blobs, append, advance the stage, record lineage."""

from __future__ import annotations

from decimal import Decimal
from typing import Final

from pydantic import JsonValue, TypeAdapter, ValidationError

from app.features.discovery.domain.errors import (
    DiscoveryEntityNotFoundError,
    InvalidDiscoveryInputError,
)
from app.features.discovery.repositories import DiscoveryRepository, NewEvent
from app.features.discovery.services.claim import ClaimDraft, ClaimService
from app.features.discovery.services.stage_sync import advance_stage
from app.models.discovery import DiscoveryClaim, DiscoveryClaimKind, DiscoveryEntity, DiscoveryEventType
from app.schema.discovery.claim_payloads import validate_claim_payload
from app.schema.discovery.machine import ClaimAppendRequest, ClaimAppendResponse
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentPointer, StaticContentStore

CLAIM_METADATA_KIND = "claim-metadata"
"""Key kind of the blob that holds one metadata claim payload."""

_JSON_VALUE: Final[TypeAdapter[JsonValue]] = TypeAdapter(JsonValue)


def _validated_payload(body: ClaimAppendRequest) -> dict[str, object]:
    try:
        return validate_claim_payload(body.kind, body.payload)
    except ValidationError as err:
        raise InvalidDiscoveryInputError(str(err)) from err


def _draft(
    body: ClaimAppendRequest, payload: dict[str, object], pointer: StaticContentPointer | None = None
) -> ClaimDraft:
    confidence = None if body.confidence is None else Decimal(str(body.confidence))
    return ClaimDraft(
        discovery_entity_id=body.discovery_entity_id,
        kind=body.kind,
        payload=payload,
        confidence=confidence,
        payload_pointer=pointer,
    )


class ClaimIngest:
    """Append machine-submitted claims and keep the pipeline stage current."""

    def __init__(self, repository: DiscoveryRepository, object_store: ObjectStore | None) -> None:
        """Bind the ingest to ``repository`` and to the object store that holds metadata payload blobs."""
        self._repo = repository
        self._claims = ClaimService(repository)
        self._store = object_store

    def append(self, body: ClaimAppendRequest) -> ClaimAppendResponse:
        """Append one claim; record a lineage event only when it is new."""
        entity = self._require_entity(body)
        draft = self._draft_for(body)
        row, created = self._claims.append_claim(draft)
        self._advance(entity)
        if created:
            self._repo.record_event(_claim_recorded(entity, row))
        return ClaimAppendResponse(id=row.id, discovery_entity_id=row.discovery_entity_id, kind=row.kind)

    def _draft_for(self, body: ClaimAppendRequest) -> ClaimDraft:
        match body.kind:
            case DiscoveryClaimKind.METADATA:
                return self._metadata_draft(body)
            case DiscoveryClaimKind.NEW_DOCUMENT:
                return _draft(body, _validated_payload(body))
            case DiscoveryClaimKind.NEW_REQUIREMENT:
                return _draft(body, _validated_payload(body))

    def _metadata_draft(self, body: ClaimAppendRequest) -> ClaimDraft:
        payload = _validated_payload(body)
        blob = _JSON_VALUE.validate_python(payload)
        pointer = StaticContentStore(self._store).put_json(CLAIM_METADATA_KIND, str(body.discovery_entity_id), blob)
        return _draft(body, payload, pointer)

    def _require_entity(self, body: ClaimAppendRequest) -> DiscoveryEntity:
        entity = self._repo.get_entity(body.discovery_entity_id)
        if entity is None:
            raise DiscoveryEntityNotFoundError()
        return entity

    def _advance(self, entity: DiscoveryEntity) -> None:
        catalogue = self._repo.get_catalogue(entity.catalogue_service_id)
        if catalogue is not None:
            advance_stage(self._repo, catalogue)


def _claim_recorded(entity: DiscoveryEntity, row: DiscoveryClaim) -> NewEvent:
    return NewEvent(
        event_type=DiscoveryEventType.CLAIM_RECORDED,
        catalogue_service_id=entity.catalogue_service_id,
        payload={"claim_id": str(row.id), "kind": row.kind.value},
    )
