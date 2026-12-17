"""Catalogue upsert policy: validate, put the source payloads to the object store, then insert or update the row."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from pydantic import JsonValue, TypeAdapter
from sqlalchemy.exc import IntegrityError

from app.features.discovery.domain.errors import UnknownJurisdictionError
from app.features.discovery.domain.pipeline import PipelineStage
from app.features.discovery.domain.steckbrief_key import steckbrief_key
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.repositories.db_errors import is_jurisdiction_foreign_key_violation
from app.models.discovery import CatalogueService
from app.schema.discovery.machine import CatalogueBatchItem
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


class CatalogueUpsertService:
    """Insert or update catalogue rows, recovering from lost races."""

    def __init__(self, repository: DiscoveryRepository, object_store: ObjectStore | None = None) -> None:
        """Bind the service to ``repository`` and to the object store that holds the source payloads."""
        self._repo = repository
        self._object_store = object_store

    def upsert(self, item: CatalogueBatchItem) -> tuple[CatalogueService, bool]:
        """Insert or update a catalogue row; return the row and whether it was created."""
        existing = self._find(item)
        row_id = uuid.uuid4() if existing is None else existing.id
        pointers = self._put_payloads(item, row_id, existing)
        if existing is not None:
            return self._apply_fields(existing, item, pointers), False
        row = _new_row(item, row_id, pointers)
        try:
            self._repo.add_catalogue(row)
        except IntegrityError as exc:
            return self._recover_insert(exc, item, pointers)
        return row, True

    def source_record(self, row: CatalogueService) -> dict[str, object]:
        """Return the row's source record: the blob behind its pointer, or the column for a row without one."""
        pointer = stored_raw_payload_pointer(row)
        if pointer is None:
            return row.raw_payload
        return _JSON_OBJECT.validate_python(StaticContentStore(self._object_store).get_json(pointer))

    def _find(self, item: CatalogueBatchItem) -> CatalogueService | None:
        return self._repo.get_catalogue_by_source_external_id(source=item.source, external_id=item.external_id)

    def _put_payloads(
        self, item: CatalogueBatchItem, row_id: uuid.UUID, existing: CatalogueService | None
    ) -> _Pointers:
        """Put each blob whose bytes changed and return the pointers; raises before any row changes when the store refuses."""
        store = StaticContentStore(self._object_store)
        payload = canonical_json(_JSON_VALUE.validate_python(item.raw_payload))
        payload_pointer = _put_unless_unchanged(
            store, PAYLOAD_KIND, row_id, payload, _stored_or_none(existing, stored_raw_payload_pointer)
        )
        description_pointer = None
        if item.description_i18n is not None:
            description = canonical_json(_JSON_VALUE.validate_python(item.description_i18n))
            description_pointer = _put_unless_unchanged(
                store, DESCRIPTION_KIND, row_id, description, _stored_or_none(existing, stored_description_pointer)
            )
        return _Pointers(payload=payload_pointer, description=description_pointer)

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


def _put_unless_unchanged(
    store: StaticContentStore,
    kind: str,
    row_id: uuid.UUID,
    body: bytes,
    current: StaticContentPointer | None,
) -> StaticContentPointer:
    """Return ``current`` when ``body`` hashes to it, so an unchanged payload makes no put; otherwise put ``body``."""
    if current is not None and current.content_sha256 == content_sha256(body):
        return current
    return store.put_bytes(kind, str(row_id), body)


def stored_raw_payload_pointer(row: CatalogueService) -> StaticContentPointer | None:
    """Return the pointer to the row's source record, or ``None`` for a row that has no pointer yet."""
    return _pointer(row.raw_payload_storage_key, row.raw_payload_sha256, row.raw_payload_size_bytes)


def stored_description_pointer(row: CatalogueService) -> StaticContentPointer | None:
    """Return the pointer to the row's source description, or ``None`` when it has none."""
    return _pointer(row.description_storage_key, row.description_sha256, row.description_size_bytes)


def _stored_or_none(
    row: CatalogueService | None, read: Callable[[CatalogueService], StaticContentPointer | None]
) -> StaticContentPointer | None:
    return None if row is None else read(row)


def _pointer(storage_key: str | None, digest: str | None, size: int | None) -> StaticContentPointer | None:
    if storage_key is None or digest is None or size is None:
        return None
    return StaticContentPointer(storage_key=storage_key, content_sha256=digest, size_bytes=size)


def _copy_fields(row: CatalogueService, item: CatalogueBatchItem, pointers: _Pointers) -> None:
    row.jurisdiction_id = item.jurisdiction_id
    row.title_i18n = item.title_i18n
    row.description_i18n = item.description_i18n
    row.portal_url = item.portal_url
    row.raw_payload = item.raw_payload
    row.steckbrief_key = steckbrief_key(item.raw_payload)
    row.raw_payload_storage_key = pointers.payload.storage_key
    row.raw_payload_sha256 = pointers.payload.content_sha256
    row.raw_payload_size_bytes = pointers.payload.size_bytes
    description = pointers.description
    row.description_storage_key = None if description is None else description.storage_key
    row.description_sha256 = None if description is None else description.content_sha256
    row.description_size_bytes = None if description is None else description.size_bytes


def _new_row(item: CatalogueBatchItem, row_id: uuid.UUID, pointers: _Pointers) -> CatalogueService:
    description = pointers.description
    return CatalogueService(
        id=row_id,
        source=item.source,
        external_id=item.external_id,
        jurisdiction_id=item.jurisdiction_id,
        title_i18n=item.title_i18n,
        description_i18n=item.description_i18n,
        portal_url=item.portal_url,
        raw_payload=item.raw_payload,
        steckbrief_key=steckbrief_key(item.raw_payload),
        raw_payload_storage_key=pointers.payload.storage_key,
        raw_payload_sha256=pointers.payload.content_sha256,
        raw_payload_size_bytes=pointers.payload.size_bytes,
        description_storage_key=None if description is None else description.storage_key,
        description_sha256=None if description is None else description.content_sha256,
        description_size_bytes=None if description is None else description.size_bytes,
        pipeline_stage=PipelineStage.T0.value,
    )
