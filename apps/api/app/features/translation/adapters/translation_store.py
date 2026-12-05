"""``TranslationStore``: translated card text as content-addressed JSON objects behind the ``ObjectStore`` port.

The key is ``translations/v1/{candidate_id}/{locale}/{unit}/{content_sha256}.json``. ``unit`` is ``card`` today and is
the seam for full-document units (open seam O16). Writes happen only in the API; the database keeps the index row.
"""

from __future__ import annotations

import hashlib
import uuid
from typing import Final

from app.features.translation.domain.errors import TranslationObjectMissingError
from app.features.translation.domain.translation_payload import StoredObject, TranslationPayload, object_key
from app.shared.object_store import ObjectNotFoundError, ObjectStore
from app.shared.object_store.provider import require_store

CONTENT_TYPE: Final = "application/json"


class TranslationStore:
    """Write, read and delete translation objects; an unconfigured object store fails at construction."""

    def __init__(self, store: ObjectStore | None) -> None:
        """Wrap ``store``; raise :class:`ObjectStoreUnavailableError` when it is ``None`` (not configured)."""
        self._store = require_store(store)

    def write(self, candidate_id: uuid.UUID, payload: TranslationPayload) -> StoredObject:
        """Store ``payload`` under its content-addressed key and return the key, hash and size."""
        body = payload.to_canonical_json()
        digest = hashlib.sha256(body).hexdigest()
        key = object_key(candidate_id, payload, digest)
        self._store.put(key, body, CONTENT_TYPE)
        return StoredObject(key=key, content_sha256=digest, size_bytes=len(body))

    def read(self, key: str) -> TranslationPayload:
        """Return the payload at ``key``; raise the typed missing or invalid error when it cannot be read."""
        try:
            body = self._store.get(key)
        except ObjectNotFoundError as err:
            raise TranslationObjectMissingError(key) from err
        return TranslationPayload.from_json(body)

    def delete(self, key: str) -> None:
        """Remove the object at ``key``; a missing key is a no-op."""
        self._store.delete(key)
