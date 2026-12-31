"""Row types of the item page reads: the columns that each statement returns (D3a)."""

from __future__ import annotations

import uuid
from typing import Final, NamedTuple

from app.models.jurisdiction import JurisdictionKind
from app.schema.items.page import EntryKind, ItemKind

ITEM_KINDS: Final[dict[str, ItemKind]] = {"document": "document", "task": "task"}
"""The item kinds that the table admits, narrowed to their literal types."""
ENTRY_KINDS: Final[dict[str, EntryKind]] = {"requirement": "requirement", "form": "form"}
"""The entry kinds that the table admits, narrowed to their literal types."""


class EntryRow(NamedTuple):
    """One entry of a service, with one link target of its text when it has one."""

    service_id: uuid.UUID
    position: int
    entry_kind: str
    text: str
    condition: str | None
    url: str | None
    target_id: uuid.UUID | None
    target_name: str | None


class ServiceRow(NamedTuple):
    """One catalogue service with its jurisdiction, in the columns that the item page reads."""

    service_id: uuid.UUID
    external_id: str
    title: str | None
    portal_url: str | None
    kind: JurisdictionKind
    code: str | None


class UseRow(NamedTuple):
    """One use: an entry of another item's service, in the columns of the uses subquery."""

    title: str
    item_id: uuid.UUID | None
    entry_kind: str
    service_title: str | None
    plain_title: str | None
    service_id: uuid.UUID
    external_id: str
    kind: JurisdictionKind
    code: str | None
    portal_url: str | None
    text: str
    condition: str | None
    url: str | None
