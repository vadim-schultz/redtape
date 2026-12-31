"""Claim payloads read through their pointer: the one read path for emit and stage derivation (S17, D-52, D-53)."""

from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from app.features.discovery.domain.errors import ClaimPayloadMissingError
from app.schema.discovery.claim_payloads import pointer_from_column
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentInvalidError, StaticContentStore


class ClaimPayloadReader:
    """Read claim payloads through their pointers; the blob store is opened on the first read of a run."""

    def __init__(self, store: ObjectStore | None) -> None:
        """Bind the reader to the object store that holds the blobs; ``None`` fails on the first read."""
        self._store = store
        self._blobs: StaticContentStore | None = None

    def payload(self, claim_id: UUID, pointer_value: Mapping[str, object] | None) -> dict[str, object]:
        """Return the payload that ``pointer_value`` names; raise :class:`ClaimPayloadMissingError` when it is NULL."""
        pointer = pointer_from_column(pointer_value)
        if pointer is None:
            raise ClaimPayloadMissingError(claim_id)
        blob = self._blob_store().get_json(pointer)
        if not isinstance(blob, dict):
            raise StaticContentInvalidError(pointer.storage_key)
        return {str(key): value for key, value in blob.items()}

    def _blob_store(self) -> StaticContentStore:
        """Return the blob store, opening it once per reader so one run shares its cache."""
        if self._blobs is None:
            self._blobs = StaticContentStore(self._store)
        return self._blobs
