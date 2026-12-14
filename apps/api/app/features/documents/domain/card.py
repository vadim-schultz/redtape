"""The card of a document: its stored facts, the locale of its response and the group label it shows."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from pydantic import JsonValue

from app.features.documents.domain.summary import MemberExcerpt
from app.schema.candidate import CandidateCard, CandidateFlags
from app.schema.document.read import DocumentCard, DocumentGroupRead, GroupLabelSource
from app.schema.taxonomy.read import CategoryTagRead
from app.shared.card.rating import RatingWeights, rating_inputs, rating_of
from app.shared.locale import DEFAULT_LOCALE


def text_in(values: Mapping[str, JsonValue] | None, code: str) -> str | None:
    """Return the text stored under ``code``, or ``None`` when the map has no text in that locale."""
    value = (values or {}).get(code)
    return value if isinstance(value, str) else None


def is_complete(*texts: str | None) -> bool:
    """Return whether every text has a value; a blank text has none. This test decides the language of a response (L2f)."""
    return all(text is not None and bool(text.strip()) for text in texts)


@dataclass(frozen=True, slots=True)
class MemberTranslation:
    """The translated title and description of one member in one locale; a text is ``None`` until it is stored."""

    candidate_id: UUID
    title: str | None
    description: str | None


def members_complete(member_ids: Sequence[UUID], translations: Sequence[MemberTranslation]) -> bool:
    """Return whether every member has a complete title and description in the locale of ``translations``.

    A member card serves its translated pair only when both texts are complete. A member without that pair is German.
    """
    complete = {row.candidate_id for row in translations if is_complete(row.title, row.description)}
    return all(candidate_id in complete for candidate_id in member_ids)


def response_locale(code: str, *, texts: Sequence[str | None], members_are_complete: bool) -> str:
    """Return ``code`` when every text and every member pair has a value in it, else German (L2f).

    ``texts`` are the document's own text and the companion texts that its response shows. The list card, the detail
    card and the member list all decide through this function, so they never disagree on a language.
    """
    if members_are_complete and is_complete(*texts):
        return code
    return DEFAULT_LOCALE


@dataclass(frozen=True, slots=True)
class DocumentFacts:
    """The stored facts of one document that its card reads, and the mention excerpts of its members.

    ``response_locale`` is the language the response serves: the request locale when the document's own title and every
    other text the response shows have a value in it, else German. The service decides it, so this module does not read
    candidate code. A member card is English only when the response is English too. ``group`` is the group row; the card
    labels it in its own ``text_locale``, so the group label and the card always name the same language (L2f).
    """

    id: UUID
    slug: str
    resolution_confidence: float
    representative_candidate_id: UUID | None
    group: GroupLabelSource | None
    excerpts: tuple[MemberExcerpt, ...] = ()
    response_locale: str = DEFAULT_LOCALE


@dataclass(frozen=True, slots=True)
class DocumentText:
    """The title, description and locale a document card shows: its representative's pair, or its own row without members."""

    title: str
    description: str | None
    locale: str


@dataclass(frozen=True, slots=True)
class GermanText:
    """The German title and excerpt of a member: the text a summary is composed from, and the title it is shown with."""

    title: str
    description: str | None


def group_label(group: GroupLabelSource | None, locale: str) -> DocumentGroupRead | None:
    """Return the group of a card with its label in ``locale``, the language of the card's own text (L2f)."""
    return None if group is None else DocumentGroupRead.from_group(group, locale)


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
