"""Entry rules of the item registry: the draft of one entry, its text hash, and the test that a list is unchanged."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EntryDraft:
    """One entry as a catalogue row sends it or stores it; its list position is its index."""

    entry_kind: str
    text: str
    condition: str | None
    url: str | None


def text_sha256(text: str) -> str:
    """Return the SHA-256 of ``text`` in hex; a link decision is keyed by it (N-22)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def entries_match(stored: Sequence[EntryDraft], incoming: Sequence[EntryDraft]) -> bool:
    """Return whether ``incoming`` repeats ``stored`` position by position: the same kind, text, condition and URL."""
    return list(stored) == list(incoming)
