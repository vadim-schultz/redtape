"""``StaticContentStore``: content-addressed static payloads behind the ``ObjectStore`` port."""

from __future__ import annotations

import json
from typing import Final

from pydantic import JsonValue, TypeAdapter

from app.shared.object_store import ObjectStore
from app.shared.object_store.provider import require_store
from app.shared.static_content.errors import StaticContentInvalidError
from app.shared.static_content.keys import content_sha256, static_key
from app.shared.static_content.pointer import StaticContentPointer
from app.shared.static_content.read_cache import ReadCache

JSON_CONTENT_TYPE: Final = "application/json"
"""Content type of every static payload object."""

_JSON_VALUE: Final[TypeAdapter[JsonValue]] = TypeAdapter(JsonValue)


def canonical_json(payload: JsonValue) -> bytes:
    """Return sorted-key, space-free UTF-8 JSON, so equal payloads share one content hash and one key."""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


class StaticContentStore:
    """Put and get content-addressed objects; an unconfigured object store fails at construction."""

    def __init__(self, store: ObjectStore | None, *, cache: ReadCache | None = None) -> None:
        """Wrap ``store`` with ``cache`` (a fresh one when omitted); raise :class:`ObjectStoreUnavailableError` when ``store`` is ``None``."""
        self._store = require_store(store)
        self._cache = cache if cache is not None else ReadCache()

    def put_bytes(self, kind: str, entity: str, body: bytes) -> StaticContentPointer:
        """Store ``body`` under its content-addressed key and return the pointer."""
        digest = content_sha256(body)
        key = static_key(kind, entity, digest)
        self._store.put(key, body, JSON_CONTENT_TYPE)
        return StaticContentPointer(storage_key=key, content_sha256=digest, size_bytes=len(body))

    def put_json(self, kind: str, entity: str, payload: JsonValue) -> StaticContentPointer:
        """Store ``payload`` as canonical JSON under its content-addressed key and return the pointer."""
        return self.put_bytes(kind, entity, canonical_json(payload))

    def get_bytes(self, pointer: StaticContentPointer) -> bytes:
        """Return the bytes behind the pointer, from the cache when present; raise :class:`StaticContentInvalidError` on a mismatch."""
        body = self._cache.get(pointer.storage_key)
        if body is None:
            body = self._store.get(pointer.storage_key)
        if content_sha256(body) != pointer.content_sha256:
            raise StaticContentInvalidError(pointer.storage_key)
        self._cache.put(pointer.storage_key, body)
        return body

    def get_json(self, pointer: StaticContentPointer) -> JsonValue:
        """Return the JSON payload behind ``pointer`` after its hash check."""
        return _JSON_VALUE.validate_json(self.get_bytes(pointer))
