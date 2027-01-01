"""Summary wiring: the document card shows the composed summary, and its fragment check comes from a provider (S1b)."""

from __future__ import annotations

import pytest
from app.config import settings
from app.features.candidates.repositories import PublicCandidateRepository
from app.features.candidates.services.card_context import CardContextBuilder
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader
from app.features.documents.dependencies import provide_document_cards
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_cards import DocumentCardAssembler
from app.features.search.domain.params import RetrievalParams
from app.features.taxonomy.repository import TaxonomyRepository
from app.features.taxonomy.service import TaxonomyService
from app.models.discovery import DiscoveryMentionRole
from app.schema.document.read import DocumentCard
from app.shared.card.rating import RatingWeights
from app.shared.locale import ResolvedLocale
from app.shared.object_store import InMemoryObjectStore
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document

LOCALE = ResolvedLocale(code="de", enabled={"de"})
REPRESENTATIVE_TEXT = "Ausweis."
SENTENCE_REPRESENTATIVE = "Wenn die Frist abläuft, dann muss man die Gebühr erneut zahlen."
FRAGMENT_REPRESENTATIVE = "Wenn die Frist für die Verlängerung abläuft."
WEAK_MEMBER_TEXT = "Kurz."
EXCERPT_SENTENCE = "Für den Personalausweis brauchen Sie ein Passbild und Ihren alten Ausweis."
LONG_EXCERPT = EXCERPT_SENTENCE + " " + "Die Unterlagen werden danach vollständig geprüft " * 8


def _card_of(
    session: Session, scene: Scene, *, member_text: str, representative_text: str = REPRESENTATIVE_TEXT
) -> DocumentCard:
    """Return the card of a document whose representative says ``representative_text`` and whose member says ``member_text``."""
    representative = scene.candidate("representative", title={"de": "Personalausweis"})
    member = scene.candidate("member", title={"de": "Personalausweis"})
    scene.mention(representative, scene.procedure("Ausweis beantragen"), excerpt=representative_text)
    scene.mention(
        member,
        scene.procedure("Antrag"),
        role=DiscoveryMentionRole.FORM,
        excerpt=member_text,
    )
    document = resolved_document(session, scene, "personalausweis", [representative, member])
    document.representative_candidate_id = representative.id
    session.flush()
    cards = provide_document_cards(
        DocumentRepository(session),
        TaxonomyService(TaxonomyRepository(session)),
        PublicCandidateRepository(session),
        object_store=scene.store,
    )
    (card,) = cards.cards([document], locale=LOCALE, category_codes=[])
    return card


def test_document_card_uses_a_member_excerpt_when_the_representative_fails(db_session: Session, scene: Scene) -> None:
    """A representative text that fails the quality check gives way to the best passing member excerpt, cut at a sentence end."""
    card = _card_of(db_session, scene, member_text=LONG_EXCERPT)

    assert card.description == EXCERPT_SENTENCE


def test_document_card_keeps_its_description_when_no_member_excerpt_passes(db_session: Session, scene: Scene) -> None:
    """When no member excerpt passes, the card keeps the representative's description, as it did before S1b."""
    card = _card_of(db_session, scene, member_text=WEAK_MEMBER_TEXT)

    assert card.description == REPRESENTATIVE_TEXT


@pytest.mark.parametrize(
    ("representative", "shown"),
    [
        pytest.param(SENTENCE_REPRESENTATIVE, SENTENCE_REPRESENTATIVE, id="complete-sentence-is-shown"),
        pytest.param(FRAGMENT_REPRESENTATIVE, EXCERPT_SENTENCE, id="fragment-gives-way-to-the-excerpt"),
    ],
)
def test_fragment_check_is_injected_by_the_provider(
    db_session: Session, scene: Scene, representative: str, shown: str
) -> None:
    """The provider's check keeps a complete sentence and rejects a fragment, so the card shows the right text."""
    card = _card_of(db_session, scene, member_text=EXCERPT_SENTENCE, representative_text=representative)

    assert card.description == shown


def test_assembler_without_a_fragment_check_is_rejected(db_session: Session) -> None:
    """Constructing the assembler without the fragment check raises TypeError; the check is never silently defaulted."""
    taxonomy = TaxonomyService(TaxonomyRepository(db_session))
    contexts = CardContextBuilder(
        PublicCandidateRepository(db_session),
        taxonomy,
        RetrievalParams.from_settings(settings).min_similarity,
        ExcerptBundleReader(InMemoryObjectStore()),
        InMemoryObjectStore(),
    )
    with pytest.raises(TypeError, match="is_fragment"):
        DocumentCardAssembler(
            DocumentRepository(db_session),
            contexts,
            taxonomy,
            RatingWeights.from_settings(),
            object_store=InMemoryObjectStore(),
        )
