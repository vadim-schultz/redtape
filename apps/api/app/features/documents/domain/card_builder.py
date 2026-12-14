"""Build the card of a document from its members and facts, discounted by its resolution confidence."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID

from app.features.documents.domain.card import DocumentFacts, DocumentText, GermanText, group_label
from app.features.documents.domain.card_categories import union_categories
from app.features.documents.domain.card_standing import (
    Shown,
    Standing,
    german_of,
    representative_of,
    representative_text,
)
from app.features.documents.domain.summary import SummaryRung, compose_summary
from app.features.documents.domain.summary_text import FragmentCheck
from app.features.resolution.domain.confidence import discount_confidence
from app.schema.candidate import CandidateCard
from app.schema.document.read import DocumentCard
from app.shared.card.rating import RatingWeights, rating_inputs, rating_of
from app.shared.locale import DEFAULT_LOCALE


def _check_resolution(resolution: float) -> None:
    """Reject a resolution confidence outside 0 to 1; the table's check constraint says the same."""
    if not 0 <= resolution <= 1:
        raise ValueError("resolution_confidence must be between 0 and 1")


def _document_card(facts: DocumentFacts, members: Sequence[CandidateCard], standing: Standing) -> DocumentCard:
    """Return the card of the standing's text and provenance, with the members' categories and mentions."""
    shown = standing.shown
    return DocumentCard(
        id=facts.id,
        slug=facts.slug,
        title=shown.text.title,
        description=shown.text.description,
        text_locale=shown.text.locale,
        description_source=shown.description_source,
        categories=union_categories(members),
        mention_count=sum(member.mention_count for member in members),
        confidence=standing.confidence,
        flags=standing.representative.flags,
        rating=standing.rating,
        translation=shown.translation,
        group=group_label(facts.group, shown.text.locale),
    )


class DocumentCardBuilder:
    """Build the card of a document from the candidate cards of its members."""

    def __init__(self, weights: RatingWeights, is_fragment: FragmentCheck) -> None:
        """Bind the builder to the rating weights the cards use and the fragment check the summary composer needs."""
        self._weights = weights
        self._is_fragment = is_fragment

    def build(
        self,
        facts: DocumentFacts,
        members: Sequence[CandidateCard],
        *,
        sources: Mapping[UUID, GermanText] | None = None,
    ) -> DocumentCard:
        """Return the card of the document with ``facts`` and ``members``, discounted by its resolution confidence.

        ``sources`` maps a member to its German title and excerpt, which the summary reads.
        """
        _check_resolution(facts.resolution_confidence)
        if not members:
            raise ValueError("a document with no members has no card")
        return _document_card(facts, members, self._standing(facts, members, sources))

    def _standing(
        self,
        facts: DocumentFacts,
        members: Sequence[CandidateCard],
        sources: Mapping[UUID, GermanText] | None,
    ) -> Standing:
        """Return the representative, the discounted confidence, the rating and the text the card shows."""
        confidence = discount_confidence(max(member.confidence for member in members), facts.resolution_confidence)
        representative = representative_of(facts.representative_candidate_id, members)
        rating = rating_of(rating_inputs(representative.flags, confidence), self._weights)
        return Standing(representative, confidence, rating, self._shown_of(facts, representative, sources))

    def _shown_of(
        self,
        facts: DocumentFacts,
        representative: CandidateCard,
        sources: Mapping[UUID, GermanText] | None,
    ) -> Shown:
        """Return what the card shows, decided by the summary rung (D-4).

        At rung EXCERPT the card shows the German excerpt and names its procedure. A German excerpt has no
        translation, so the card has none (rung 1 provenance). Rung 0 and rung 2 keep the representative's description
        source and translation. The response is in the representative's language only when the service found every text
        of the response complete in it (L2e). The quality check reads the German description, so a translation never
        changes the rung.
        """
        german = german_of(representative, sources)
        summary = compose_summary(german.description, facts.excerpts, is_fragment=self._is_fragment)
        german_text = DocumentText(german.title, summary.text, DEFAULT_LOCALE)
        if summary.rung is SummaryRung.EXCERPT:
            return Shown(german_text, summary.source_title, None)
        text = representative_text(representative, german_text, facts.response_locale)
        return Shown(text, representative.description_source, representative.translation)
