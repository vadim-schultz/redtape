"""Document cards: the discount, the category union and the singleton parity with the candidate card."""

from __future__ import annotations

import uuid

import pytest
from app.features.candidates.domain.card_builder import CardContext, card_for
from app.features.candidates.domain.rating import RatingWeights
from app.features.candidates.repositories import CardRow, DescriptionRow, ScoredCode, TranslationIndexRow
from app.features.documents.domain.card import DocumentFacts
from app.features.documents.domain.card_builder import DocumentCardBuilder
from app.features.documents.domain.summary import MemberExcerpt
from app.models.discovery import DiscoveryCandidateStatus, DiscoveryDocumentCandidate
from app.models.translation import TranslationSource
from app.schema.candidate import CandidateCard
from app.shared.locale import ResolvedLocale

WEIGHTS = RatingWeights(confidence=0.6, similarity=0.5)
HOME, MOVE, IDENTITY = "home-and-housing", "moving-house", "identity-and-documents"
PROCEDURE = "Representative procedure"
OTHER_PROCEDURE = "Other procedure"
SHORT_DESCRIPTION = "Kurz."
USABLE_EXCERPT = "Für den Personalausweis brauchen Sie ein Passbild und Ihren alten Ausweis."


def _not_a_fragment(_text: str) -> bool:
    """Return False: no text reads as a fragment in these card tests."""
    return False


SHARED_FIELDS = {
    "title",
    "description",
    "description_source",
    "categories",
    "mention_count",
    "confidence",
    "flags",
    "rating",
    "translation",
}


def _descriptions(candidate_id: uuid.UUID, excerpt: str | None) -> dict[uuid.UUID, DescriptionRow]:
    """Return the best mention of ``candidate_id`` from the procedure ``PROCEDURE``, or no row when there is no excerpt."""
    if excerpt is None:
        return {}
    return {candidate_id: DescriptionRow(candidate_id, uuid.uuid4(), excerpt, {"de": PROCEDURE}, None)}


def _translations(candidate_id: uuid.UUID, *, translated: bool) -> dict[uuid.UUID, TranslationIndexRow]:
    """Return a stored English translation of ``candidate_id`` when ``translated`` is set, else no row."""
    if not translated:
        return {}
    row = TranslationIndexRow(
        candidate_id,
        "en",
        "hash",
        TranslationSource.MT,
        "engine",
        "key",
        "digest",
        "Identity card",
    )
    return {candidate_id: row}


def _translated_texts(candidate_id: uuid.UUID, *, translated: bool) -> dict[uuid.UUID, str]:
    """Return the blob description of the translation of ``candidate_id`` when ``translated`` is set, else nothing."""
    return {candidate_id: "Identity card text"} if translated else {}


def _card(
    scores: dict[str, float],
    *,
    mention_count: int = 1,
    flags: tuple[bool, bool, bool, bool] = (True, False, False, False),
    title: str = "Personalausweis",
    excerpt: str | None = None,
    translated: bool = False,
) -> CandidateCard:
    """Return the candidate card of one candidate with ``scores`` as its category scores, from the candidate builder.

    ``excerpt`` is the candidate's best mention text, and ``translated`` stores an English translation for it.
    """
    candidate = DiscoveryDocumentCandidate(
        id=uuid.uuid4(),
        jurisdiction_id=uuid.uuid4(),
        key=f"candidate-{uuid.uuid4().hex[:8]}",
        title_i18n={"de": title},
        status=DiscoveryCandidateStatus.STAGED,
    )
    best = max(scores.values(), default=0.0)
    ranked = tuple(ScoredCode(code, score) for code, score in sorted(scores.items(), key=lambda item: -item[1]))
    row = CardRow(candidate, mention_count, best, best, *flags)
    context = CardContext(
        locale=ResolvedLocale(code="de", enabled={"de"}),
        tag_scores={candidate.id: ranked},
        descriptions=_descriptions(candidate.id, excerpt),
        translations=_translations(candidate.id, translated=translated),
        translated_descriptions=_translated_texts(candidate.id, translated=translated),
        category_names={},
        min_similarity=0.0,
        rating_weights=WEIGHTS,
    )
    return card_for(row, context)


def _facts(
    resolution: float,
    representative: uuid.UUID | None = None,
    excerpts: tuple[MemberExcerpt, ...] = (),
) -> DocumentFacts:
    """Return the stored facts of one document with the given resolution confidence and member excerpts."""
    return DocumentFacts(
        id=uuid.uuid4(),
        slug="personalausweis",
        resolution_confidence=resolution,
        representative_candidate_id=representative,
        group=None,
        excerpts=excerpts,
    )


def test_two_member_document_shows_max_member_confidence_times_resolution_confidence() -> None:
    """The document confidence is the best member confidence times the resolution confidence (0.9 x 0.8)."""
    members = [_card({HOME: 0.9}), _card({HOME: 0.5})]

    card = DocumentCardBuilder(WEIGHTS, _not_a_fragment).build(_facts(0.8), members)

    assert card.confidence == pytest.approx(0.72)


