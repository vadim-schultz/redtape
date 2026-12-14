"""The card of a document: its discounted confidence, the union of its member categories and its representative's text."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from pydantic import JsonValue

from app.features.documents.domain.summary import MemberExcerpt, SummaryRung, compose_summary
from app.features.documents.domain.summary_text import FragmentCheck
from app.features.resolution.domain.confidence import discount_confidence
from app.schema.candidate import CandidateCard, CandidateFlags, CandidateTranslationSummary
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


@dataclass(frozen=True, slots=True)
class _Shown:
    """The text a card shows, the procedure its description names and the translation that stands behind the text."""

    text: DocumentText
    description_source: str | None
    translation: CandidateTranslationSummary | None


@dataclass(frozen=True, slots=True)
class _Standing:
    """The representative of a document, the discounted confidence and rating, and what the card shows."""

    representative: CandidateCard
    confidence: float
    rating: float
    shown: _Shown


def _check_resolution(resolution: float) -> None:
    """Reject a resolution confidence outside 0 to 1; the table's check constraint says the same."""
    if not 0 <= resolution <= 1:
        raise ValueError("resolution_confidence must be between 0 and 1")


def union_categories(members: Sequence[CandidateCard]) -> list[CategoryTagRead]:
    """Return the categories of ``members``, each once at its highest member score, best first, then by code."""
    tags = [tag for member in members for tag in member.categories]
    best: dict[str, CategoryTagRead] = {}
    for tag in sorted(tags, key=lambda item: -item.confidence):
        best.setdefault(tag.code, tag)
    return sorted(best.values(), key=lambda tag: (-tag.confidence, tag.code))


def _representative(stored: UUID | None, members: Sequence[CandidateCard]) -> CandidateCard:
    """Return the stored representative when it is a member, else the best-rated member: rating, then mentions, then id."""
    stored_member = next((member for member in members if member.id == stored), None)
    if stored_member is not None:
        return stored_member
    return min(members, key=lambda member: (-member.rating, -member.mention_count, str(member.id)))


def _group_label(group: GroupLabelSource | None, locale: str) -> DocumentGroupRead | None:
    """Return the group of a card with its label in ``locale``, the language of the card's own text (L2f)."""
    return None if group is None else DocumentGroupRead.from_group(group, locale)


def _document_card(facts: DocumentFacts, members: Sequence[CandidateCard], standing: _Standing) -> DocumentCard:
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
        group=_group_label(facts.group, shown.text.locale),
    )


def _german_of(representative: CandidateCard, sources: Mapping[UUID, GermanText] | None) -> GermanText:
    """Return the German text of ``representative``; its served text stands in when the page did not read it."""
    if sources is None or representative.id not in sources:
        return GermanText(representative.title, representative.description)
    return sources[representative.id]


def _representative_text(representative: CandidateCard, german: DocumentText, response_locale: str) -> DocumentText:
    """Return the representative's text, or its German text when the response is not in its language."""
    if response_locale != representative.text_locale:
        return german
    return DocumentText(representative.title, representative.description, representative.text_locale)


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
    ) -> _Standing:
        """Return the representative, the discounted confidence, the rating and the text the card shows."""
        confidence = discount_confidence(max(member.confidence for member in members), facts.resolution_confidence)
        representative = _representative(facts.representative_candidate_id, members)
        rating = rating_of(rating_inputs(representative.flags, confidence), self._weights)
        return _Standing(representative, confidence, rating, self._shown_of(facts, representative, sources))

    def _shown_of(
        self,
        facts: DocumentFacts,
        representative: CandidateCard,
        sources: Mapping[UUID, GermanText] | None,
    ) -> _Shown:
        """Return what the card shows, decided by the summary rung (D-4).

        At rung EXCERPT the card shows the German excerpt and names its procedure. A German excerpt has no
        translation, so the card has none (rung 1 provenance). Rung 0 and rung 2 keep the representative's description
        source and translation. The response is in the representative's language only when the service found every text
        of the response complete in it (L2e). The quality check reads the German description, so a translation never
        changes the rung.
        """
        german = _german_of(representative, sources)
        summary = compose_summary(german.description, facts.excerpts, is_fragment=self._is_fragment)
        german_text = DocumentText(german.title, summary.text, DEFAULT_LOCALE)
        if summary.rung is SummaryRung.EXCERPT:
            return _Shown(german_text, summary.source_title, None)
        text = _representative_text(representative, german_text, facts.response_locale)
        return _Shown(text, representative.description_source, representative.translation)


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
        group=_group_label(facts.group, text.locale),
    )
