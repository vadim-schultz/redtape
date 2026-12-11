"""Build candidate cards from repository rows and the context loaded for a page."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from app.features.candidates.domain.localize import localized
from app.features.candidates.domain.translation_summary import translation_summary
from app.features.candidates.repositories import CardRow, DescriptionRow, ScoredCode, TranslationIndexRow
from app.features.search.domain.scoring import displayed_score
from app.features.search.domain.similarity import rescaled_similarity
from app.features.translation.domain.unit import TranslationUnit
from app.models.discovery import DiscoveryDocumentCandidate as Candidate
from app.schema.candidate import CandidateCard, CandidateTranslationSummary
from app.schema.taxonomy.read import CategoryTagRead
from app.shared.card.rating import RatingWeights, rating_inputs, rating_of
from app.shared.locale import DEFAULT_LOCALE, ResolvedLocale, fallback_chain

DESCRIPTION_MAX_LENGTH = 300


@dataclass(frozen=True, slots=True)
class ServedText:
    """The title and description a card serves, and the locale both are written in (``text_locale``)."""

    title: str
    description: str | None
    locale: str


def describe_row(row: DescriptionRow | None, locale: ResolvedLocale) -> tuple[str | None, str | None]:
    """Return the description of ``row`` cut to 300 characters and its procedure title in ``locale``, or two ``None``."""
    if row is None:
        return None, None
    return row.excerpt[:DESCRIPTION_MAX_LENGTH], localized(row.procedure_title_i18n, locale)


@dataclass(frozen=True, slots=True)
class CardContext:
    """What a page of cards needs besides the rows: locale, scores, texts, names, cut-off and rating weights."""

    locale: ResolvedLocale
    tag_scores: Mapping[UUID, tuple[ScoredCode, ...]]
    descriptions: Mapping[UUID, DescriptionRow]
    translations: Mapping[UUID, TranslationIndexRow]
    category_names: Mapping[str, str]
    min_similarity: float
    rating_weights: RatingWeights

    def describe(self, candidate_id: UUID) -> tuple[str | None, str | None]:
        """Return the German description (cut to 300 characters) and the title of its procedure, or two ``None``."""
        return describe_row(self.descriptions.get(candidate_id), self.locale)

    def served_text(self, candidate: Candidate, description: str | None) -> ServedText:
        """Return the title and description a card serves in the request locale, and the locale they are written in.

        A stored translation with its card text is served even when it is stale. Without one, the title is the one
        the stored titles give for the locale, and the description is the German excerpt.
        """
        row = self.translations.get(candidate.id)
        if row is None or row.title is None or row.description is None:
            title, locale = _stored_title(candidate.title_i18n, self.locale)
            return ServedText(title, description, locale)
        return ServedText(row.title, row.description, row.locale)

    def translation_of(self, candidate: Candidate, description: str | None) -> CandidateTranslationSummary | None:
        """Return the translation summary of ``candidate`` shown with ``description``, measured against its German unit."""
        unit = TranslationUnit.of_card(candidate.title_i18n, description)
        return translation_summary(self.translations.get(candidate.id), unit)


def _stored_title(values: Mapping[str, str] | None, locale: ResolvedLocale) -> tuple[str, str]:
    """Return the title ``localized`` picks for ``locale`` and the locale code it is stored under, German when none."""
    stored = values or {}
    order = (*fallback_chain(locale.code), *sorted(locale.enabled), *stored)
    code = next((key for key in order if stored.get(key, "").strip()), DEFAULT_LOCALE)
    return stored.get(code, ""), code


def _category_tags(scored: tuple[ScoredCode, ...], names: Mapping[str, str]) -> list[CategoryTagRead]:
    """Map scored canonical categories to localized category tags."""
    return [CategoryTagRead(code=code, name=names.get(code, code), confidence=score) for code, score in scored]


def _card_rating(row: CardRow, similarity: float | None, weights: RatingWeights) -> float:
    """Return the rating of ``row`` from its flags, its confidence and the similarity the card shows."""
    return rating_of(rating_inputs(row.flags, row.confidence, similarity), weights)


def card_for(row: CardRow, context: CardContext) -> CandidateCard:
    """Return the public card of ``row`` with its localized title, categories, confidence, flags and rating."""
    candidate = row.candidate
    description, source = context.describe(candidate.id)
    served = context.served_text(candidate, description)
    similarity = rescaled_similarity(row.cosine, context.min_similarity)
    return CandidateCard(
        id=candidate.id,
        key=candidate.key,
        title=served.title,
        description=served.description,
        text_locale=served.locale,
        description_source=source,
        categories=_category_tags(context.tag_scores.get(candidate.id, ()), context.category_names),
        mention_count=row.mention_count,
        confidence=row.confidence,
        score=displayed_score(row.score),
        similarity=similarity,
        flags=row.flags,
        rating=_card_rating(row, similarity, context.rating_weights),
        translation=context.translation_of(candidate, description),
    )
