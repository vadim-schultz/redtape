"""Backfill the excerpt bundle of each candidate that has mentions or edges (S6)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Final

from app.features.discovery.domain.excerpt_bundle import EXCERPT_BUNDLE_KIND, bundle_body
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.excerpt_stored import stored_texts
from app.models.discovery import DiscoveryCandidateEdge, DiscoveryCandidateMention, DiscoveryDocumentCandidate
from app.shared.static_content import StaticContentStore
from sqlalchemy import exists, or_
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from scripts.backfill_common import ColumnSource, PointerColumns, run_cli

DESCRIPTION: Final = "Backfill the excerpt bundle of each candidate that has mentions or edges (S6)."


def _write_bundle(session: Session, blobs: StaticContentStore, candidate_id: uuid.UUID) -> None:
    """Put the excerpts of ``candidate_id`` as one bundle, then point the candidate at it."""
    candidate = session.get(DiscoveryDocumentCandidate, candidate_id, with_for_update=True, populate_existing=True)
    if candidate is None or candidate.excerpt_bundle_storage_key is not None:
        return
    texts = stored_texts(DiscoveryRepository(session), candidate.id)
    entity = f"{candidate.jurisdiction_id}/{candidate.key}"
    pointer = blobs.put_json(EXCERPT_BUNDLE_KIND, entity, bundle_body(texts))
    candidate.set_excerpt_bundle_pointer(pointer)


def _has_excerpts() -> ColumnElement[bool]:
    """Return the condition that the candidate has a mention or an edge at either end."""
    return or_(
        exists().where(DiscoveryCandidateMention.candidate_id == DiscoveryDocumentCandidate.id),
        exists().where(DiscoveryCandidateEdge.parent_candidate_id == DiscoveryDocumentCandidate.id),
        exists().where(DiscoveryCandidateEdge.required_candidate_id == DiscoveryDocumentCandidate.id),
    )


SOURCE = ColumnSource(
    name="discovery_document_candidate.excerpt_bundle",
    id_column=DiscoveryDocumentCandidate.id,
    pending=DiscoveryDocumentCandidate.excerpt_bundle_storage_key.is_(None) & _has_excerpts(),
    pointer=PointerColumns(
        DiscoveryDocumentCandidate.excerpt_bundle_storage_key, DiscoveryDocumentCandidate.excerpt_bundle_sha256
    ),
    writer=_write_bundle,
)
SOURCES: Final[tuple[ColumnSource, ...]] = (SOURCE,)


def main(argv: Sequence[str] | None = None) -> int:
    """Backfill the excerpt bundles and print one line."""
    return run_cli(argv, DESCRIPTION, SOURCES)


if __name__ == "__main__":
    raise SystemExit(main())
