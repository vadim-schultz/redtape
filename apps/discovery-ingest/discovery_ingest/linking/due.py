"""The due rule of a link decision (N-23): when an entry is decided again, and the attempts of an invalid reply (D2, step 6)."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from uuid import UUID

from discovery_ingest.items.models import EntryDecisionRead

INVALID_TRIES = 3
"""An invalid reply is asked at most this many times for the same linker version and candidate list."""


@dataclass(frozen=True, slots=True)
class DecisionKey:
    """The inputs that a decision depends on: the linker version and the hash of the candidate ids."""

    linker_version: str
    candidates_sha256: str


def candidates_sha256(document_ids: Iterable[UUID]) -> str:
    """Return the SHA-256 of the sorted candidate ids, one id per line."""
    ids = sorted(str(document_id) for document_id in document_ids)
    return hashlib.sha256("\n".join(ids).encode("utf-8")).hexdigest()


def is_due(decision: EntryDecisionRead | None, key: DecisionKey) -> bool:
    """Return whether the entry needs a decision: none yet, a changed input, or an invalid reply with tries left."""
    if decision is None:
        return True
    return _changed(decision, key) or _invalid_with_tries_left(decision)


def attempts_after(decision: EntryDecisionRead | None, key: DecisionKey) -> int:
    """Return the attempts of the next decision: one more than an invalid decision with the same inputs, else one."""
    if decision is not None and decision.outcome == "invalid" and not _changed(decision, key):
        return decision.attempts + 1
    return 1


def _changed(decision: EntryDecisionRead, key: DecisionKey) -> bool:
    return decision.linker_version != key.linker_version or decision.candidates_sha256 != key.candidates_sha256


def _invalid_with_tries_left(decision: EntryDecisionRead) -> bool:
    return decision.outcome == "invalid" and decision.attempts < INVALID_TRIES
