"""Load what a page of candidate cards reads besides its rows: category scores, texts, translations and names."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from app.features.candidates.domain.card_builder import CardContext
from app.features.candidates.domain.rating import RatingWeights
from app.features.candidates.repositories import PublicCandidateRepository
from app.features.taxonomy.service import TaxonomyService
from app.shared.locale import ResolvedLocale


class CardContextBuilder:
    """Build the :class:`CardContext` of a page of candidates from the public repository and the taxonomy."""

    def __init__(self, repository: PublicCandidateRepository, taxonomy: TaxonomyService, min_similarity: float) -> None:
        """Bind the builder to the public repository, the taxonomy names and the similarity cut-off of the search."""
        self._repo = repository
        self._taxonomy = taxonomy
        self._min_similarity = min_similarity

    def for_candidates(self, candidate_ids: Sequence[UUID], locale: ResolvedLocale) -> CardContext:
        """Return the context of the candidates ``candidate_ids`` in ``locale``, with the configured rating weights."""
        return CardContext(
            locale=locale,
            tag_scores=self._repo.tag_scores_for(candidate_ids),
            descriptions=self._repo.best_descriptions(candidate_ids),
            translations=self._repo.translations_for(candidate_ids, locale.code),
            category_names=self._taxonomy.category_names(locale=locale),
            min_similarity=self._min_similarity,
            rating_weights=RatingWeights.from_settings(),
        )
