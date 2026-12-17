"""Plan and delete orphan static blobs: the blobs no pointer row references, once they are past the grace period.

Without ``--apply`` the run prints the plan and deletes nothing. The plan needs the bucket listing. The object store
port has no list operation, so the run stops before it reads the pointer rows (S11 open question O-1).
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Final

from app.db import SessionLocal
from app.models.discovery import CatalogueService, DiscoveryArtifact
from app.models.snapshot_translation import SnapshotTranslation
from app.models.translation import CandidateTranslation
from app.shared.object_store.provider import require_object_store
from app.shared.static_content.sweep import StoredObject, SweepPlan, delete_orphans, plan_orphans
from sqlalchemy import exists, select
from sqlalchemy.orm import InstrumentedAttribute, Session

REFERENCE_BATCH_SIZE: Final = 1000
"""Pointer rows read per query when the reference set is collected."""

_FIRST_KEY: Final = ""
"""Sorts before every storage key, so the first page needs no special case."""


@dataclass(frozen=True, slots=True)
class PointerSource:
    """One table that holds pointers to static blobs, and whether its bytes can be fetched again."""

    name: str
    storage_key: InstrumentedAttribute[str] | InstrumentedAttribute[str | None]
    refetchable: bool


POINTER_SOURCES: Final[tuple[PointerSource, ...]] = (
    PointerSource("candidate_translation", CandidateTranslation.storage_key, refetchable=True),
    PointerSource("snapshot_translation", SnapshotTranslation.storage_key, refetchable=True),
    PointerSource("discovery_artifact", DiscoveryArtifact.storage_key, refetchable=False),
    PointerSource("catalogue_raw_payload", CatalogueService.raw_payload_storage_key, refetchable=False),
    PointerSource("catalogue_description", CatalogueService.description_storage_key, refetchable=False),
)
"""Every pointer column that holds a storage key today. S3 to S7 add their pointer columns here."""


def _page_keys(session: Session, source: PointerSource, after: str, limit: int) -> list[str]:
    """Return up to ``limit`` storage keys of ``source`` that sort after ``after``.

    The key is the cursor: the composite primary keys of these tables cannot page by one column, and a key that
    repeats across rows only repeats an entry of the reference set.
    """
    column = source.storage_key
    stmt = select(column).where(column > after, column.is_not(None)).order_by(column).limit(limit)
    return [key for key in session.scalars(stmt) if key is not None]


def is_referenced(session: Session, key: str) -> bool:
    """Return whether any pointer column of ``POINTER_SOURCES`` holds ``key`` at the time of the call."""
    return any(session.scalar(select(exists().where(source.storage_key == key))) for source in POINTER_SOURCES)


def iter_reference_batches(
    session: Session, sources: Sequence[PointerSource], *, batch_size: int = REFERENCE_BATCH_SIZE
) -> Iterator[list[str]]:
    """Yield the storage keys of ``sources`` batch by batch, keyset-paged on the key itself."""
    for source in sources:
        after = _FIRST_KEY
        while True:
            page = _page_keys(session, source, after, batch_size)
            if page:
                yield page
            if len(page) < batch_size:
                break
            after = page[-1]


def collect_references(session: Session, sources: Sequence[PointerSource]) -> set[str]:
    """Return every storage key that a pointer row of ``sources`` references."""
    return {key for batch in iter_reference_batches(session, sources) for key in batch}


def _listing() -> list[StoredObject]:
    """Return the bucket listing. The object store port has no list operation yet, so this stops the run."""
    raise SystemExit(
        "sweep: no bucket listing source. The object store port has no list operation; "
        "S11 open question O-1 must be decided before the sweep can run."
    )


def format_plan(plan: SweepPlan) -> str:
    """Return the plan as one line: the orphans planned and the objects kept, by reason."""
    return (
        f"orphans planned: {len(plan.orphans)}; kept referenced: {plan.kept_referenced}; kept young: {plan.kept_young}"
    )


MIN_GRACE_DAYS: Final = 1
"""Smallest grace period a sweep may use; it must outlast the time between a blob's put and its pointer commit."""


def _grace_days(text: str) -> int:
    """Parse ``--grace-days``; raise :class:`argparse.ArgumentTypeError` below :data:`MIN_GRACE_DAYS`."""
    days = int(text)
    if days < MIN_GRACE_DAYS:
        raise argparse.ArgumentTypeError(f"must be at least {MIN_GRACE_DAYS} day(s), got {days}")
    return days


def parse_options(argv: Sequence[str] | None) -> tuple[timedelta, bool]:
    """Return the grace period and whether ``--apply`` was given; a grace period below one day is refused."""
    parser = argparse.ArgumentParser(description="Delete unreferenced static blobs past the grace period.")
    parser.add_argument("--grace-days", type=_grace_days, required=True, help="days an unreferenced blob is kept")
    parser.add_argument("--apply", action="store_true", help="delete the planned orphans (default: dry run)")
    args = parser.parse_args(argv)
    return timedelta(days=args.grace_days), bool(args.apply)


def main(argv: Sequence[str] | None = None) -> int:
    """Plan the sweep from the listing and the pointer rows; print it, and delete only with ``--apply``."""
    grace, apply = parse_options(argv)
    listing = _listing()
    with SessionLocal() as session:
        referenced = collect_references(session, POINTER_SOURCES)
        plan = plan_orphans(listing, referenced, now=datetime.now(UTC), grace=grace)
        print(format_plan(plan))
        if apply:
            deleted = delete_orphans(
                require_object_store(),
                plan,
                still_unreferenced=lambda key: not is_referenced(session, key),
            )
            print(f"orphans deleted: {deleted}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
