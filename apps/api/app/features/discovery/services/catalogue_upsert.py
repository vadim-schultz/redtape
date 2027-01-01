"""Catalogue upsert policy: validate, put the source payloads to the object store, then insert or update the row."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from pydantic import JsonValue, TypeAdapter
from sqlalchemy.exc import IntegrityError

from app.features.discovery.domain.errors import UnknownJurisdictionError
from app.features.discovery.domain.pipeline import PipelineStage
from app.features.discovery.domain.steckbrief_key import steckbrief_key
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.repositories.db_errors import is_jurisdiction_foreign_key_violation
from app.models.discovery import CatalogueService
from app.schema.discovery.machine import CatalogueBatchItem, CatalogueEntryIn, SourcePathIn
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentPointer, StaticContentStore, canonical_json, content_sha256

PAYLOAD_KIND = "catalogue-payload"
DESCRIPTION_KIND = "catalogue-description"
_JSON_VALUE: TypeAdapter[JsonValue] = TypeAdapter(JsonValue)
_JSON_OBJECT: TypeAdapter[dict[str, object]] = TypeAdapter(dict[str, object])


@dataclass(frozen=True, slots=True)
class _Pointers:
    """The pointers of one row's two blobs; ``description`` is ``None`` when the item has no description."""

    payload: StaticContentPointer
    description: StaticContentPointer | None


class CatalogueEntryWriter(Protocol):
    """Store the entries and the paths of one catalogue row in the caller's transaction (I9, D1)."""

    def store(
        self,
        catalogue_service_id: uuid.UUID,
        entries: Sequence[CatalogueEntryIn] | None,
        source_paths: Sequence[SourcePathIn] | None,
    ) -> None:
        """Replace the stored entries and paths of the row; a ``None`` argument leaves that part as it is."""


class CatalogueUpsertService:
    """Insert or update catalogue rows, recovering from lost races."""

    def __init__(
        self,
        repository: DiscoveryRepository,
        object_store: ObjectStore | None = None,
        entries: CatalogueEntryWriter | None = None,
    ) -> None:
        """Bind the service to ``repository``, to the object store and to the writer of the entries and paths."""
        self._repo = repository
        self._object_store = object_store
        self._entries = entries

    def upsert(self, item: CatalogueBatchItem) -> tuple[CatalogueService, bool]:
        """Insert or update a catalogue row and its entries; return the row and whether it was created."""
        row, created = self._upsert_row(item)
        self._store_entries(row, item)
        return row, created

    def _store_entries(self, row: CatalogueService, item: CatalogueBatchItem) -> None:
        """Hand the entries and paths to the writer; without one, only a row that sends none is accepted."""
        if self._entries is not None:
            self._entries.store(row.id, item.entries, item.source_paths)
            return
        if item.entries is not None or item.source_paths is not None:
            raise ValueError("a catalogue upsert with entries or paths needs an entry writer")

    def _upsert_row(self, item: CatalogueBatchItem) -> tuple[CatalogueService, bool]:
        existing = self._find(item)
        row_id = uuid.uuid4() if existing is None else existing.id
        pointers = self._put_payloads(item, row_id, existing)
        if existing is not None:
            return self._apply_fields(existing, item, pointers), False
        row = _new_row(item, row_id)
        _copy_fields(row, item, pointers)
        try:
            self._repo.add_catalogue(row)
        except IntegrityError as exc:
            return self._recover_insert(exc, item, pointers)
        return row, True

    def source_record(self, row: CatalogueService) -> dict[str, object]:
        """Return the row's source record from the blob behind its pointer; a row without a pointer has ``{}``.

        A pointer whose blob is missing raises ``ObjectNotFoundError``, and an unconfigured store raises
        ``ObjectStoreUnavailableError``, so a caller never decides from an empty record (S14).
        """
        pointer = stored_raw_payload_pointer(row)
        if pointer is None:
            return {}
        return _JSON_OBJECT.validate_python(StaticContentStore(self._object_store).get_json(pointer))

    def _find(self, item: CatalogueBatchItem) -> CatalogueService | None:
        return self._repo.get_catalogue_by_source_external_id(source=item.source, external_id=item.external_id)

    def _put_payloads(
        self, item: CatalogueBatchItem, row_id: uuid.UUID, existing: CatalogueService | None
    ) -> _Pointers:
        """Put each changed blob and return the pointers; raise before any row changes when the store refuses."""
        writer = _BlobWriter(StaticContentStore(self._object_store), row_id)
        payload = writer.put(
            PAYLOAD_KIND,
            canonical_json(_JSON_VALUE.validate_python(item.raw_payload)),
            None if existing is None else stored_raw_payload_pointer(existing),
        )
        return _Pointers(payload=payload, description=_put_description(writer, item, existing))

    def _recover_insert(
        self, exc: IntegrityError, item: CatalogueBatchItem, pointers: _Pointers
    ) -> tuple[CatalogueService, bool]:
        self._reject_unknown_jurisdiction(exc, item)
        raced = self._find(item)
        if raced is None:
            raise exc
        return self._apply_fields(raced, item, pointers), False

    def _apply_fields(self, row: CatalogueService, item: CatalogueBatchItem, pointers: _Pointers) -> CatalogueService:
        _copy_fields(row, item, pointers)
        try:
            self._repo.flush()
        except IntegrityError as exc:
            self._reject_unknown_jurisdiction(exc, item)
            raise
        return row

    def _reject_unknown_jurisdiction(self, exc: IntegrityError, item: CatalogueBatchItem) -> None:
        self._repo.rollback()
        if is_jurisdiction_foreign_key_violation(exc):
            raise UnknownJurisdictionError(item.jurisdiction_id) from exc


