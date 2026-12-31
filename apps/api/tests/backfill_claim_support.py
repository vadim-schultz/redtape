"""Inline claim rows for the backfill and verifier tests: the legacy ``payload`` column that S17 drops (S9, S17, D-41)."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass

from app.models.discovery import DiscoveryClaim, DiscoveryClaimKind, DiscoveryEntity
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from discovery_support import _catalogue

LEGACY_PAYLOAD_COLUMN_SQL = (
    "ALTER TABLE discovery_claim ADD COLUMN IF NOT EXISTS payload JSONB NOT NULL DEFAULT '{}'::jsonb"
)
"""Re-creates the inline column for a test transaction; the models no longer map it after S17."""

INSERT_INLINE_CLAIM_SQL = text(
    "INSERT INTO discovery_claim (id, discovery_entity_id, kind, payload, payload_pointer, payload_fingerprint) "
    "VALUES (:id, :entity_id, CAST(:kind AS discovery_claim_kind), CAST(:payload AS jsonb), "
    "CAST(:pointer AS jsonb), :fingerprint)"
)


@dataclass(frozen=True, slots=True)
class InlineClaim:
    """One inline claim row by id, as the backfill tests read it back."""

    id: uuid.UUID


def ensure_legacy_payload_column(session: Session) -> None:
    """Add the inline ``payload`` column to the test schema, inside the test transaction only."""
    session.execute(text(LEGACY_PAYLOAD_COLUMN_SQL))


def add_inline_claim(
    session: Session,
    *,
    kind: DiscoveryClaimKind,
    payload: dict[str, object],
    pointer: dict[str, object] | None = None,
) -> InlineClaim:
    """Insert one claim whose payload sits in the inline column, with ``pointer`` or with none."""
    ensure_legacy_payload_column(session)
    catalogue = _catalogue(session, external_id=f"svc-{uuid.uuid4().hex[:8]}")
    entity = DiscoveryEntity(
        catalogue_service_id=catalogue.id, canonical_url=f"https://example.test/{uuid.uuid4().hex[:10]}"
    )
    session.add(entity)
    session.flush()
    claim_id = uuid.uuid4()
    session.execute(
        INSERT_INLINE_CLAIM_SQL,
        {
            "id": claim_id,
            "entity_id": entity.id,
            "kind": kind.value,
            "payload": json.dumps(payload),
            "pointer": None if pointer is None else json.dumps(pointer),
            "fingerprint": uuid.uuid4().hex * 2,
        },
    )
    return InlineClaim(id=claim_id)


def add_metadata_claim(session: Session) -> InlineClaim:
    """Insert one metadata claim whose payload sits in the row and whose pointer is empty."""
    return add_inline_claim(session, kind=DiscoveryClaimKind.METADATA, payload={"kurztext": "Kurztext"})


def add_metadata_claims(session: Session, count: int) -> list[InlineClaim]:
    """Insert ``count`` metadata claims with no pointer, sorted by id."""
    return sorted((add_metadata_claim(session) for _ in range(count)), key=lambda claim: claim.id)


def claim_storage_key(session: Session, claim_id: uuid.UUID) -> str | None:
    """Return the storage key of the claim's payload pointer as the database holds it now."""
    return session.scalar(
        select(DiscoveryClaim.payload_pointer["storage_key"].as_string()).where(DiscoveryClaim.id == claim_id)
    )
