"""Wire models of the item registry routes, and the counts one naming run reports (D1, step 8)."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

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


class RegistryItemRead(BaseModel):
    """One registry item: its id, its name and its kind."""

    id: UUID
    name: str
    item_kind: ItemKind


class RegistryListResponse(BaseModel):
    """Every registry item."""

    items: list[RegistryItemRead]


Sha256Hex = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
"""A SHA-256 digest in lower-case hex: an entry text, or the sorted candidate ids of a decision."""
DecisionOutcome = Literal["decided", "invalid"]
"""What the linker reached for one entry text: links, or no usable answer."""


class EntryDecisionRead(BaseModel):
    """The decision of one entry text as the API stores it, without its links."""

    linker_version: str
    candidates_sha256: Sha256Hex
    outcome: DecisionOutcome
    attempts: int
    link_count: int


class EntryRead(BaseModel):
    """One distinct entry text with the number of services that hold it and its decision, if any."""

    text_sha256: Sha256Hex
    text: str
    service_count: int
    decision: EntryDecisionRead | None = None


class EntriesPage(BaseModel):
    """One page of distinct entry texts; ``next_cursor`` is ``None`` after the last page."""

    entries: list[EntryRead]
    approved_linker_version: str | None = None
    next_cursor: Sha256Hex | None = None


class EntryLinkOut(BaseModel):
    """One link of a decision: the item and the two models that found and confirmed it."""

    document_id: UUID
    finder_model: str = Field(min_length=1, max_length=100)
    confirmer_model: str = Field(min_length=1, max_length=100)


class EntryDecisionPut(BaseModel):
    """One decision of an entry text, sent to the API; a link is kept only with a decided reply."""

    linker_version: str = Field(min_length=1, max_length=64)
    candidates_sha256: Sha256Hex
    outcome: DecisionOutcome
    attempts: int = Field(ge=1, le=3)
    links: list[EntryLinkOut] = Field(default_factory=list, max_length=100)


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
    "EntriesPage",
    "EntryDecisionPut",
    "EntryDecisionRead",
    "EntryLinkOut",
    "EntryRead",
    "LeikaKey",
    "NamingReport",
    "RegistryItemIn",
    "RegistryKeyRead",
    "RegistryKeysResponse",
    "RegistryPutRequest",
    "RegistryPutResponse",
]
