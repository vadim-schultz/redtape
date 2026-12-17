"""Orphan sweep: plan the deletion of blobs that no pointer references and that are past the grace period."""

from __future__ import annotations

from collections.abc import Iterable
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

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


class Verdict(StrEnum):
    """What the sweep does with one listed object."""

    REFERENCED = "referenced"
    YOUNG = "young"
    ORPHAN = "orphan"


def _verdict(item: StoredObject, referenced: AbstractSet[str], cutoff: datetime) -> Verdict:
    """Return the verdict for ``item``: a pointer keeps it, the grace period keeps it, otherwise it is an orphan."""
    if item.key in referenced:
        return Verdict.REFERENCED
    if item.last_modified < cutoff:
        return Verdict.ORPHAN
    return Verdict.YOUNG


def plan_orphans(
    listing: Iterable[StoredObject],
    referenced: AbstractSet[str],
    *,
    now: datetime,
    grace: timedelta,
) -> SweepPlan:
    """Return the unreferenced objects written before ``now - grace``, and count the objects that stay."""
    cutoff = now - grace
    verdicts = [(item.key, _verdict(item, referenced, cutoff)) for item in listing]
    return SweepPlan(
        orphans=tuple(key for key, verdict in verdicts if verdict is Verdict.ORPHAN),
        kept_referenced=sum(verdict is Verdict.REFERENCED for _, verdict in verdicts),
        kept_young=sum(verdict is Verdict.YOUNG for _, verdict in verdicts),
    )


def delete_orphans(store: ObjectStore, plan: SweepPlan) -> int:
    """Delete each orphan of ``plan`` through ``store`` and return how many were deleted."""
    for key in plan.orphans:
        store.delete(key)
    return len(plan.orphans)
