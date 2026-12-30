"""Metadata claims for the backfill tests: the one moved column that S14 keeps, so the walks have a live source (S9, D-41)."""

from __future__ import annotations

import uuid

from app.models.discovery import DiscoveryClaim, DiscoveryClaimKind, DiscoveryEntity
from sqlalchemy import select
from sqlalchemy.orm import Session

from discovery_support import _catalogue


def add_metadata_claim(session: Session) -> DiscoveryClaim:
    """Add one metadata claim whose payload sits in the row and whose pointer is empty."""
    catalogue = _catalogue(session, external_id=f"svc-{uuid.uuid4().hex[:8]}")
    entity = DiscoveryEntity(
        catalogue_service_id=catalogue.id, canonical_url=f"https://example.test/{uuid.uuid4().hex[:10]}"
    )
    session.add(entity)
    session.flush()
    claim = DiscoveryClaim(
        discovery_entity_id=entity.id,
        kind=DiscoveryClaimKind.METADATA,
        payload={"kurztext": "Kurztext"},
        payload_fingerprint=uuid.uuid4().hex * 2,
    )
    session.add(claim)
    session.flush()
    return claim


def add_metadata_claims(session: Session, count: int) -> list[DiscoveryClaim]:
    """Add ``count`` metadata claims with no pointer, sorted by id."""
    return sorted((add_metadata_claim(session) for _ in range(count)), key=lambda claim: claim.id)


def claim_storage_key(session: Session, claim_id: uuid.UUID) -> str | None:
    """Return the storage key of the claim's payload pointer as the database holds it now."""
    return session.scalar(
        select(DiscoveryClaim.payload_pointer["storage_key"].as_string()).where(DiscoveryClaim.id == claim_id)
    )
