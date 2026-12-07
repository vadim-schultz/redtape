"""Build candidate cards from repository rows and the context loaded for a page."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from app.features.candidates.domain.localize import localized
from app.features.candidates.domain.rating import RatingInputs, RatingWeights, rating_of
from app.features.candidates.domain.translation_summary import translation_summary
from app.features.candidates.repositories import CardRow, DescriptionRow, ScoredCode, TranslationIndexRow
from app.features.search.domain.scoring import displayed_score
from app.features.search.domain.similarity import rescaled_similarity
from app.features.translation.domain.unit import TranslationUnit
from app.models.discovery import DiscoveryDocumentCandidate as Candidate
from app.schema.candidate import CandidateCard, CandidateTranslationSummary
from app.schema.taxonomy.read import CategoryTagRead
from app.shared.locale import ResolvedLocale

DESCRIPTION_MAX_LENGTH = 300


@dataclass(frozen=True, slots=True)
class CardContext:
    """What a page of cards needs besides the rows: locale, category scores, descriptions, translations, names, cut-off."""

    locale: ResolvedLocale
    tag_scores: Mapping[UUID, tuple[ScoredCode, ...]]
    descriptions: Mapping[UUID, DescriptionRow]
    translations: Mapping[UUID, TranslationIndexRow]
    category_names: Mapping[str, str]
    min_similarity: float
    rating_weights: RatingWeights

    def describe(self, candidate_id: UUID) -> tuple[str | None, str | None]:
        """Return the description (cut to 300 characters) and the title of its procedure, or two ``None``."""
        row = self.descriptions.get(candidate_id)
        if row is None:
            return None, None
        return row.excerpt[:DESCRIPTION_MAX_LENGTH], localized(row.procedure_title_i18n, self.locale)

    def translation_of(self, candidate: Candidate, description: str | None) -> CandidateTranslationSummary | None:
        """Return the translation summary of ``candidate`` shown with ``description``, measured against its German unit."""
        unit = TranslationUnit.of_card(candidate.title_i18n, description)
        return translation_summary(self.translations.get(candidate.id), unit)


def _category_tags(scored: tuple[ScoredCode, ...], names: Mapping[str, str]) -> list[CategoryTagRead]:
    """Map scored canonical categories to localized category tags."""
    return [CategoryTagRead(code=code, name=names.get(code, code), confidence=score) for code, score in scored]


def _rating_of(row: CardRow, similarity: float | None, weights: RatingWeights) -> float:
    """Return the rating of ``row`` from its flags, its confidence and the similarity the card shows."""
    flags = row.flags
    inputs = RatingInputs(
        has_category=flags.has_category,
        has_edges=flags.has_edges,
        has_snapshot=flags.has_snapshot,
        has_screenshot=flags.has_screenshot,
        confidence=row.confidence,
        similarity=similarity,
    )
    return rating_of(inputs, weights)


def card_for(row: CardRow, context: CardContext) -> CandidateCard:
    """Return the public card of ``row`` with its localized title, categories, confidence, flags and rating."""
    candidate = row.candidate
    description, source = context.describe(candidate.id)
    similarity = rescaled_similarity(row.cosine, context.min_similarity)
    return CandidateCard(
        id=candidate.id,
        key=candidate.key,
        title=localized(candidate.title_i18n, context.locale),
        description=description,
        description_source=source,
        categories=_category_tags(context.tag_scores.get(candidate.id, ()), context.category_names),
        mention_count=row.mention_count,
        confidence=row.confidence,
        score=displayed_score(row.score),
        similarity=similarity,
        flags=row.flags,
        rating=_rating_of(row, similarity, context.rating_weights),
        translation=context.translation_of(candidate, description),
    )
