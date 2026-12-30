"""Read the description and notes maps of documents and requirements through their pointers (S14, D-39)."""

from __future__ import annotations

from typing import Final

from pydantic import TypeAdapter

from app.models.document import Document, DocumentRequirement
from app.shared.object_store import ObjectStore, ObjectStoreUnavailableError
from app.shared.static_content import StaticContentPointer, StaticContentStore

_TEXT_MAP: Final[TypeAdapter[dict[str, str]]] = TypeAdapter(dict[str, str])


class StaticTextReader:
    """Read the text maps of documents and requirements from their blobs.

    A NULL pointer means the row has no text, so the reader returns empty. A set pointer whose blob is missing raises
    :class:`ObjectNotFoundError`, the error the readers already use, and an unconfigured store raises
    :class:`ObjectStoreUnavailableError`.
    """

    def __init__(self, object_store: ObjectStore | None) -> None:
        """Bind the reader to ``object_store``; ``None`` (storage not configured) fails only when a pointer is read."""
        self._blobs = None if object_store is None else StaticContentStore(object_store)

    def description_of(self, document: Document) -> dict[str, str]:
        """Return the description map of ``document``, or ``{}`` when the document has no description pointer."""
        pointer = document.description_pointer
        if pointer is None:
            return {}
        return self.text_map(pointer)

    def notes_of(self, edge: DocumentRequirement) -> dict[str, str] | None:
        """Return the notes map of ``edge``, or ``None`` when the edge has no notes pointer."""
        pointer = edge.notes_pointer
        if pointer is None:
            return None
        return self.text_map(pointer)

    def text_map(self, pointer: StaticContentPointer) -> dict[str, str]:
        """Return the text map behind ``pointer``, read through the cache of the reader."""
        if self._blobs is None:
            raise ObjectStoreUnavailableError("Object store is not configured; the document text cannot be read")
        return _TEXT_MAP.validate_python(self._blobs.get_json(pointer))
