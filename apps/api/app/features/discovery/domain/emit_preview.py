"""Map staging claims to read-only emit preview rows."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from app.features.discovery.domain.url_normalize import normalize_canonical_url
from app.models.discovery import DiscoveryClaim, DiscoveryClaimKind, DiscoveryEntity
from app.models.suggestion import SuggestionKind
from app.schema.discovery.emit import SkipReason


def _metadata_skip(payload: dict[str, object]) -> SkipReason | None:
    return SkipReason.METADATA_NOT_EMITTED


def _document_skip(payload: dict[str, object]) -> SkipReason | None:
    if not payload.get("title_i18n") or not payload.get("official_url"):
        return SkipReason.INVALID_NEW_DOCUMENT_PAYLOAD
    return None


def _requirement_skip(payload: dict[str, object]) -> SkipReason | None:
    if payload.get("parent_document_id") is None or payload.get("required_document_id") is None:
        return SkipReason.UNRESOLVED_REQUIREMENT_DOCUMENTS
    return None


_SKIP_CHECKS: dict[DiscoveryClaimKind, Callable[[dict[str, object]], SkipReason | None]] = {
    DiscoveryClaimKind.METADATA: _metadata_skip,
    DiscoveryClaimKind.NEW_DOCUMENT: _document_skip,
    DiscoveryClaimKind.NEW_REQUIREMENT: _requirement_skip,
}


def _suggestion_body(
    claim: DiscoveryClaim, entity: DiscoveryEntity, jurisdiction_id: UUID, payload: dict[str, object]
) -> dict[str, object]:
    return {
        "kind": SuggestionKind(claim.kind.value).value,
        "jurisdiction_id": str(jurisdiction_id),
        "source_url": normalize_canonical_url(entity.canonical_url),
        "payload": payload,
    }


def claim_to_suggestion_payload(
    *,
    claim: DiscoveryClaim,
    entity: DiscoveryEntity,
    jurisdiction_id: UUID,
    payload: dict[str, object],
) -> tuple[dict[str, object] | None, SkipReason | None]:
    """Return suggestion-shaped payload or a skip reason; ``payload`` is the claim's blob payload, read by the caller."""
    skip_reason = _SKIP_CHECKS[claim.kind](payload)
    if skip_reason is not None:
        return None, skip_reason
    return _suggestion_body(claim, entity, jurisdiction_id, payload), None
