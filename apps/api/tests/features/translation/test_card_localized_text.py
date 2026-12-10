"""Localized card text: a card serves the title and description of the request locale and names that language (L2)."""

from __future__ import annotations

import pytest
from app.config import settings
from app.features.candidates.domain.card_builder import card_for
from app.features.candidates.repositories import PublicCandidateRepository
from app.features.candidates.services.card_context import CardContextBuilder
from app.features.search.domain.params import RetrievalParams
from app.features.taxonomy.repository import TaxonomyRepository
from app.features.taxonomy.service import TaxonomyService
from app.models.discovery import DiscoveryDocumentCandidate
from app.schema.candidate import CandidateCard
from app.shared.locale import ResolvedLocale
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from translation_support import stored_row, unit_hash

GERMAN_TITLE = "Kindergeldantrag"
GERMAN_EXCERPT = "Bitte Ausweis mitbringen"
ENGLISH_TITLE = "Child benefit application"
ENGLISH_DESCRIPTION = "Please bring your ID"
STALE_HASH = "0" * 64


@pytest.fixture
def scene(db_session: Session) -> Scene:
    """The rows of one test, in one jurisdiction."""
    return Scene(db_session)


def _german_candidate(scene: Scene) -> DiscoveryDocumentCandidate:
    """Add a candidate with a German title and one mention, and return it."""
    candidate = scene.candidate("kindergeld", title={"de": GERMAN_TITLE})
    scene.mention(candidate, scene.procedure("Antrag"), excerpt=GERMAN_EXCERPT)
    return candidate


def _store_english(session: Session, candidate: DiscoveryDocumentCandidate, source_hash: str) -> None:
    """Add an English index row of ``candidate`` with the English title and description columns set."""
    row = stored_row(session, candidate, "en", source_hash)
    row.title, row.description = ENGLISH_TITLE, ENGLISH_DESCRIPTION
    session.flush()


def _card(session: Session, candidate: DiscoveryDocumentCandidate, code: str) -> CandidateCard:
    """Return the card of ``candidate`` for a reader of locale ``code``, built through the batch context."""
    repository = PublicCandidateRepository(session)
    row = repository.get_card_row(candidate.id)
    assert row is not None
    builder = CardContextBuilder(
        repository,
        TaxonomyService(TaxonomyRepository(session)),
        RetrievalParams.from_settings(settings).min_similarity,
    )
    context = builder.for_candidates([candidate.id], ResolvedLocale(code=code, enabled={"de", "en"}))
    return card_for(row, context)


def test_card_serves_translated_text_for_the_request_locale(db_session: Session, scene: Scene) -> None:
    """An English reader with a current English row sees the English title and description, and ``en`` names the language."""
    candidate = _german_candidate(scene)
    _store_english(db_session, candidate, unit_hash(db_session, candidate))

    card = _card(db_session, candidate, "en")

    assert (card.title, card.description) == (ENGLISH_TITLE, ENGLISH_DESCRIPTION)
    assert card.text_locale == "en"


def test_card_falls_back_to_german_without_a_translation(db_session: Session, scene: Scene) -> None:
    """An English reader without a translation sees the German source, and ``de`` names the language."""
    candidate = _german_candidate(scene)

    card = _card(db_session, candidate, "en")

    assert (card.title, card.description) == (GERMAN_TITLE, GERMAN_EXCERPT)
    assert card.text_locale == "de"


def test_card_falls_back_to_german_when_the_row_has_no_text(db_session: Session, scene: Scene) -> None:
    """A row whose text columns are still empty (before the backfill) serves the German source, never a null title."""
    candidate = _german_candidate(scene)
    stored_row(db_session, candidate, "en", unit_hash(db_session, candidate))

    card = _card(db_session, candidate, "en")

    assert (card.title, card.description) == (GERMAN_TITLE, GERMAN_EXCERPT)
    assert card.text_locale == "de"


def test_german_reader_sees_source_text(db_session: Session, scene: Scene) -> None:
    """A German reader sees the German source even when an English row exists, and ``de`` names the language."""
    candidate = _german_candidate(scene)
    _store_english(db_session, candidate, unit_hash(db_session, candidate))

    card = _card(db_session, candidate, "de")

    assert (card.title, card.description) == (GERMAN_TITLE, GERMAN_EXCERPT)
    assert card.text_locale == "de"


def test_stale_translation_is_still_served(db_session: Session, scene: Scene) -> None:
    """A stale English row is still served with ``en``; the deprecated summary still marks it stale."""
    candidate = _german_candidate(scene)
    _store_english(db_session, candidate, STALE_HASH)

    card = _card(db_session, candidate, "en")

    assert (card.title, card.description) == (ENGLISH_TITLE, ENGLISH_DESCRIPTION)
    assert card.text_locale == "en"
    assert card.translation is not None
    assert card.translation.stale is True
