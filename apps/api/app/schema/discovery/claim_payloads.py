"""Validated JSON shapes of the claim payload blobs, by kind, and the pointer that names each blob (S3, S17)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.discovery import DiscoveryClaimKind
from app.shared.static_content import StaticContentPointer


class ClaimPayloadPointer(BaseModel):
    """JSON shape of ``discovery_claim.payload_pointer``: where one claim payload blob lives."""

    storage_key: str = Field(min_length=1, max_length=255)
    content_sha256: str = Field(min_length=64, max_length=64)
    size_bytes: int = Field(ge=0)


def pointer_value(pointer: StaticContentPointer) -> dict[str, object]:
    """Return the ``payload_pointer`` value that names ``pointer``."""
    column = ClaimPayloadPointer(
        storage_key=pointer.storage_key,
        content_sha256=pointer.content_sha256,
        size_bytes=pointer.size_bytes,
    )
    return column.model_dump()


def pointer_column(pointer: StaticContentPointer | None) -> dict[str, object] | None:
    """Return the ``payload_pointer`` value for ``pointer``, or ``None`` when there is no pointer."""
    if pointer is None:
        return None
    return pointer_value(pointer)


def pointer_from_column(value: Mapping[str, object] | None) -> StaticContentPointer | None:
    """Return the pointer that a ``payload_pointer`` value holds, or ``None`` when the row has no pointer."""
    if value is None:
        return None
    column = ClaimPayloadPointer.model_validate(value)
    return StaticContentPointer(
        storage_key=column.storage_key,
        content_sha256=column.content_sha256,
        size_bytes=column.size_bytes,
    )


class MetadataClaimPayload(BaseModel):
    """Non-emit staging metadata extracted during enrich."""

    kurztext: str | None = Field(default=None, max_length=5000)
    description_i18n: dict[str, str] | None = None


class NewDocumentClaimPayload(BaseModel):
    """Stub for a document suggestion before emit."""

    title_i18n: dict[str, str] = Field(min_length=1)
    official_url: str = Field(min_length=1, max_length=500)


class NewRequirementClaimPayload(BaseModel):
    """Requirement edge; may reference unresolved document ids (D8)."""

    parent_document_id: UUID | None = None
    required_document_id: UUID | None = None


_PAYLOAD_MODELS: Final[Mapping[DiscoveryClaimKind, type[BaseModel]]] = {
    DiscoveryClaimKind.METADATA: MetadataClaimPayload,
    DiscoveryClaimKind.NEW_DOCUMENT: NewDocumentClaimPayload,
    DiscoveryClaimKind.NEW_REQUIREMENT: NewRequirementClaimPayload,
}


def validate_claim_payload(kind: DiscoveryClaimKind, payload: Mapping[str, object]) -> dict[str, object]:
    """Validate and normalize a claim payload for ``kind`` into JSON-ready values, so the blob can be serialized."""
    return _PAYLOAD_MODELS[kind].model_validate(payload).model_dump(mode="json", exclude_none=True)
