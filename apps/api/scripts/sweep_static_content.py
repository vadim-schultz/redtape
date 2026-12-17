r"""Plan and delete orphan static blobs that no pointer row references, once they are past the grace period.

The run reads a bucket listing from ``--listing``. The object store port has no list operation, so the sweep never
lists the bucket itself. An operator writes the listing first, with credentials taken from the environment; the file
holds only ``key``, ``size`` and ``last_modified``::

    aws s3api list-objects-v2 --endpoint-url "$OBJECT_STORE_ENDPOINT_URL" --bucket "$OBJECT_STORE_BUCKET" \
        --query 'Contents[].{key: Key, size: Size, last_modified: LastModified}' --output json \\
        | jq -c '(. // [])[]' > listing.jsonl

Set ``AWS_ACCESS_KEY_ID``, ``AWS_SECRET_ACCESS_KEY`` and ``AWS_DEFAULT_REGION=auto`` before the command. Then run the
sweep with the same file: ``python scripts/sweep_static_content.py --grace-days 7 --listing listing.jsonl``.

Without ``--apply`` the run prints the plan and deletes nothing. The listing is read before any pointer row, so a bad
listing line stops the run before a pointer is read or a blob is deleted.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final

from app.db import SessionLocal
from app.models.discovery import CatalogueService, DiscoveryArtifact
from app.models.snapshot_translation import SnapshotTranslation
from app.models.translation import CandidateTranslation
from app.shared.object_store.provider import require_object_store
from app.shared.static_content.sweep import (
    ListingError,
    StoredObject,
    SweepPlan,
    delete_orphans,
    plan_orphans,
    read_listing,
)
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


def format_plan(plan: SweepPlan) -> str:
    """Return the plan as one line: the orphans planned, the static objects kept by reason, and the objects left alone."""
    return (
        f"orphans planned: {len(plan.orphans)}; kept referenced: {plan.kept_referenced}; "
        f"kept young: {plan.kept_young}; outside static kinds: {plan.outside_static_kinds}"
    )


MIN_GRACE_DAYS: Final = 1
"""Smallest grace period a sweep may use; it must outlast the time between a blob's put and its pointer commit."""


def _grace_days(text: str) -> int:
    """Parse ``--grace-days``; raise :class:`argparse.ArgumentTypeError` below :data:`MIN_GRACE_DAYS`."""
    days = int(text)
    if days < MIN_GRACE_DAYS:
        raise argparse.ArgumentTypeError(f"must be at least {MIN_GRACE_DAYS} day(s), got {days}")
    return days


@dataclass(frozen=True, slots=True)
class SweepOptions:
    """The parsed options of one sweep run."""

    grace: timedelta
    apply: bool
    listing: Path


def parse_options(argv: Sequence[str] | None) -> SweepOptions:
    """Return the parsed options. A grace period below one day is refused, and ``--listing`` is required."""
    parser = argparse.ArgumentParser(description="Delete unreferenced static blobs past the grace period.")
    parser.add_argument("--grace-days", type=_grace_days, required=True, help="days an unreferenced blob is kept")
    parser.add_argument("--listing", type=Path, required=True, help="JSON Lines bucket listing (see the docstring)")
    parser.add_argument("--apply", action="store_true", help="delete the planned orphans (default: dry run)")
    args = parser.parse_args(argv)
    return SweepOptions(grace=timedelta(days=args.grace_days), apply=bool(args.apply), listing=args.listing)


def _read_listing_or_exit(path: Path) -> list[StoredObject]:
    """Return the listing at ``path``, or stop the run and say why it cannot be read."""
    try:
        return read_listing(path)
    except (ListingError, OSError) as exc:
        raise SystemExit(f"sweep: {exc}") from exc


def _delete_planned(session: Session, plan: SweepPlan) -> int:
    """Delete each planned orphan that is still unreferenced at its delete, and return how many were deleted."""
    return delete_orphans(
        require_object_store(),
        plan,
        still_unreferenced=lambda key: not is_referenced(session, key),
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Plan the sweep from the listing and the pointer rows; print it, and delete only with ``--apply``."""
    options = parse_options(argv)
    listing = _read_listing_or_exit(options.listing)
    with SessionLocal() as session:
        referenced = collect_references(session, POINTER_SOURCES)
        plan = plan_orphans(listing, referenced, now=datetime.now(UTC), grace=options.grace)
        print(format_plan(plan))
        if options.apply:
            print(f"orphans deleted: {_delete_planned(session, plan)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
