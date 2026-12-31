"""Machine request and response schemas of the item registry (``/api/v1/discovery/machine/items``)."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

LeikaKey = Annotated[str, StringConstraints(pattern=r"^[0-9]{14}$")]
"""A service key: exactly 14 digits."""
ItemKind = Literal["document", "task"]
"""What an item is: a document to get, or a task to do."""


class RegistryItemIn(BaseModel):
    """One item of a ``PUT``: its name, its kind and the service keys that name it."""

    name: str = Field(min_length=1, max_length=200)
    item_kind: ItemKind
    keys: list[LeikaKey] = Field(default_factory=list)


class RegistryPutRequest(BaseModel):
    """A ``PUT`` of items, and the keys that no item names (recorded with no item)."""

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
    """One registry item."""

    id: UUID
    name: str
    item_kind: ItemKind


class RegistryListResponse(BaseModel):
    """Every registry item."""

    items: list[RegistryItemRead]


class RegistryKeyRead(BaseModel):
    """One service key that has no naming decision, with its German service title."""

    key: LeikaKey
    title: str


class RegistryKeysResponse(BaseModel):
    """One page of undecided keys; ``next_cursor`` is ``None`` after the last page."""

    items: list[RegistryKeyRead]
    next_cursor: LeikaKey | None


TextSha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
"""The SHA-256 of an entry text, in lower-case hex."""
LinkerVersion = Annotated[str, StringConstraints(min_length=1, max_length=64)]
"""A linker version, as ``link-`` plus twelve hex digits."""
DecisionOutcome = Literal["decided", "invalid"]
"""What the linker reached for one entry text: links, or no usable answer."""
ModelName = Annotated[str, StringConstraints(min_length=1, max_length=100)]
"""The name of one Workers AI model."""


class EntryDecisionSummary(BaseModel):
    """The decision of one entry text, without its links: the version, the candidate hash and the outcome."""

    linker_version: LinkerVersion
    candidates_sha256: TextSha256
    outcome: DecisionOutcome
    attempts: int
    link_count: int


class EntryRead(BaseModel):
    """One distinct entry text with the number of services that hold it and its decision, if any."""

    text_sha256: TextSha256
    text: str
    service_count: int
    decision: EntryDecisionSummary | None


class EntriesResponse(BaseModel):
    """One page of distinct entry texts in hash order, the approved linker version and the next cursor."""

    entries: list[EntryRead]
    approved_linker_version: str | None
    next_cursor: TextSha256 | None


class EntryLinkIn(BaseModel):
    """One item that an entry text links to, with the two models that found and confirmed the link."""

    document_id: UUID
    finder_model: ModelName
    confirmer_model: ModelName


class EntryDecisionPutRequest(BaseModel):
    """One decision of an entry text: the linker version, the candidate hash, the outcome and its links."""

    linker_version: LinkerVersion
    candidates_sha256: TextSha256
    outcome: DecisionOutcome
    attempts: int = Field(ge=1, le=3)
    links: list[EntryLinkIn] = Field(default_factory=list, max_length=100)