def test_discount_never_raises_confidence() -> None:
    """Every valid resolution keeps the confidence at or below the best member; a resolution above one is rejected."""
    members = [_card({HOME: 0.9}), _card({HOME: 0.5})]

    for resolution in (0.0, 0.3, 0.8, 1.0):
        assert DocumentCardBuilder(WEIGHTS, _not_a_fragment).build(_facts(resolution), members).confidence <= 0.9
    with pytest.raises(ValueError, match="resolution_confidence"):
        DocumentCardBuilder(WEIGHTS, _not_a_fragment).build(_facts(1.2), members)


def test_document_categories_are_the_union_of_member_scores() -> None:
    """Each category appears once, with the highest member score for it, best first; ties sort by code."""
    members = [_card({MOVE: 0.9, HOME: 0.6}), _card({HOME: 0.8, IDENTITY: 0.4})]

    card = DocumentCardBuilder(WEIGHTS, _not_a_fragment).build(_facts(0.9), members)

    assert [(tag.code, tag.confidence) for tag in card.categories] == [(MOVE, 0.9), (HOME, 0.8), (IDENTITY, 0.4)]


def test_singleton_document_card_equals_candidate_card() -> None:
    """A one-member document gets no discount: its shared card fields equal those of its candidate card."""
    member = _card({HOME: 0.7, MOVE: 0.5}, mention_count=3, flags=(True, True, False, True))

    card = DocumentCardBuilder(WEIGHTS, _not_a_fragment).build(_facts(1.0, representative=member.id), [member])

    assert card.model_dump(include=SHARED_FIELDS) == member.model_dump(include=SHARED_FIELDS)


def test_document_mention_count_sums_member_mentions() -> None:
    """The mention count of a document is the sum over its members (partner added at implementation)."""
    members = [_card({HOME: 0.9}, mention_count=2), _card({HOME: 0.5}, mention_count=3)]

    card = DocumentCardBuilder(WEIGHTS, _not_a_fragment).build(_facts(0.8), members)

    assert card.mention_count == 5


def test_memberless_document_has_no_card() -> None:
    """A document with no members has no card, so the builder raises ValueError (partner added at implementation)."""
    with pytest.raises(ValueError, match="no members"):
        DocumentCardBuilder(WEIGHTS, _not_a_fragment).build(_facts(1.0), [])


def _rated_pair() -> tuple[CandidateCard, CandidateCard]:
    """Return a well-rated member titled "strong" and a weak member titled "weak"."""
    strong = _card({HOME: 0.9}, flags=(True, True, True, True), title="strong")
    weak = _card({HOME: 0.2}, flags=(False, False, False, False), title="weak")
    return strong, weak


def test_representative_without_stored_choice_is_the_best_rated_member() -> None:
    """With no stored representative the card shows the best-rated member's text (partner added at implementation)."""
    strong, weak = _rated_pair()

    card = DocumentCardBuilder(WEIGHTS, _not_a_fragment).build(_facts(1.0), [weak, strong])

    assert card.title == "strong"


def test_stored_representative_wins_over_rating() -> None:
    """A stored representative that is a member is shown, even when another member rates higher (partner added at implementation)."""
    strong, weak = _rated_pair()

    card = DocumentCardBuilder(WEIGHTS, _not_a_fragment).build(_facts(1.0, representative=weak.id), [strong, weak])

    assert card.title == "weak"


def test_stale_representative_falls_back_to_the_best_rated_member() -> None:
    """A stored representative that is no longer a member falls back to the best-rated member (partner added at implementation)."""
    strong, weak = _rated_pair()

    card = DocumentCardBuilder(WEIGHTS, _not_a_fragment).build(_facts(1.0, representative=uuid.uuid4()), [weak, strong])

    assert card.title == "strong"


def _rung_1_card(*, translated: bool) -> tuple[CandidateCard, CandidateCard]:
    """Return the representative and the document card at rung 1.

    The representative's text is too short to pass the quality check. A second member's excerpt of another procedure is
    usable, so the summary takes it.
    """
    representative = _card({HOME: 0.9}, excerpt=SHORT_DESCRIPTION, translated=translated)
    second = _card({HOME: 0.5})
    excerpt = MemberExcerpt(USABLE_EXCERPT, role_rank=0, source=uuid.uuid4(), source_title=OTHER_PROCEDURE)
    facts = _facts(1.0, representative=representative.id, excerpts=(excerpt,))
    return representative, DocumentCardBuilder(WEIGHTS, _not_a_fragment).build(facts, [representative, second])


def test_rung_1_card_names_the_excerpt_procedure() -> None:
    """At rung 1 the card names the procedure its excerpt came from, not the representative's, and keeps German text."""
    _, card = _rung_1_card(translated=False)

    assert card.description_source == OTHER_PROCEDURE
    assert card.description == USABLE_EXCERPT
    assert card.text_locale == "de"


def test_rung_1_card_drops_the_representative_translation() -> None:
    """At rung 1 the card has no translation, though the representative has one: no row stands behind the German excerpt."""
    representative, card = _rung_1_card(translated=True)

    assert representative.translation is not None
    assert card.translation is None
