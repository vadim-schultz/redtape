"""Orphan sweep: plan the deletion of static blobs that no pointer references and that are past the grace period.

The plan reads a bucket listing that an operator writes to a JSON Lines file. The object store port has no list
operation, so the listing never comes through the port.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Final

from pydantic import BaseModel, Field, StrictInt

from app.shared.object_store import ObjectStore

STATIC_KIND_PREFIXES: Final[tuple[str, ...]] = (
    "translations/",
    "catalogue-payload/",
    "catalogue-description/",
    "discovery/",
    "claim-metadata/",
    "document-description/",
    "document-notes/",
    "resolution/",
    "search/",
    "excerpt-bundle/",
)
"""Key prefixes of the static kinds. Only keys under these prefixes are sweep candidates."""


class ListingError(ValueError):
    """A line of a bucket listing that the sweep cannot read. The message names the line."""


class SweepConfigurationError(ValueError):
    """The sweep is configured so that it could delete a live blob: a static prefix has no pointer source."""


@dataclass(frozen=True, slots=True)
class StoredObject:
    """One object of a bucket listing: its key and the time it was last written, in UTC."""

    key: str
    last_modified: datetime


@dataclass(frozen=True, slots=True)
class SweepPlan:
    """The orphans one sweep would delete, the static objects it keeps and why, and the objects outside the static kinds."""

    orphans: tuple[str, ...]
    kept_referenced: int
    kept_young: int
    outside_static_kinds: int


def plan_orphans(
    listing: Iterable[StoredObject],
    referenced: AbstractSet[str],
    *,
    now: datetime,
    grace: timedelta,
) -> SweepPlan:
    """Return the unreferenced static objects written before ``now - grace``, and count the static objects that stay."""
    objects = list(listing)
    static = [item for item in objects if item.key.startswith(STATIC_KIND_PREFIXES)]
    cutoff = now - grace
    unreferenced = [item for item in static if item.key not in referenced]
    orphans = tuple(item.key for item in unreferenced if item.last_modified < cutoff)
    return SweepPlan(
        orphans=orphans,
        kept_referenced=len(static) - len(unreferenced),
        kept_young=len(unreferenced) - len(orphans),
        outside_static_kinds=len(objects) - len(static),
    )


def read_listing(path: Path) -> list[StoredObject]:
    """Return the objects of the JSON Lines listing at ``path``. Blank lines are skipped.

    Raises :class:`ListingError` at the first line that is not a valid listing object.
    """
    with path.open(encoding="utf-8") as handle:
        return [_parse_line(number, line) for number, line in enumerate(handle, start=1) if line.strip()]


class _ListingRecord(BaseModel):
    """One decoded listing line. ``size`` is checked for the format; the sweep does not use it."""

    key: Annotated[str, Field(min_length=1)]
    size: Annotated[StrictInt, Field(ge=0)]
    last_modified: str

    def to_stored(self) -> StoredObject:
        """Return the object this record describes, with ``last_modified`` in UTC."""
        return StoredObject(key=self.key, last_modified=_utc(self.last_modified))


def _parse_line(number: int, line: str) -> StoredObject:
    """Return the object of listing line ``number``, or raise :class:`ListingError` that names the line."""
    try:
        return _ListingRecord.model_validate_json(line).to_stored()
    except ValueError as exc:
        raise ListingError(f"listing line {number}: {exc}") from exc


def _utc(stamp: str) -> datetime:
    """Return ``stamp`` in UTC. An RFC 3339 timestamp must carry an offset."""
    try:
        parsed = datetime.fromisoformat(stamp)
    except ValueError as exc:
        raise ValueError(f"last_modified is not an RFC 3339 timestamp: {stamp!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"last_modified has no UTC offset: {stamp!r}")
    return parsed.astimezone(UTC)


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
