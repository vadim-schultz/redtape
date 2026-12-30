"""Build candidate cards from repository rows and the context loaded for a page."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from uuid import UUID

from app.features.candidates.domain.localize import localized
from app.features.candidates.domain.translation_summary import translation_summary
from app.features.candidates.repositories import CardRow, DescriptionRow, ScoredCode, TranslationIndexRow
from app.features.discovery.domain.excerpt_bundle import BundleText
from app.features.search.domain.scoring import displayed_score
from app.features.search.domain.similarity import rescaled_similarity
from app.features.translation.domain.unit import TranslationUnit
from app.models.discovery import DiscoveryDocumentCandidate as Candidate
from app.schema.candidate import CandidateCard, CandidateTranslationSummary
from app.schema.taxonomy.read import CategoryTagRead
from app.shared.card.rating import RatingWeights, rating_inputs, rating_of
from app.shared.locale import DEFAULT_LOCALE, ResolvedLocale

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
    translated_descriptions: Mapping[UUID, str]
    """The translated description of each candidate whose index row has a title, read from the row's object (S16)."""
    category_names: Mapping[str, str]
    min_similarity: float
    rating_weights: RatingWeights
    excerpts: Mapping[str, BundleText] = field(default_factory=dict)
    """The excerpts of the candidates' bundles, keyed by bundle key; the link readers take their texts from here (S6b)."""

    def describe(self, candidate_id: UUID) -> tuple[str | None, str | None]:
        """Return the German description (cut to 300 characters) and the title of its procedure, or two ``None``."""
        return describe_row(self.descriptions.get(candidate_id), self.locale)

    def served_text(self, candidate: Candidate, description: str | None, *companions: str | None) -> ServedText:
        """Return the title and description a card serves, and the locale both are written in (``text_locale``).

        A translation row serves the request locale only when its title and its stored description are complete, and every
        ``companions`` text (the other translated texts the same response shows) has a value too. A stored translation
        is served even when it is stale. Otherwise the card serves German for both: the German title and the German
        excerpt.
        """
        row = self.translations.get(candidate.id)
        served = (
            None
            if row is None
            else served_pair(row.title, self.translated_descriptions.get(candidate.id), row.locale, *companions)
        )
        if served is None:
            return ServedText(german_title(candidate.title_i18n), description, DEFAULT_LOCALE)
        return served

    def translation_of(self, candidate: Candidate, description: str | None) -> CandidateTranslationSummary | None:
        """Return the translation summary of ``candidate`` shown with ``description``, measured against its German unit."""
        unit = TranslationUnit.of_card(candidate.title_i18n, description)
        return translation_summary(self.translations.get(candidate.id), unit)


@dataclass(frozen=True, slots=True)
class ServedLabel:
    """A single translated text a response shows, and the locale it is written in."""

    text: str
    locale: str


def is_complete(*texts: str | None) -> bool:
    """Return whether every text has a value: the one test that decides the language of a response (L2c).

    A response is served in the request locale only when each translated text it shows is complete there. Otherwise
    German stands in for all of them. Every served-text function in this module decides through this test.
    """
    return all(text is not None and bool(text.strip()) for text in texts)


def served_pair(title: str | None, description: str | None, locale: str, *companions: str | None) -> ServedText | None:
    """Return the title and description written in ``locale`` when they and every companion are complete, else ``None``.

    This is the one served-pair rule (L2b, extended by L2c): a response is served in one locale, or the German texts
    stand in, so a response never mixes two languages. ``companions`` are the other translated texts the same response
    shows, such as a procedure title.
    """
    if title is None or description is None or not is_complete(title, description, *companions):
        return None
    return ServedText(title, description, locale)


def served_label(values: dict[str, str] | None, locale: ResolvedLocale) -> ServedLabel:
    """Return the text of ``values`` in ``locale`` when it is complete there, else the German text, and its locale."""
    code = locale.code if is_complete((values or {}).get(locale.code)) else DEFAULT_LOCALE
    return ServedLabel(localized(values, ResolvedLocale(code=code, enabled=locale.enabled)), code)


def german_title(values: Mapping[str, str] | None) -> str:
    """Return the German title stored in ``values``, or ``""`` when there is none."""
    return (values or {}).get(DEFAULT_LOCALE, "")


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
