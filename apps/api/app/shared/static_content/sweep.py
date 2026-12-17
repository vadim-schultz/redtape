"""Orphan sweep: plan the deletion of blobs that no pointer references and that are past the grace period."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.shared.object_store import ObjectStore


@dataclass(frozen=True, slots=True)
class StoredObject:
    """One object of a bucket listing: its key and the time it was last written."""

    key: str
    last_modified: datetime


@dataclass(frozen=True, slots=True)
class SweepPlan:
    """The orphans one sweep would delete, and how many objects it keeps and why."""

    orphans: tuple[str, ...]
    kept_referenced: int
    kept_young: int


def plan_orphans(
    listing: Iterable[StoredObject],
    referenced: AbstractSet[str],
    *,
    now: datetime,
    grace: timedelta,
) -> SweepPlan:
    """Return the unreferenced objects written before ``now - grace``, and count the objects that stay."""
    objects = list(listing)
    cutoff = now - grace
    unreferenced = [item for item in objects if item.key not in referenced]
    orphans = tuple(item.key for item in unreferenced if item.last_modified < cutoff)
    return SweepPlan(
        orphans=orphans,
        kept_referenced=len(objects) - len(unreferenced),
        kept_young=len(unreferenced) - len(orphans),
    )


def delete_orphans(
    store: ObjectStore,
    plan: SweepPlan,
    *,
    still_unreferenced: Callable[[str], bool],
) -> int:
    """Delete each orphan of ``plan`` that ``still_unreferenced`` confirms, and return how many were deleted.

    The check runs immediately before each delete, so a pointer committed after the plan keeps its blob.
    """
    deleted = 0
    for key in plan.orphans:
        if still_unreferenced(key):
            store.delete(key)
            deleted += 1
    return deleted
