"""Document sentence: the fragment rule for summary text reads a sentence, not a title (S1e)."""

from __future__ import annotations

from uuid import UUID

import pytest
from app.features.candidates.repositories import PublicCandidateRepository
from app.features.documents.dependencies import _is_fragment, provide_document_cards
from app.features.documents.domain.sentence import SentenceWords, is_sentence_fragment
from app.features.documents.domain.summary import MemberExcerpt, SummaryRung, compose_summary
from app.features.documents.repository import DocumentRepository
from app.features.taxonomy.repository import TaxonomyRepository
from app.features.taxonomy.service import TaxonomyService
from app.models.discovery import DiscoveryMentionRole
from app.schema.document.read import DocumentCard
from app.shared.locale import ResolvedLocale
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document

WORDS = SentenceWords(
    finite_verbs=frozenset({"ist", "wird", "steigt", "muss"}),
    clause_openers=frozenset({"wenn", "falls", "sofern", "sobald", "soweit", "weil", "obwohl"}),
)
MAIN_CLAUSE = "Die Frist wird verlängert und die Gebühr steigt erneut an."
OPENER_WITH_MAIN_CLAUSE = "Wenn die Frist abläuft, dann muss man die Gebühr erneut zahlen."
SUBORDINATE_CLAUSE = "Wenn die Frist abläuft."
SUBORDINATE_WITH_LISTED_VERB = "Wenn die Frist abgelaufen ist."
NOUN_PHRASE = "Antrag auf Verlängerung."
FRAGMENT = "Wenn die Frist für die Verlängerung abläuft."
EXCERPT = "Für den Personalausweis brauchen Sie ein Passbild und Ihren alten Ausweis."
LOCALE = ResolvedLocale(code="de", enabled={"de"})
SOURCE = UUID("00000000-0000-0000-0000-00000000000a")
REQUIRED = 0


def test_complete_main_clause_is_not_a_fragment() -> None:
    """A complete main-clause sentence with a finite verb is not a fragment."""
    assert is_sentence_fragment(MAIN_CLAUSE, WORDS) is False


def test_subordinate_opener_with_a_main_clause_is_not_a_fragment() -> None:
    """A subordinate clause that a main clause follows is a complete sentence."""
    assert is_sentence_fragment(OPENER_WITH_MAIN_CLAUSE, WORDS) is False


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(SUBORDINATE_CLAUSE, id="subordinate-clause-alone"),
        pytest.param(SUBORDINATE_WITH_LISTED_VERB, id="subordinate-clause-with-listed-verb"),
        pytest.param(NOUN_PHRASE, id="noun-phrase-without-finite-verb"),
    ],
)
def test_subordinate_clause_alone_is_a_fragment(text: str) -> None:
    """A subordinate clause with no main clause, or a noun phrase with no finite verb, is a fragment."""
    assert is_sentence_fragment(text, WORDS) is True


def _card_of_one_source(session: Session, scene: Scene, *, representative_text: str, member_text: str) -> DocumentCard:
    """Return the card of a document of one source: its representative and one member share one procedure."""
    representative = scene.candidate("representative", title={"de": "Personalausweis"})
    member = scene.candidate("member", title={"de": "Personalausweis"})
    procedure = scene.procedure("Ausweis beantragen")
    scene.mention(representative, procedure, excerpt=representative_text)
    scene.mention(member, procedure, role=DiscoveryMentionRole.FORM, excerpt=member_text)
    document = resolved_document(session, scene, "personalausweis", [representative, member])
    document.representative_candidate_id = representative.id
    session.flush()
    cards = provide_document_cards(
        DocumentRepository(session),
        TaxonomyService(TaxonomyRepository(session)),
        PublicCandidateRepository(session),
    )
    (card,) = cards.cards([document], locale=LOCALE, category_codes=[])
    return card


def test_summary_accepts_a_complete_sentence_as_rung_0(db_session: Session, scene: Scene) -> None:
    """A one-source document whose representative is a complete sentence keeps that sentence, not a member excerpt."""
    card = _card_of_one_source(db_session, scene, representative_text=MAIN_CLAUSE, member_text=EXCERPT)

    assert card.description == MAIN_CLAUSE


def test_summary_still_rejects_a_fragment_representative() -> None:
    """A fragment representative with one source is not rung 0; with no usable excerpt the summary is rung 2."""
    summary = compose_summary(FRAGMENT, [MemberExcerpt("Kurz.", REQUIRED, SOURCE)], is_fragment=_is_fragment)

    assert summary.rung is SummaryRung.NEEDS_SYNTHESIS
