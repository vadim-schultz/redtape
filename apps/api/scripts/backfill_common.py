"""What the backfill scripts share: the database headroom check, the stop reasons and the resumable row walk."""

from __future__ import annotations

import enum
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from app.features.discovery.services.database_headroom import SOFT_LIMIT_DETAIL, DatabaseSoftLimitError
from app.shared.static_content import StaticContentStore
from sqlalchemy.orm import InstrumentedAttribute, Session
from sqlalchemy.sql.elements import ColumnElement

DEFAULT_BATCH_SIZE = 200


class Headroom(Protocol):
    """Whatever can say the database has room for more writes."""

    def ensure_room(self) -> None:
        """Raise :class:`DatabaseSoftLimitError` when the database is at its soft limit."""


class StopReason(enum.StrEnum):
    """Why a run ended."""

    FINISHED = "finished"
    DB_LIMIT = SOFT_LIMIT_DETAIL
    STORE_UNAVAILABLE = "object_store_unavailable"


def room_stop(headroom: Headroom) -> StopReason | None:
    """Return :attr:`StopReason.DB_LIMIT` when the database is at its soft limit, ``None`` when there is room."""
    try:
        headroom.ensure_room()
    except DatabaseSoftLimitError:
        return StopReason.DB_LIMIT
    return None


RowWriter = Callable[[Session, StaticContentStore, uuid.UUID], None]
"""Writes the blob and the pointer of one row; it runs inside the walk's batch."""


@dataclass(frozen=True, slots=True)
class PointerColumns:
    """The columns of one pointer: the storage key and the SHA-256 of the blob."""

    storage_key: ColumnElement[str | None]
    sha256: ColumnElement[str | None]


@dataclass(frozen=True, slots=True)
class ColumnSource:
    """One moved column: the rows that still lack its pointer, the id that pages them, its pointer and its writer."""

    name: str
    id_column: InstrumentedAttribute[uuid.UUID] | ColumnElement[uuid.UUID]
    pending: ColumnElement[bool]
    pointer: PointerColumns
    writer: RowWriter


@dataclass(frozen=True, slots=True)
class WalkOptions:
    """Where to resume, how many rows to commit at once, and whether to count instead of write."""

    after: uuid.UUID | None = None
    batch_size: int = DEFAULT_BATCH_SIZE
    dry_run: bool = False


@dataclass(slots=True)
class WalkReport:
    """Counts of one source's run, where it stopped and the last id it committed."""

    name: str
    pending: int = 0
    processed: int = 0
    last_id: uuid.UUID | None = None
    stopped: StopReason = StopReason.FINISHED


def pending_count(session: Session, source: ColumnSource) -> int:
    """Stub until the green change: counts the rows still without a pointer."""
    return 0


def walk_source(
    session: Session,
    source: ColumnSource,
    store: object,
    options: WalkOptions,
    headroom: Headroom,
) -> WalkReport:
    """Stub until the green change: writes nothing and reports no rows."""
    return WalkReport(source.name, last_id=options.after)


def format_walk(report: WalkReport, *, dry_run: bool) -> str:
    """Stub until the green change: returns no text."""
    return ""
