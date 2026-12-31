"""Read the stored translations of the German evidence texts of an item page, keyed by the German text (D4a, step 4)."""

from __future__ import annotations

from collections.abc import Collection, Sequence
from typing import Protocol

from app.features.translation.domain.source_hash import evidence_key


class EvidenceIndex(Protocol):
    """Read the translations of evidence keys, the SHA-256 digests of German texts, into one locale."""

    def evidence_translations_for(self, keys: Sequence[str], locale: str) -> dict[str, str]:
        """Return the translation of each key that has one, keyed by the key."""


class EvidenceTranslationReader:
    """Read the stored translations of German texts in one locale, through the evidence index."""

    def __init__(self, index: EvidenceIndex) -> None:
        """Bind the reader to the evidence index that holds the stored translations."""
        self._index = index

    def translations_of(self, texts: Collection[str], locale: str) -> dict[str, str]:
        """Return the translation into ``locale`` of each German text in ``texts`` that has one, in one query."""
        keys = {evidence_key(text): text for text in texts}
        found = self._index.evidence_translations_for(list(keys), locale)
        return {keys[key]: translated for key, translated in found.items()}
