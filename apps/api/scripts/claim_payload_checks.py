"""Per-row checks of the claim payload verify: a pointer resolves, its blob hashes, and its content equals the inline payload.

Each function counts one row. The counts are added up by :mod:`scripts.verify_claim_payloads`. Nothing here writes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from app.features.discovery.domain.pipeline import EMIT_CLAIM_KINDS, claim_emit_resolvable
from app.models.discovery import DiscoveryClaimKind
from app.schema.discovery.claim_payloads import pointer_from_column
from app.shared.object_store import ObjectNotFoundError, ObjectStore
from app.shared.static_content import StaticContentPointer, content_sha256
from pydantic import JsonValue, TypeAdapter

_JSON_VALUE: Final[TypeAdapter[JsonValue]] = TypeAdapter(JsonValue)


@dataclass(frozen=True, slots=True)
class ClaimVerification:
    """Counts of one verify pass over the claim rows; ``ok`` when every count that must be zero is zero."""

    claims: int = 0
    pointed: int = 0
    null_pointer: int = 0
    missing_blob: int = 0
    hash_mismatch: int = 0
    inline_mismatch: int = 0
    stage_mismatch: int = 0

    def __add__(self, other: ClaimVerification) -> ClaimVerification:
        """Return the counts of both passes added together."""
        return ClaimVerification(
            claims=self.claims + other.claims,
            pointed=self.pointed + other.pointed,
            null_pointer=self.null_pointer + other.null_pointer,
            missing_blob=self.missing_blob + other.missing_blob,
            hash_mismatch=self.hash_mismatch + other.hash_mismatch,
            inline_mismatch=self.inline_mismatch + other.inline_mismatch,
            stage_mismatch=self.stage_mismatch + other.stage_mismatch,
        )

    @property
    def ok(self) -> bool:
        """Return whether no row failed a check."""
        return not (
            self.null_pointer or self.missing_blob or self.hash_mismatch or self.inline_mismatch or self.stage_mismatch
        )


def _read_blob(store: ObjectStore, storage_key: str) -> bytes | None:
    """Return the bytes at ``storage_key``, or ``None`` when the blob is missing."""
    try:
        return store.get(storage_key)
    except ObjectNotFoundError:
        return None


def _content_outcome(kind: DiscoveryClaimKind, inline: dict[str, object], blob: JsonValue) -> ClaimVerification:
    """Return the counts that compare the blob with the inline payload; an empty inline payload has nothing to compare."""
    if not inline:
        return ClaimVerification()
    if not isinstance(blob, dict) or blob != inline:
        return ClaimVerification(inline_mismatch=1)
    return _stage_outcome(kind, inline, {str(key): value for key, value in blob.items()})


def _stage_outcome(kind: DiscoveryClaimKind, inline: dict[str, object], blob: dict[str, object]) -> ClaimVerification:
    """Return a stage mismatch when an emit kind resolves differently from its blob and from its inline payload (D-53)."""
    if kind not in EMIT_CLAIM_KINDS:
        return ClaimVerification()
    if claim_emit_resolvable(kind, blob) == claim_emit_resolvable(kind, inline):
        return ClaimVerification()
    return ClaimVerification(stage_mismatch=1)


def _pointed_outcome(
    store: ObjectStore, kind: DiscoveryClaimKind, inline: dict[str, object], pointer: StaticContentPointer
) -> ClaimVerification:
    """Return the counts of one pointed row: a missing blob, a blob whose bytes do not hash to the pointer, or the content check."""
    body = _read_blob(store, pointer.storage_key)
    if body is None:
        return ClaimVerification(missing_blob=1)
    if content_sha256(body) != pointer.content_sha256:
        return ClaimVerification(hash_mismatch=1)
    return _content_outcome(kind, inline, _JSON_VALUE.validate_json(body))


def verify_row(
    store: ObjectStore,
    kind: DiscoveryClaimKind,
    inline: dict[str, object],
    pointer_value: dict[str, object] | None,
) -> ClaimVerification:
    """Return the counts of one claim row; a row with no pointer counts as null_pointer (D-52)."""
    pointer = pointer_from_column(pointer_value)
    if pointer is None:
        return ClaimVerification(claims=1, null_pointer=1)
    return ClaimVerification(claims=1, pointed=1) + _pointed_outcome(store, kind, inline, pointer)
