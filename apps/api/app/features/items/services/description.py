"""Use cases of the item description: the due items with their excerpts, and the stored German text (D3a, steps 2 and 3)."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable
from typing import Final, Protocol

from pydantic import TypeAdapter

from app.features.discovery.domain.errors import DiscoveryNotFoundError
from app.features.items.domain.description import (
    DescriptionInput,
    EntryRow,
    ItemRow,
    ServiceRow,
    entry_input,
    excerpts_of,
    input_hash,
    ordered,
    service_input,
)
from app.features.items.repositories.description import DescriptionRepository
from app.models.document import Document
from app.models.search import CANONICAL_LOCALE
from app.schema.items.description import (
    DescriptionDueRead,
    DescriptionPutRequest,
    DescriptionPutResponse,
    DescriptionsDueResponse,
)
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentStore

_TEXT_MAP: Final[TypeAdapter[dict[str, str]]] = TypeAdapter(dict[str, str])
"""The text map of a service description: one German text under its locale key."""


class DescriptionWriter(Protocol):
    """Store one German description of an item with its origin and input hash, and answer whether the row changed."""

    def write(self, document: Document, *, text: str, input_hash: str) -> bool:
        """Return ``True`` when the stored description changed, and ``False`` when it already held ``input_hash``."""


class DescriptionService:
    """Find the registry items whose description is due, read their excerpts, and store a description."""

    def __init__(
        self, repository: DescriptionRepository, object_store: ObjectStore | None, writer: DescriptionWriter
    ) -> None:
        """Bind the service to ``repository`` and ``writer``; the object store is read only for a due item with a text."""
        self._repo = repository
        self._store = object_store
        self._writer = writer
        self._blobs: StaticContentStore | None = None

    def put_description(self, *, document_id: uuid.UUID, body: DescriptionPutRequest) -> DescriptionPutResponse:
        """Store the description of a registry item built from the current inputs; a stale hash writes nothing."""
        document = self._repo.lock_registry_item(document_id)
        if document is None:
            raise DiscoveryNotFoundError("no registry item holds this id")
        if not self._is_current(document, body.input_hash):
            return DescriptionPutResponse(status="stale")
        return self._store_text(document, body)

    def _is_current(self, document: Document, input_hash: str) -> bool:
        """Return whether ``input_hash`` is the hash of the inputs that ``document`` has now."""
        row = ItemRow(document.id, document.title_i18n.get(CANONICAL_LOCALE, ""), document.summary_input_hash)
        return _current_hash(row, self._inputs([row])[row.document_id]) == input_hash

    def _store_text(self, document: Document, body: DescriptionPutRequest) -> DescriptionPutResponse:
        """Write the text through the writer and set its model; an unchanged row keeps its model."""
        if not self._writer.write(document, text=body.description, input_hash=body.input_hash):
            return DescriptionPutResponse(status="unchanged")
        document.summary_model = body.model
        return DescriptionPutResponse(status="stored")

    def due_descriptions(self, *, cursor: uuid.UUID | None, limit: int) -> DescriptionsDueResponse:
        """Return the due items of one page after ``cursor``; ``next_cursor`` is the last id of a full page, else ``None``."""
        page = self._repo.registry_page(after=cursor, limit=limit)
        inputs = self._inputs(page)
        items = [due for row in page if (due := self._due(row, inputs[row.document_id])) is not None]
        next_cursor = str(page[-1].document_id) if len(page) == limit else None
        return DescriptionsDueResponse(items=items, next_cursor=next_cursor)

    def _inputs(self, page: list[ItemRow]) -> dict[uuid.UUID, list[DescriptionInput]]:
        """Return the inputs of each item of ``page``: its service texts, or its linked entries when it has no service key."""
        ids = [row.document_id for row in page]
        service_rows = self._repo.service_rows(ids)
        keyed = {row.document_id for row in service_rows}
        services = _grouped(_service_pairs(service_rows))
        entries = _grouped(_entry_pairs(self._repo.entry_rows(ids)))
        return {item_id: services[item_id] if item_id in keyed else entries[item_id] for item_id in ids}

    def _due(self, row: ItemRow, inputs: list[DescriptionInput]) -> DescriptionDueRead | None:
        """Return the due read of ``row``, or ``None`` when it has no input or its stored hash still holds."""
        digest = _current_hash(row, inputs)
        if digest is None or digest == row.summary_input_hash:
            return None
        return self._read(row, digest, inputs)

    def _read(self, row: ItemRow, digest: str, inputs: list[DescriptionInput]) -> DescriptionDueRead | None:
        """Return the due read with its excerpts, or ``None`` when no input has a text to excerpt."""
        excerpts = excerpts_of(self._texts(inputs))
        if not excerpts:
            return None
        return DescriptionDueRead(document_id=row.document_id, name=row.name, input_hash=digest, excerpts=excerpts)

    def _texts(self, inputs: list[DescriptionInput]) -> list[str]:
        """Return the texts of ``inputs`` in excerpt order; a service text is read from its blob."""
        return [item.text if item.text is not None else self._blob_text(item) for item in ordered(inputs)]

    def _blob_text(self, item: DescriptionInput) -> str:
        """Return the German text behind the pointer of ``item``, or ``""`` when the pointer is missing."""
        if item.pointer is None:
            return ""
        return _TEXT_MAP.validate_python(self._reader().get_json(item.pointer)).get(CANONICAL_LOCALE, "")

    def _reader(self) -> StaticContentStore:
        """Return the blob reader, built on first use; it raises when no object store is configured."""
        if self._blobs is None:
            self._blobs = StaticContentStore(self._store)
        return self._blobs


def _current_hash(row: ItemRow, inputs: list[DescriptionInput]) -> str | None:
    """Return the input hash of ``row`` over ``inputs``, or ``None`` when the item has no input."""
    if not inputs:
        return None
    return input_hash(row.name, (item.digest for item in inputs))


def _service_pairs(rows: list[ServiceRow]) -> Iterable[tuple[uuid.UUID, DescriptionInput]]:
    """Return ``(item, input)`` for each service row that has a description."""
    return [(row.document_id, service_input(row)) for row in rows if row.digest is not None]


def _entry_pairs(rows: list[EntryRow]) -> Iterable[tuple[uuid.UUID, DescriptionInput]]:
    """Return ``(item, input)`` for each linked entry row."""
    return [(row.document_id, entry_input(row)) for row in rows]


def _grouped(pairs: Iterable[tuple[uuid.UUID, DescriptionInput]]) -> defaultdict[uuid.UUID, list[DescriptionInput]]:
    """Return the inputs of each item, an empty list for an item with none."""
    grouped: defaultdict[uuid.UUID, list[DescriptionInput]] = defaultdict(list)
    for item_id, item in pairs:
        grouped[item_id].append(item)
    return grouped
