"""Item page schemas: the needs, the used-for lines and the services of a registry item, and the used-for route (D3a)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schema.items.level import SourceLevel

EntryKind = Literal["requirement", "form"]
"""The kind of an entry: a requirement of a service, or a form that it links."""
ItemKind = Literal["document", "task"]
"""The kind of a registry item: a document, or a task that the user carries out."""
MAX_USED_FOR = 50
"""The used-for lines that the item page holds; the route serves the rest."""


class ItemEvidenceTranslation(BaseModel):
    """The stored translation of one German evidence line; a field is ``None`` when its German text has none."""

    text: str
    condition: str | None = None
    service_title: str | None = None


class ItemEvidence(BaseModel):
    """One German entry text as one service states it: its level, its service and its source links."""

    text: str
    condition: str | None = None
    level: SourceLevel
    service_title: str
    source_url: str | None = None
    form_url: str | None = None
    translation: ItemEvidenceTranslation | None = None


class ItemLine(BaseModel):
    """One line of an item page: a need or a use, with one evidence for each level that states it."""

    title: str
    item_id: UUID | None = None
    entry_kind: EntryKind
    levels: list[SourceLevel] = Field(min_length=1)
    evidence: list[ItemEvidence] = Field(min_length=1)
    service_count: int = Field(ge=1)


class ItemService(BaseModel):
    """One catalogue service that an item names, with its level and its public source link."""

    title: str
    level: SourceLevel
    source_url: str | None = None
    title_translated: str | None = None


class ItemPage(BaseModel):
    """The item page of a registry document: what it needs, what it is used for, and the services behind it."""

    kind: ItemKind
    needs: list[ItemLine] = Field(default_factory=list)
    used_for: list[ItemLine] = Field(default_factory=list, max_length=MAX_USED_FOR)
    used_for_total: int = Field(ge=0)
    services: list[ItemService] = Field(default_factory=list)


class UsedForPage(BaseModel):
    """One window of the used-for lines of an item, and the number of lines that exist."""

    lines: list[ItemLine]
    total: int = Field(ge=0)
