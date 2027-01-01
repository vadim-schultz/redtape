"""Pure rules of the item description: the input hash, the excerpt order and the excerpt cut (D3a, step 2)."""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final

from app.schema.items.description import MAX_EXCERPT_CHARS, MAX_EXCERPTS
from app.schema.items.level import COUNTRY_LEVEL
from app.shared.static_content import StaticContentPointer

DESCRIPTION_ORIGIN: Final = "item-description-v1"
"""The prompt and rule version that writes an item description; a stored description names it."""


@dataclass(frozen=True, slots=True)
class DescriptionInput:
    """One input of an item description: its digest for the hash, its excerpt order, and its text or its text pointer.

    ``order`` is ``(not federal, level, external id)`` for a service and ``(True, "", digest)`` for an entry.
    A service input reads its German text from ``pointer``; an entry input carries its text in ``text``.
    """

    digest: str
    order: tuple[bool, str, str]
    text: str | None = None
    pointer: StaticContentPointer | None = None


def input_hash(name: str, digests: Iterable[str]) -> str:
    """Return the SHA-256 of the origin, the name and the sorted digests, so the order of the inputs moves nothing."""
    body = json.dumps([DESCRIPTION_ORIGIN, name, *sorted(digests)], ensure_ascii=False)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def ordered(inputs: Iterable[DescriptionInput]) -> list[DescriptionInput]:
    """Return the inputs in excerpt order: the federal text first, then the states by code, then by external id."""
    return sorted(inputs, key=lambda item: item.order)


def excerpts_of(texts: Iterable[str]) -> list[str]:
    """Return the distinct non-blank ``texts`` in order, each cut to the excerpt length, at most the excerpt count."""
    cut = (text.strip()[:MAX_EXCERPT_CHARS] for text in texts)
    distinct = dict.fromkeys(text for text in cut if text)
    return list(distinct)[:MAX_EXCERPTS]


@dataclass(frozen=True, slots=True)
class ItemRow:
    """A registry item of a page: its id, its German name, and the input hash its stored description holds."""

    document_id: uuid.UUID
    name: str
    summary_input_hash: str | None


@dataclass(frozen=True, slots=True)
class ServiceRow:
    """One catalogue service that a key of an item names; ``digest`` is ``None`` when the service has no description."""

    document_id: uuid.UUID
    external_id: str | None
    digest: str | None
    pointer: StaticContentPointer | None
    level: str | None


@dataclass(frozen=True, slots=True)
class EntryRow:
    """One distinct entry text that links to an item."""

    document_id: uuid.UUID
    text_sha256: str
    text: str


def service_input(row: ServiceRow) -> DescriptionInput:
    """Return the input of a service: its digest, its order by level and external id, and its text pointer."""
    if row.digest is None or row.level is None or row.external_id is None:
        raise ValueError("a service without a description, a level or an external id is no input of a description")
    return DescriptionInput(
        digest=row.digest,
        order=(row.level != COUNTRY_LEVEL, row.level, row.external_id),
        pointer=row.pointer,
    )


def entry_input(row: EntryRow) -> DescriptionInput:
    """Return the input of a linked entry: its text hash, which orders it after the services, and its text."""
    return DescriptionInput(digest=row.text_sha256, order=(True, "", row.text_sha256), text=row.text)
