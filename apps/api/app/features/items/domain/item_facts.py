"""The facts that the item page reads: a service, an entry occurrence, a link target and the group of a use (D3a)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from app.schema.items.level import SourceLevel
from app.schema.items.page import EntryKind


@dataclass(frozen=True, slots=True)
class ServiceFact:
    """One catalogue service of an item: its id, its external id, its German title, its portal and its level."""

    service_id: uuid.UUID
    external_id: str
    title: str
    portal_url: str | None
    level: SourceLevel


@dataclass(frozen=True, slots=True)
class Occurrence:
    """One entry text as one service states it, with the fields that a line's evidence reads."""

    service: ServiceFact
    entry_kind: EntryKind
    text: str
    condition: str | None
    url: str | None


@dataclass(frozen=True, slots=True)
class LinkTarget:
    """One item that an entry text links to, with its id and its German name."""

    item_id: uuid.UUID
    name: str


@dataclass(frozen=True, slots=True)
class EntryFact:
    """One entry of a service with the items that its text links to."""

    occurrence: Occurrence
    targets: tuple[LinkTarget, ...]


@dataclass(frozen=True, slots=True)
class UseKey:
    """The group of a used-for line: the using item, or the title of a service that has no item."""

    title: str
    item_id: uuid.UUID | None
    entry_kind: EntryKind
    service_title: str | None


@dataclass(slots=True)
class LineGroup:
    """The title, the item, the entry kind and the occurrences that one line gathers."""

    title: str
    item_id: uuid.UUID | None
    entry_kind: EntryKind
    occurrences: list[Occurrence] = field(default_factory=list)
