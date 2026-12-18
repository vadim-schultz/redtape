"""Load what a page of candidate cards reads besides its rows: category scores, texts, translations and names."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID

from app.features.candidates.domain.card_builder import CardContext
from app.features.candidates.domain.rating import RatingWeights
from app.features.candidates.repositories import DescriptionRow, MentionRef, PublicCandidateRepository
from app.features.discovery.domain.excerpt_bundle import BundleText
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader, excerpt_of
from app.features.taxonomy.service import TaxonomyService
from app.shared.locale import ResolvedLocale


class CardContextBuilder:
    """Build the :class:`CardContext` of a page of candidates from the public repository, the bundles and the taxonomy."""

    def __init__(
        self,
        repository: PublicCandidateRepository,
        taxonomy: TaxonomyService,
        min_similarity: float,
        excerpts: ExcerptBundleReader,
    ) -> None:
        """Bind the builder to the public repository, the taxonomy names, the similarity cut-off and the bundle reader."""
        self._repo = repository
        self._taxonomy = taxonomy
        self._min_similarity = min_similarity
        self._excerpts = excerpts

    def for_candidates(self, candidate_ids: Sequence[UUID], locale: ResolvedLocale) -> CardContext:
        """Return the context of the candidates ``candidate_ids`` in ``locale``, with the configured rating weights."""
        texts = self._bundle_texts(candidate_ids)
        return CardContext(
            locale=locale,
            tag_scores=self._repo.tag_scores_for(candidate_ids),
            descriptions=_descriptions(self._repo.best_mentions(candidate_ids), texts),
            translations=self._repo.translations_for(candidate_ids, locale.code),
            category_names=self._taxonomy.category_names(locale=locale),
            min_similarity=self._min_similarity,
            rating_weights=RatingWeights.from_settings(),
            excerpts=texts,
        )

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
