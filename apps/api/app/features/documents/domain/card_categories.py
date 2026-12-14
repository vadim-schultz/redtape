"""The categories of a document card: the union of its members' categories, and the card of a memberless document."""

from __future__ import annotations

from collections.abc import Sequence

from app.features.documents.domain.card import DocumentFacts, DocumentText, group_label
from app.schema.candidate import CandidateCard, CandidateFlags
from app.schema.document.read import DocumentCard
from app.schema.taxonomy.read import CategoryTagRead
from app.shared.card.rating import RatingWeights, rating_inputs, rating_of


def union_categories(members: Sequence[CandidateCard]) -> list[CategoryTagRead]:
    """Return the categories of ``members``, each once at its highest member score, best first, then by code."""
    tags = [tag for member in members for tag in member.categories]
    best: dict[str, CategoryTagRead] = {}
    for tag in sorted(tags, key=lambda item: -item.confidence):
        best.setdefault(tag.code, tag)
    return sorted(best.values(), key=lambda tag: (-tag.confidence, tag.code))


def document_only_card(
    facts: DocumentFacts,
    *,
    text: DocumentText,
    categories: Sequence[CategoryTagRead],
    weights: RatingWeights,
) -> DocumentCard:
    """Return the card of a memberless suggestion document, which shows its own text and its category links.

    The service resolves ``text``. No candidate stands behind such a document, so its mention count is zero and
    its flags say only whether it has a category. Its confidence is the best category link, the same value the list sorts by.
    """
    confidence = max((tag.confidence for tag in categories), default=0.0)
    flags = CandidateFlags(has_category=bool(categories), has_edges=False, has_snapshot=False, has_screenshot=False)
    return DocumentCard(
        id=facts.id,
        slug=facts.slug,
        title=text.title,
        description=text.description,
        text_locale=text.locale,
        description_source=None,
        categories=sorted(categories, key=lambda tag: (-tag.confidence, tag.code)),
        mention_count=0,
        confidence=confidence,
        flags=flags,
        rating=rating_of(rating_inputs(flags, confidence), weights),
        translation=None,
        group=group_label(facts.group, text.locale),
    )
