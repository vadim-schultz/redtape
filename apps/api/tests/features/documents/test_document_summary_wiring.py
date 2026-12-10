"""Summary wiring: the document card shows the composed summary, and its fragment check comes from a provider (S1b)."""

from __future__ import annotations

from app.features.candidates.repositories import PublicCandidateRepository
from app.features.documents.dependencies import provide_document_cards
from app.features.documents.repository import DocumentRepository
from app.features.taxonomy.repository import TaxonomyRepository
from app.features.taxonomy.service import TaxonomyService
from app.models.discovery import DiscoveryMentionRole
from app.schema.document.read import DocumentCard
from app.shared.locale import ResolvedLocale
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document

LOCALE = ResolvedLocale(code="de", enabled={"de"})
REPRESENTATIVE_TEXT = "Ausweis."
WEAK_MEMBER_TEXT = "Kurz."
EXCERPT_SENTENCE = "Für den Personalausweis brauchen Sie ein Passbild und Ihren alten Ausweis."
LONG_EXCERPT = EXCERPT_SENTENCE + " " + "Die Unterlagen werden danach vollständig geprüft " * 8


def _card_of(session: Session, scene: Scene, *, member_text: str) -> DocumentCard:
    """Return the card of a document whose representative says ``REPRESENTATIVE_TEXT`` and whose member says ``member_text``."""
    representative = scene.candidate("representative", title={"de": "Personalausweis"})
    member = scene.candidate("member", title={"de": "Personalausweis"})
    scene.mention(representative, scene.procedure("Ausweis beantragen"), excerpt=REPRESENTATIVE_TEXT)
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
