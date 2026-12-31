"""Load what a page of candidate cards reads besides its rows: category scores, texts, translations and names."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID

from app.features.candidates.domain.card_builder import CardContext
from app.features.candidates.domain.rating import RatingWeights
from app.features.candidates.repositories import (
    DescriptionRow,
    MentionRef,
    PublicCandidateRepository,
    TranslationIndexRow,
)
from app.features.discovery.domain.excerpt_bundle import BundleText
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader, excerpt_of
from app.features.taxonomy.service import TaxonomyService
from app.features.translation.adapters.translation_store import read_descriptions
from app.shared.locale import ResolvedLocale
from app.shared.object_store import ObjectStore


class CardContextBuilder:
    """Build the :class:`CardContext` of a page of candidates from the public repository, the bundles and the taxonomy."""

    def __init__(
        self,
        repository: PublicCandidateRepository,
        taxonomy: TaxonomyService,
        min_similarity: float,
        excerpts: ExcerptBundleReader,
        object_store: ObjectStore | None,
    ) -> None:
        """Bind the builder to the public repository, the taxonomy names, the similarity cut-off, the bundle reader and the store."""
        self._repo = repository
        self._taxonomy = taxonomy
        self._min_similarity = min_similarity
        self._excerpts = excerpts
        self._object_store = object_store

    def for_candidates(self, candidate_ids: Sequence[UUID], locale: ResolvedLocale) -> CardContext:
        """Return the context of the candidates ``candidate_ids`` in ``locale``, with the configured rating weights."""
        texts = self._bundle_texts(candidate_ids)
        translations = self._repo.translations_for(candidate_ids, locale.code)
        return CardContext(
            locale=locale,
            tag_scores=self._repo.tag_scores_for(candidate_ids),
            descriptions=_descriptions(self._repo.best_mentions(candidate_ids), texts),
            translations=translations,
            translated_descriptions=self._translated_descriptions(translations),
            category_names=self._taxonomy.category_names(locale=locale),
            min_similarity=self._min_similarity,
            rating_weights=RatingWeights.from_settings(),
            excerpts=texts,
        )

    def _translated_descriptions(self, translations: Mapping[UUID, TranslationIndexRow]) -> dict[UUID, str]:
        """Return the description of each titled translation, read from its object; a missing object raises (D-43)."""
        pointers = {row.candidate_id: row.storage_key for row in translations.values() if row.title is not None}
        return read_descriptions(self._object_store, pointers)

    def _bundle_texts(self, candidate_ids: Sequence[UUID]) -> dict[str, BundleText]:
        """Return the excerpts of every candidate's bundle, merged; a candidate without a readable bundle adds none."""
        texts: dict[str, BundleText] = {}
        for pointer in self._repo.bundle_pointers(candidate_ids).values():
            texts.update(self._excerpts.texts(pointer))
        return texts


def _descriptions(refs: Mapping[UUID, MentionRef], texts: Mapping[str, BundleText]) -> dict[UUID, DescriptionRow]:
    """Return each candidate's description: the excerpt its best mention holds in the bundle, empty when it holds none."""
    return {
        ref.candidate_id: DescriptionRow(
            ref.candidate_id,
            ref.catalogue_service_id,
            excerpt_of(texts, ref.key),
            ref.procedure_title_i18n,
            ref.source_url,
        )
        for ref in refs.values()
    }
