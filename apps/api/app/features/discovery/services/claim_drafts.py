"""Claim drafts by kind: each handler validates one kind's request; only the metadata handler writes a blob."""

from __future__ import annotations

from decimal import Decimal
from typing import Final, Protocol

from pydantic import JsonValue, TypeAdapter, ValidationError

from app.features.discovery.domain.errors import InvalidDiscoveryInputError
from app.features.discovery.services.claim import ClaimDraft
from app.models.discovery import DiscoveryClaimKind
from app.schema.discovery.claim_payloads import validate_claim_payload
from app.schema.discovery.machine import ClaimAppendRequest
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


class ClaimDraftHandler(Protocol):
    """Turn one request of one claim kind into a draft."""

    def draft(self, body: ClaimAppendRequest) -> ClaimDraft:
        """Validate ``body`` and return its draft; raise on an invalid payload."""
        ...


class InlineClaimHandler:
    """Claim kinds whose whole payload stays in the claim row."""

    def draft(self, body: ClaimAppendRequest) -> ClaimDraft:
        """Validate the payload and keep it in the row."""
        return _draft(body, _validated_payload(body))


class MetadataClaimHandler:
    """Metadata claims: validate, put the payload blob, then keep only the pointer in the row."""

    def __init__(self, object_store: ObjectStore | None) -> None:
        """Bind the handler to the object store that holds the payload blobs."""
        self._store = object_store

    def draft(self, body: ClaimAppendRequest) -> ClaimDraft:
        """Validate the payload, put its blob, and return a draft that points at the blob."""
        payload = _validated_payload(body)
        blob = _JSON_VALUE.validate_python(payload)
        pointer = StaticContentStore(self._store).put_json(CLAIM_METADATA_KIND, str(body.discovery_entity_id), blob)
        return _draft(body, payload, pointer)


def claim_handler_for(kind: DiscoveryClaimKind, object_store: ObjectStore | None) -> ClaimDraftHandler:
    """Return the handler of ``kind``; only the metadata handler receives the object store."""
    match kind:
        case DiscoveryClaimKind.METADATA:
            return MetadataClaimHandler(object_store)
        case DiscoveryClaimKind.NEW_DOCUMENT | DiscoveryClaimKind.NEW_REQUIREMENT:
            return InlineClaimHandler()
