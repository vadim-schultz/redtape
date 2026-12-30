"""Backfill the excerpt bundle of each candidate that has mentions or edges (S6)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Final

from app.models.discovery import DiscoveryCandidateEdge, DiscoveryCandidateMention, DiscoveryDocumentCandidate
from app.shared.static_content import StaticContentStore
from sqlalchemy import exists, or_
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from scripts.backfill_common import ColumnSource, PointerColumns, run_cli

DESCRIPTION: Final = "Backfill the excerpt bundle of each candidate that has mentions or edges (S6)."


class ExcerptSourceDroppedError(RuntimeError):
    """The inline excerpt columns that this backfill seeds from are dropped by the S14 contract."""


def _write_bundle(session: Session, blobs: StaticContentStore, candidate_id: uuid.UUID) -> None:
    """Refuse to seed a bundle: S14 dropped the inline excerpt columns this backfill read, so no source is left.

    A candidate without a bundle keeps its pointer NULL and is reported, never given an empty bundle.
    """
    candidate = session.get(DiscoveryDocumentCandidate, candidate_id, with_for_update=True, populate_existing=True)
    if candidate is None or candidate.excerpt_bundle_storage_key is not None:
        return
    raise ExcerptSourceDroppedError(
        f"candidate {candidate_id} has no excerpt bundle and no inline source is left (S14)"
    )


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
