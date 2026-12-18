"""Decision blob: the one R2 object that holds a decision's evidence and verdict, its put and its read-back check."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, JsonValue

from app.features.resolution.services.errors import ResolutionBlobMissingError
from app.shared.object_store import ObjectNotFoundError
from app.shared.static_content import StaticContentInvalidError, StaticContentPointer, StaticContentStore

DECISION_BLOB_KIND: Final = "resolution"
"""Key kind of every decision blob; the key is ``resolution/v1/decision/{sha256}.json``."""

DECISION_BLOB_ENTITY: Final = "decision"
"""Key entity of every decision blob."""


class DecisionBlob(BaseModel):
    """The evidence and the adjudication of one decision: the two values that its one R2 blob holds."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence: dict[str, JsonValue]
    adjudication: JsonValue = None


def put_decision_blob(store: StaticContentStore, blob: DecisionBlob) -> StaticContentPointer:
    """Put ``blob``, read it back and compare it with what was written, and return its pointer.

    A read-back that finds no object, or bytes other than ``blob``, raises :class:`ResolutionBlobMissingError`. The
    caller writes the pointer row only after this returns, so no row names a blob that the store did not confirm.
    """
    pointer = store.put_json(DECISION_BLOB_KIND, DECISION_BLOB_ENTITY, blob.model_dump(mode="json"))
    if read_blob(store, pointer) != blob:
        raise ResolutionBlobMissingError(pointer.storage_key)
    return pointer


def read_blob(store: StaticContentStore, pointer: StaticContentPointer) -> DecisionBlob:
    """Return the decision blob behind ``pointer``; raise :class:`ResolutionBlobMissingError` when the store has no match."""
    try:
        payload = store.get_json(pointer)
    except (ObjectNotFoundError, StaticContentInvalidError) as error:
        raise ResolutionBlobMissingError(pointer.storage_key) from error
    return DecisionBlob.model_validate(payload)