@dataclass(frozen=True, slots=True)
class _BlobWriter:
    """Puts the blobs of one row; a body that hashes to the row's current pointer makes no put."""

    store: StaticContentStore
    row_id: uuid.UUID

    def put(self, kind: str, body: bytes, current: StaticContentPointer | None) -> StaticContentPointer:
        """Return ``current`` when ``body`` hashes to it; otherwise put ``body`` and return the new pointer."""
        if current is not None and current.content_sha256 == content_sha256(body):
            return current
        return self.store.put_bytes(kind, str(self.row_id), body)


def _put_description(
    writer: _BlobWriter, item: CatalogueBatchItem, existing: CatalogueService | None
) -> StaticContentPointer | None:
    if item.description_i18n is None:
        return None
    return writer.put(
        DESCRIPTION_KIND,
        canonical_json(_JSON_VALUE.validate_python(item.description_i18n)),
        None if existing is None else stored_description_pointer(existing),
    )


def stored_raw_payload_pointer(row: CatalogueService) -> StaticContentPointer | None:
    """Return the pointer to the row's source record, or ``None`` for a row that has no pointer yet."""
    return _pointer(row.raw_payload_storage_key, row.raw_payload_sha256, row.raw_payload_size_bytes)


def stored_description_pointer(row: CatalogueService) -> StaticContentPointer | None:
    """Return the pointer to the row's source description, or ``None`` when it has none."""
    return _pointer(row.description_storage_key, row.description_sha256, row.description_size_bytes)


def _pointer(storage_key: str | None, digest: str | None, size: int | None) -> StaticContentPointer | None:
    if storage_key is None or digest is None or size is None:
        return None
    return StaticContentPointer(storage_key=storage_key, content_sha256=digest, size_bytes=size)


def _copy_fields(row: CatalogueService, item: CatalogueBatchItem, pointers: _Pointers) -> None:
    row.jurisdiction_id = item.jurisdiction_id
    row.title_i18n = item.title_i18n
    row.portal_url = item.portal_url
    row.steckbrief_key = steckbrief_key(item.raw_payload)
    (row.raw_payload_storage_key, row.raw_payload_sha256, row.raw_payload_size_bytes) = _pointer_columns(
        pointers.payload
    )
    (row.description_storage_key, row.description_sha256, row.description_size_bytes) = _pointer_columns(
        pointers.description
    )


def _pointer_columns(pointer: StaticContentPointer | None) -> tuple[str | None, str | None, int | None]:
    """Return the storage key, content hash and size that a pointer row stores, or three ``None`` values."""
    if pointer is None:
        return None, None, None
    return pointer.storage_key, pointer.content_sha256, pointer.size_bytes


def _new_row(item: CatalogueBatchItem, row_id: uuid.UUID) -> CatalogueService:
    """Return a transient row that carries the identity and the first stage; the fields follow in ``_copy_fields``."""
    return CatalogueService(
        id=row_id,
        source=item.source,
        external_id=item.external_id,
        pipeline_stage=PipelineStage.T0.value,
    )
