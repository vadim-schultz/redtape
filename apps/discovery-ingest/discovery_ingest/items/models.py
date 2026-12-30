"""Wire models of the item registry routes, and the counts one naming run reports (D1, step 8)."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from discovery_ingest.items.rules import ItemKind

LeikaKey = Annotated[str, StringConstraints(pattern=r"^[0-9]{14}$")]
"""A service key: exactly 14 digits."""
MAX_NAME_LENGTH = 200


class RegistryKeyRead(BaseModel):
    """One undecided service key with its German service title."""

    key: LeikaKey
    title: str


class RegistryKeysResponse(BaseModel):
    """One page of undecided keys; ``next_cursor`` is ``None`` after the last page."""

    items: list[RegistryKeyRead]
    next_cursor: LeikaKey | None = None


class RegistryItemIn(BaseModel):
    """One item of a ``PUT``: its name, its kind and the service keys that name it."""

    name: str = Field(min_length=1, max_length=MAX_NAME_LENGTH)
    item_kind: ItemKind
    keys: list[LeikaKey] = Field(default_factory=list)


class RegistryPutRequest(BaseModel):
    """A ``PUT`` of items, and the keys that no item names."""

    items: list[RegistryItemIn] = Field(default_factory=list, max_length=500)
    unnamed_keys: list[LeikaKey] = Field(default_factory=list, max_length=1000)


class RegistryPutResponse(BaseModel):
    """What one ``PUT`` created, found and assigned, and what it refused or left in conflict."""

    created: int
    existing: int
    keys_assigned: int
    keys_unnamed: int
    refused: list[str]
    conflicts: list[LeikaKey]


class NamingReport(BaseModel):
    """The counts that one ``items name`` run prints as its JSON report."""

    keys_seen: int = 0
    keys_without_kind: int = 0
    keys_unnamed: int = 0
    names_refused: int = 0
    conflicts: int = 0
    items_sent: int = 0
    batches_failed: int = 0


__all__ = [
    "LeikaKey",
    "NamingReport",
    "RegistryItemIn",
    "RegistryKeyRead",
    "RegistryKeysResponse",
    "RegistryPutRequest",
    "RegistryPutResponse",
]
