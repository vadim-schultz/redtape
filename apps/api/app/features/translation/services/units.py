"""Translation units of candidates: the German title, and the description read from the candidate's bundle (S6b)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from uuid import UUID

from app.features.candidates.domain.card_builder import DESCRIPTION_MAX_LENGTH
from app.features.discovery.domain.excerpt_bundle import BundledMention
from app.features.discovery.services.excerpt_stored import (
    ExcerptBundleReader,
    bundled_excerpts,
    required_excerpts,
)
from app.features.translation.domain.unit import TranslationUnit
from app.features.translation.repositories.source import SourceRepository
from app.shared.object_store import ObjectStore


class CandidateUnits:
    """Build the translation unit of each candidate from its German title and the excerpt of its best mention."""

    def __init__(self, source: SourceRepository, object_store: ObjectStore | None) -> None:
        """Bind the units to the German sources of ``source`` and the bundles in ``object_store``."""
        self._source = source
        self._excerpts = ExcerptBundleReader(object_store)

    def units_for(self, candidate_ids: Sequence[UUID]) -> dict[UUID, TranslationUnit]:
        """Return the unit of every candidate that has a German title, for a write that hashes it; a store failure raises.

        The description is the excerpt of the best mention, cut as the card cuts it, and empty without a mention.
        """
        return self._units(candidate_ids, required_excerpts)

    def read_units(self, candidate_ids: Sequence[UUID]) -> dict[UUID, TranslationUnit]:
        """Return the unit of every candidate that has a German title, for a reader; a store failure gives an empty excerpt."""
        return self._units(candidate_ids, bundled_excerpts)

    def _units(
        self,
        candidate_ids: Sequence[UUID],
        excerpts_of: Callable[[ExcerptBundleReader, Sequence[BundledMention]], list[str]],
    ) -> dict[UUID, TranslationUnit]:
        """Return the units of ``candidate_ids``, each description read with ``excerpts_of``."""
        sources = self._source.unit_sources(candidate_ids)
        ids = list(sources)
        texts = excerpts_of(self._excerpts, [sources[candidate_id].mention for candidate_id in ids])
        return {
            candidate_id: TranslationUnit(sources[candidate_id].title, text[:DESCRIPTION_MAX_LENGTH])
            for candidate_id, text in zip(ids, texts, strict=True)
        }
