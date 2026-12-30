"""``TranslationStore``: translated card text as content-addressed JSON objects behind the ``ObjectStore`` port.

The key is ``translations/v1/{candidate_id}/{locale}/{unit}/{content_sha256}.json``. ``unit`` is ``card`` today and is
the seam for full-document units (open seam O16). Writes happen only in the API; the database keeps the index row.
"""

from __future__ import annotations

import uuid
from collections.abc import Hashable, Mapping
from typing import Final, TypeVar

from pydantic import ValidationError

from app.features.translation.domain.errors import TranslationObjectInvalidError, TranslationObjectMissingError
from app.features.translation.domain.translation_payload import StoredObject, TranslationPayload
from app.shared.object_store import ObjectNotFoundError, ObjectStore
from app.shared.object_store.provider import require_store
from app.shared.static_content import StaticContentStore

_KIND: Final = "translations"
_OWNER = TypeVar("_OWNER", bound=Hashable)


class TranslationStore:
    """Write, read and delete translation objects; an unconfigured object store fails at construction."""

    def __init__(self, store: ObjectStore | None) -> None:
        """Wrap ``store``; raise :class:`ObjectStoreUnavailableError` when it is ``None`` (not configured)."""
        self._store = require_store(store)
        self._static = StaticContentStore(self._store)

    def write(self, candidate_id: uuid.UUID, payload: TranslationPayload) -> StoredObject:
        """Store ``payload`` under its content-addressed key and return the key, hash and size."""
        entity = f"{candidate_id}/{payload.locale}/{payload.unit}"
        pointer = self._static.put_bytes(_KIND, entity, payload.to_canonical_json())
        return StoredObject(
            key=pointer.storage_key,
            content_sha256=pointer.content_sha256,
            size_bytes=pointer.size_bytes,
        )

    def read(self, key: str) -> TranslationPayload:
        """Return the payload at ``key``; raise the typed missing or invalid error when it cannot be read."""
        try:
            body = self._store.get(key)
        except ObjectNotFoundError as err:
            raise TranslationObjectMissingError(key) from err
        try:
            return TranslationPayload.from_json(body)
        except ValidationError as err:
            raise TranslationObjectInvalidError(key) from err

    def delete(self, key: str) -> None:
        """Remove the object at ``key``; a missing key is a no-op."""
        self._store.delete(key)


def read_descriptions(store: ObjectStore | None, pointers: Mapping[_OWNER, str]) -> dict[_OWNER, str]:
    """Return the translated description of each owner, read from the object its storage key names.

    Without pointers no store is touched. A missing or unreadable object raises, so the caller answers 503 (D-43).
    """
    if not pointers:
        return {}
    reader = TranslationStore(store)
    return {owner: reader.read(key).description for owner, key in pointers.items()}
