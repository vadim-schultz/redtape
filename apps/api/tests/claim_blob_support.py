"""Claim payload blobs for the emit and stage tests: one blob and one pointer per claim (S17, D-50)."""

from __future__ import annotations

import uuid

from app.features.discovery.services.claim import ClaimDraft
from app.features.discovery.services.claim_blob import ClaimPayloadReader
from app.features.discovery.services.claim_drafts import CLAIM_METADATA_KIND
from app.models.discovery import DiscoveryClaim, DiscoveryClaimKind, DiscoveryEntity
from app.schema.discovery.claim_payloads import pointer_value
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentPointer, StaticContentStore
from sqlalchemy.orm import Session


def put_claim_blob(store: ObjectStore, entity_id: uuid.UUID, payload: dict[str, object]) -> StaticContentPointer:
    """Put ``payload`` as the claim blob of ``entity_id`` in ``store`` and return its pointer."""
    return StaticContentStore(store).put_json(CLAIM_METADATA_KIND, str(entity_id), payload)


def blob_draft(
    store: ObjectStore, entity_id: uuid.UUID, kind: DiscoveryClaimKind, payload: dict[str, object]
) -> ClaimDraft:
    """Return a draft whose payload is stored as a blob in ``store``."""
    pointer = put_claim_blob(store, entity_id, payload)
    return ClaimDraft(
        discovery_entity_id=entity_id, kind=kind, payload=payload, confidence=None, payload_pointer=pointer
    )


def add_blob_claim(
    session: Session,
    store: ObjectStore,
    entity: DiscoveryEntity,
    kind: DiscoveryClaimKind,
    payload: dict[str, object],
) -> DiscoveryClaim:
    """Add a claim row whose payload is a blob in ``store`` and whose pointer names it."""
    pointer = put_claim_blob(store, entity.id, payload)
    claim = DiscoveryClaim(
        discovery_entity_id=entity.id,
        kind=kind,
        payload_pointer=pointer_value(pointer),
        payload_fingerprint=uuid.uuid4().hex * 2,
    )
    session.add(claim)
    session.flush()
    return claim


def read_claim_payload(claim: DiscoveryClaim, store: ObjectStore) -> dict[str, object]:
    """Return the payload of ``claim`` read through its pointer, as the emit and stage reads do."""
    return ClaimPayloadReader(store).payload(claim.id, claim.payload_pointer)
