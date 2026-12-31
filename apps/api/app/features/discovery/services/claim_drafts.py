"""Claim drafts: validate a claim request, put its payload as a blob, and return the draft that points at the blob."""

from __future__ import annotations

from decimal import Decimal
from typing import Final

from pydantic import JsonValue, TypeAdapter, ValidationError

from app.features.discovery.domain.errors import InvalidDiscoveryInputError
from app.features.discovery.services.claim import ClaimDraft
from app.schema.discovery.claim_payloads import validate_claim_payload
from app.schema.discovery.machine import ClaimAppendRequest
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentPointer, StaticContentStore

CLAIM_METADATA_KIND: Final = "claim-metadata"
"""Key kind of every claim payload blob, for all three claim kinds (D-50). The name predates S17."""

_JSON_VALUE: Final[TypeAdapter[JsonValue]] = TypeAdapter(JsonValue)


def _validated_payload(body: ClaimAppendRequest) -> dict[str, object]:
    try:
        return validate_claim_payload(body.kind, body.payload)
    except ValidationError as err:
        raise InvalidDiscoveryInputError(str(err)) from err


def _draft(body: ClaimAppendRequest, payload: dict[str, object], pointer: StaticContentPointer) -> ClaimDraft:
    confidence = None if body.confidence is None else Decimal(str(body.confidence))
    return ClaimDraft(
        discovery_entity_id=body.discovery_entity_id,
        kind=body.kind,
        payload=payload,
        confidence=confidence,
        payload_pointer=pointer,
    )


class ClaimDrafter:
    """Validate each claim payload, put it as a blob, and draft the claim with the pointer to that blob."""

    def __init__(self, object_store: ObjectStore | None) -> None:
        """Bind the drafter to the object store that holds the payload blobs."""
        self._store = object_store

    def draft(self, body: ClaimAppendRequest) -> ClaimDraft:
        """Validate the payload, put its blob, and return the draft; an invalid payload makes no put."""
        payload = _validated_payload(body)
        pointer = StaticContentStore(self._store).put_json(
            CLAIM_METADATA_KIND, str(body.discovery_entity_id), _JSON_VALUE.validate_python(payload)
        )
        return _draft(body, payload, pointer)
