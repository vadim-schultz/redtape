"""Localized card text: a card serves the title and description of the request locale and names that language (L2)."""

from __future__ import annotations

from uuid import UUID

import pytest
from app.config import settings
from app.features.candidates.domain.card_builder import CardContext, card_for
from app.features.candidates.domain.detail import Evidence, detail_of
from app.features.candidates.domain.links import evidence_keys, merged_neighbours, sources_of
from app.features.candidates.repositories import PublicCandidateRepository
from app.features.candidates.services.card_context import CardContextBuilder
from app.features.discovery.domain.excerpt_bundle import bundle_pointer
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader
from app.features.documents.dependencies import provide_document_cards
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_read import DetailFacts, DocumentReadMapper
from app.features.documents.services.promotion import store_description_texts
from app.features.documents.services.static_text import StaticTextReader
from app.features.search.domain.params import RetrievalParams
from app.features.taxonomy.repository import TaxonomyRepository
from app.features.taxonomy.service import TaxonomyService
from app.features.translation.adapters.translation_store import TranslationStore
from app.features.translation.domain.source_hash import evidence_key
from app.features.translation.domain.translation_payload import TranslationPayload
from app.models.discovery import CatalogueService, DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.translation import EvidenceTranslation, TranslationSource
from app.schema.candidate import CandidateCard, CandidateNeighbour, CandidateSource
from app.schema.document.read import DocumentCard, DocumentDetail
from app.shared.locale import ResolvedLocale
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document
from search_support import search_store
from translation_support import stored_row, unit_hash

BUNDLES = search_store()
"""The store that holds this module's candidate bundles; keys include each test's jurisdiction, so tests do not collide."""
GERMAN_TITLE = "Kindergeldantrag"
GERMAN_EXCERPT = "Bitte Ausweis mitbringen"
SENTENCE_EXCERPT = "Bitte bringen Sie Ihren Personalausweis und eine Geburtsurkunde mit."
ENGLISH_TITLE = "Child benefit application"
ENGLISH_DESCRIPTION = "Please bring your ID"
ENGLISH_EXCERPT = "Bring your ID card"
STALE_HASH = "0" * 64
SECOND_EXCERPT = "Die Geburtsurkunde liegt bei."
GERMAN_DOCUMENT_TITLE = "Personalausweis"
ENGLISH_DOCUMENT_TITLE = "Identity card"


@pytest.fixture
def scene(db_session: Session) -> Scene:
    """The rows of one test, in one jurisdiction, with their bundles written to ``BUNDLES``."""
    return Scene(db_session, BUNDLES)


def _german_candidate(scene: Scene) -> DiscoveryDocumentCandidate:
    """Add a candidate with a German title and one mention, and return it."""
    candidate = scene.candidate("kindergeld", title={"de": GERMAN_TITLE})
    scene.mention(candidate, scene.procedure("Antrag"), excerpt=GERMAN_EXCERPT)
    return candidate


def _store_english(
    session: Session, candidate: DiscoveryDocumentCandidate, source_hash: str, description: str = ENGLISH_DESCRIPTION
) -> None:
    """Add an English index row of ``candidate``: the title inline, the description in the object the row points at."""
    payload = TranslationPayload(
        locale="en",
        title=ENGLISH_TITLE,
        description=description,
        source_hash=source_hash,
        source=TranslationSource.MT,
        engine="llm",
        model="qwen",
    )
    stored = TranslationStore(BUNDLES).write(candidate.id, payload)
    row = stored_row(session, candidate, "en", source_hash, key=stored.key)
    row.title = ENGLISH_TITLE
    session.flush()


def _context(session: Session, candidate_ids: list[UUID], code: str) -> CardContext:
    """Return the batch context of ``candidate_ids`` for a reader of locale ``code``."""
    builder = CardContextBuilder(
        PublicCandidateRepository(session),
        TaxonomyService(TaxonomyRepository(session)),
        RetrievalParams.from_settings(settings).min_similarity,
        ExcerptBundleReader(BUNDLES),
        BUNDLES,
    )
    return builder.for_candidates(candidate_ids, ResolvedLocale(code=code, enabled={"de", "en"}))


def _card(session: Session, candidate: DiscoveryDocumentCandidate, code: str) -> CandidateCard:
    """Return the card of ``candidate`` for a reader of locale ``code``, built through the batch context."""
    repository = PublicCandidateRepository(session)
    row = repository.get_card_row(candidate.id)
    assert row is not None
    return card_for(row, _context(session, [candidate.id], code))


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


def _english_titled_candidate(scene: Scene) -> DiscoveryDocumentCandidate:
    """Add a candidate with a German title, a stored English title and one mention, and return it."""
    candidate = scene.candidate("kindergeld", title={"de": GERMAN_TITLE, "en": ENGLISH_TITLE})
    scene.mention(candidate, scene.procedure("Antrag"), excerpt=GERMAN_EXCERPT)
    return candidate


def test_card_serves_german_for_both_when_the_row_has_no_description(db_session: Session, scene: Scene) -> None:
    """An English row with a title and no description serves German for both, and ``de`` names the language."""
    candidate = _english_titled_candidate(scene)
    _store_english(db_session, candidate, unit_hash(db_session, candidate), description="")
    db_session.flush()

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


def _cards_of(session: Session, documents: list[Document], code: str) -> list[DocumentCard]:
    """Return the document cards of ``documents`` for a reader of locale ``code``, from the provider."""
    assembler = provide_document_cards(
        DocumentRepository(session),
        TaxonomyService(TaxonomyRepository(session)),
        PublicCandidateRepository(session),
        object_store=BUNDLES,
    )
    return assembler.cards(documents, locale=ResolvedLocale(code=code, enabled={"de", "en"}), category_codes=[])


def _detail_of(session: Session, document: Document, code: str) -> DocumentDetail:
    """Return the detail of ``document`` for a reader of locale ``code``, mapped from its card."""
    locale = ResolvedLocale(code=code, enabled={"de", "en"})
    (card,) = _cards_of(session, [document], code)
    facts = DetailFacts(path=(), ingress=[], egress=[], aliases=())
    return DocumentReadMapper(StaticTextReader(BUNDLES)).detail(document, locale, facts, card)


def _representative_document(session: Session, scene: Scene) -> tuple[Document, DiscoveryDocumentCandidate]:
    """Return a document whose one member, the representative, has a German sentence as its text, and the member."""
    candidate = scene.candidate("personalausweis", title={"de": "Personalausweis"})
    scene.mention(candidate, scene.procedure("Ausweis beantragen"), excerpt=SENTENCE_EXCERPT)
    document = resolved_document(session, scene, "personalausweis", [candidate])
    document.representative_candidate_id = candidate.id
    session.flush()
    return document, candidate


def _split_sources_document(session: Session, scene: Scene) -> tuple[Document, DiscoveryDocumentCandidate]:
    """Return a document whose representative has a stored English title and two sources, so rung 1 applies."""
    candidate = scene.candidate("personalausweis", title={"de": GERMAN_DOCUMENT_TITLE, "en": ENGLISH_TITLE})
    scene.mention(candidate, scene.procedure("Ausweis beantragen"), excerpt=SENTENCE_EXCERPT)
    scene.mention(candidate, scene.procedure("Ausweis abholen"), excerpt=SECOND_EXCERPT)
    document = resolved_document(session, scene, "personalausweis", [candidate])
    document.representative_candidate_id = candidate.id
    session.flush()
    return document, candidate


def test_document_card_serves_the_english_pair_of_its_representative(db_session: Session, scene: Scene) -> None:
    """An English reader whose representative and document both have a complete English title gets English, and ``en`` names the language."""
    document, candidate = _representative_document(db_session, scene)
    document.title_i18n = {"de": GERMAN_DOCUMENT_TITLE, "en": ENGLISH_DOCUMENT_TITLE}
    _store_english(db_session, candidate, unit_hash(db_session, candidate))

    (card,) = _cards_of(db_session, [document], "en")

    assert (card.title, card.description) == (ENGLISH_TITLE, ENGLISH_DESCRIPTION)
    assert card.text_locale == "en"


def test_document_card_serves_german_for_a_composed_excerpt(db_session: Session, scene: Scene) -> None:
    """A composed German excerpt is the description, so the title is German too, and ``de`` names the language."""
    document, candidate = _split_sources_document(db_session, scene)
    _store_english(db_session, candidate, unit_hash(db_session, candidate))

    (card,) = _cards_of(db_session, [document], "en")

    assert card.title == GERMAN_DOCUMENT_TITLE
    assert card.description in (SENTENCE_EXCERPT, SECOND_EXCERPT)
    assert card.text_locale == "de"


def test_document_detail_reports_the_locale_of_the_served_description(db_session: Session, scene: Scene) -> None:
    """An English reader sees the English description of a document with an English title, and the detail names ``en``."""
    document, candidate = _representative_document(db_session, scene)
    document.title_i18n = {"de": GERMAN_DOCUMENT_TITLE, "en": ENGLISH_DOCUMENT_TITLE}
    _store_english(db_session, candidate, unit_hash(db_session, candidate))

    detail = _detail_of(db_session, document, "en")

    assert detail.description == ENGLISH_DESCRIPTION
    assert detail.text_locale == "en"


def test_a_translation_row_does_not_change_the_detail_source_title(db_session: Session, scene: Scene) -> None:
    """The detail keeps the document's own title for an English reader, although its representative has a translation."""
    document, candidate = _representative_document(db_session, scene)
    _store_english(db_session, candidate, unit_hash(db_session, candidate))

    detail = _detail_of(db_session, document, "en")

    assert detail.title == "personalausweis"


def test_memberless_document_card_names_the_locale_of_its_title(db_session: Session, scene: Scene) -> None:
    """A memberless document whose own row supplies both title and description serves them in English, and names ``en``."""
    document = resolved_document(db_session, scene, "suggestion")
    document.title_i18n = {"de": "Personalausweis", "en": "Identity card"}
    store_description_texts(BUNDLES, document, {"de": "Bitte Ausweis mitbringen", "en": ENGLISH_DESCRIPTION})
    db_session.flush()

    (card,) = _cards_of(db_session, [document], "en")

    assert (card.title, card.description) == ("Identity card", ENGLISH_DESCRIPTION)
    assert card.text_locale == "en"


def test_memberless_document_card_falls_back_to_german_and_names_de(db_session: Session, scene: Scene) -> None:
    """A memberless document without an English title serves the German title, and the card names ``de``."""
    document = resolved_document(db_session, scene, "suggestion")
    document.title_i18n = {"de": "Personalausweis"}
    db_session.flush()

    (card,) = _cards_of(db_session, [document], "en")

    assert card.title == "Personalausweis"
    assert card.text_locale == "de"


def test_memberless_document_card_serves_german_without_an_english_description(
    db_session: Session, scene: Scene
) -> None:
    """A memberless document whose own row has an English title and no English description serves German for both, and names ``de``."""
    document = resolved_document(db_session, scene, "suggestion")
    document.title_i18n = {"de": GERMAN_DOCUMENT_TITLE, "en": "Identity card"}
    store_description_texts(BUNDLES, document, {"de": GERMAN_EXCERPT})
    db_session.flush()

    (card,) = _cards_of(db_session, [document], "en")

    assert (card.title, card.description) == (GERMAN_DOCUMENT_TITLE, GERMAN_EXCERPT)
    assert card.text_locale == "de"


def test_document_detail_serves_the_english_pair_of_a_complete_representative(
    db_session: Session, scene: Scene
) -> None:
    """An English detail with a complete English pair shows the English title and description, and ``en`` names the language."""
    document, candidate = _representative_document(db_session, scene)
    document.title_i18n = {"de": GERMAN_DOCUMENT_TITLE, "en": ENGLISH_DOCUMENT_TITLE}
    _store_english(db_session, candidate, unit_hash(db_session, candidate))

    detail = _detail_of(db_session, document, "en")

    assert (detail.title, detail.description) == (ENGLISH_DOCUMENT_TITLE, ENGLISH_DESCRIPTION)
    assert detail.text_locale == "en"


def test_document_detail_serves_german_when_the_representative_row_has_only_a_title(
    db_session: Session, scene: Scene
) -> None:
    """An English detail whose representative row has only a title shows German for both, and ``de`` names the language."""
    document, candidate = _representative_document(db_session, scene)
    document.title_i18n = {"de": GERMAN_DOCUMENT_TITLE, "en": ENGLISH_DOCUMENT_TITLE}
    _store_english(db_session, candidate, unit_hash(db_session, candidate), description="")
    db_session.flush()

    detail = _detail_of(db_session, document, "en")

    assert (detail.title, detail.description) == (GERMAN_DOCUMENT_TITLE, SENTENCE_EXCERPT)
    assert detail.text_locale == "de"


def test_document_detail_serves_german_for_both_without_an_english_own_title(db_session: Session, scene: Scene) -> None:
    """An English detail whose representative pair is complete in English, but whose document has no English title, shows German for both, and ``de`` names the language."""
    document, candidate = _representative_document(db_session, scene)
    document.title_i18n = {"de": GERMAN_DOCUMENT_TITLE}
    _store_english(db_session, candidate, unit_hash(db_session, candidate))

    detail = _detail_of(db_session, document, "en")

    assert (detail.title, detail.description) == (GERMAN_DOCUMENT_TITLE, SENTENCE_EXCERPT)
    assert detail.text_locale == "de"


def test_document_card_and_detail_both_report_german_without_an_english_own_title(
    db_session: Session, scene: Scene
) -> None:
    """An English card and its detail agree: when the document has no English title, both show German and name ``de``."""
    document, candidate = _representative_document(db_session, scene)
    document.title_i18n = {"de": GERMAN_DOCUMENT_TITLE}
    _store_english(db_session, candidate, unit_hash(db_session, candidate))

    (card,) = _cards_of(db_session, [document], "en")
    detail = _detail_of(db_session, document, "en")

    assert (card.title, card.description) == (GERMAN_DOCUMENT_TITLE, SENTENCE_EXCERPT)
    assert (detail.title, detail.description) == (GERMAN_DOCUMENT_TITLE, SENTENCE_EXCERPT)
    assert (card.text_locale, detail.text_locale) == ("de", "de")


def test_document_card_and_detail_both_report_english_for_a_complete_document(
    db_session: Session, scene: Scene
) -> None:
    """An English card and its detail agree: a document with a complete English pair and title reports ``en`` on both."""
    document, candidate = _representative_document(db_session, scene)
    document.title_i18n = {"de": GERMAN_DOCUMENT_TITLE, "en": ENGLISH_DOCUMENT_TITLE}
    _store_english(db_session, candidate, unit_hash(db_session, candidate))

    (card,) = _cards_of(db_session, [document], "en")
    detail = _detail_of(db_session, document, "en")

    assert (card.text_locale, detail.text_locale) == ("en", "en")


def test_candidate_card_and_detail_report_the_same_english_locale(db_session: Session, scene: Scene) -> None:
    """An English candidate card and its detail, with a complete English pair, both name ``en``."""
    candidate = _german_candidate(scene)
    _store_english(db_session, candidate, unit_hash(db_session, candidate))
    card = _card(db_session, candidate, "en")
    mentions = PublicCandidateRepository(db_session).list_candidate_mentions(candidate.id)

    detail = detail_of(
        card,
        Evidence(edges=(), mentions=mentions, screenshots=(), translations={}),
        _context(db_session, [candidate.id], "en"),
    )

    assert (card.text_locale, detail.text_locale) == ("en", "en")


def _store_evidence(session: Session, german: str, translated: str) -> None:
    """Store the English translation of the German evidence text ``german``."""
    session.add(EvidenceTranslation(text_sha256=evidence_key(german), locale="en", text=translated))
    session.flush()


def _ingress_of(session: Session, parent: DiscoveryDocumentCandidate, code: str) -> list[CandidateNeighbour]:
    """Return the ingress neighbours of ``parent`` for a reader of locale ``code``, merged as the detail merges them."""
    repository = PublicCandidateRepository(session)
    edges = repository.list_candidate_edges(parent.id)
    context = _context(session, [parent.id, *(row.required.id for row in edges)], code)
    ingress = [row for row in edges if row.parent.id == parent.id]
    translations = repository.evidence_translations_for(evidence_keys(context.excerpts, edges=ingress), code)
    return merged_neighbours(ingress, lambda row: row.required, context, translations).items


def _english_procedure(scene: Scene, german: str, english: str) -> CatalogueService:
    """Return a procedure whose catalogue title has a German and an English value."""
    procedure = scene.procedure(german)
    procedure.title_i18n = {"de": german, "en": english}
    return procedure


def test_neighbour_serves_the_english_pair_of_a_complete_row(db_session: Session, scene: Scene) -> None:
    """An English neighbour with a complete English pair and procedure title shows all three in English, and ``en`` names the language."""
    needs = scene.candidate("needs")
    needed = scene.candidate("personalausweis", title={"de": GERMAN_DOCUMENT_TITLE})
    scene.mention(needed, scene.procedure("Ausweis"), excerpt=GERMAN_EXCERPT)
    scene.edge(needs, needed, _english_procedure(scene, "Ausweis", "Identity document"), excerpt=GERMAN_EXCERPT)
    _store_english(db_session, needed, unit_hash(db_session, needed))
    _store_evidence(db_session, GERMAN_EXCERPT, ENGLISH_EXCERPT)

    [neighbour] = _ingress_of(db_session, needs, "en")

    assert (neighbour.title, neighbour.description, neighbour.procedure_title) == (
        ENGLISH_TITLE,
        ENGLISH_DESCRIPTION,
        "Identity document",
    )
    assert neighbour.text_locale == "en"


def test_neighbour_serves_german_for_all_three_when_its_procedure_title_has_no_english_value(
    db_session: Session, scene: Scene
) -> None:
    """An English neighbour with a complete English pair but a procedure title with no English value shows German for all three, and ``de`` names the language."""
    needs = scene.candidate("needs")
    needed = scene.candidate("personalausweis", title={"de": GERMAN_DOCUMENT_TITLE})
    scene.mention(needed, scene.procedure("Ausweis"), excerpt=GERMAN_EXCERPT)
    scene.edge(needs, needed, scene.procedure("Ausweis"))
    _store_english(db_session, needed, unit_hash(db_session, needed))

    [neighbour] = _ingress_of(db_session, needs, "en")

    assert (neighbour.title, neighbour.description, neighbour.procedure_title) == (
        GERMAN_DOCUMENT_TITLE,
        GERMAN_EXCERPT,
        "Ausweis",
    )
    assert neighbour.text_locale == "de"


def test_neighbour_serves_german_for_both_when_its_row_has_no_description(db_session: Session, scene: Scene) -> None:
    """A neighbour whose English row has no description shows German for both, and ``de`` names the language."""
    needs = scene.candidate("needs")
    needed = scene.candidate("personalausweis", title={"de": GERMAN_DOCUMENT_TITLE, "en": ENGLISH_TITLE})
    scene.mention(needed, scene.procedure("Ausweis"), excerpt=GERMAN_EXCERPT)
    scene.edge(needs, needed)
    _store_english(db_session, needed, unit_hash(db_session, needed), description="")
    db_session.flush()

    [neighbour] = _ingress_of(db_session, needs, "en")

    assert (neighbour.title, neighbour.description) == (GERMAN_DOCUMENT_TITLE, GERMAN_EXCERPT)
    assert neighbour.text_locale == "de"


def _source_of(session: Session, scene: Scene, procedure: CatalogueService, code: str) -> CandidateSource:
    """Return the one source of a candidate with a mention on ``procedure``, read for a reader of locale ``code``."""
    candidate = scene.candidate("kindergeld", title={"de": GERMAN_TITLE})
    scene.mention(candidate, procedure, excerpt=GERMAN_EXCERPT)
    repository = PublicCandidateRepository(session)
    mentions = repository.list_candidate_mentions(candidate.id)
    texts = ExcerptBundleReader(BUNDLES).texts(bundle_pointer(*_bundle_columns(candidate)))
    translations = repository.evidence_translations_for(evidence_keys(texts, mentions), code)
    [source] = sources_of(mentions, ResolvedLocale(code=code, enabled={"de", "en"}), translations, texts)
    return source


def test_source_names_english_when_its_procedure_title_has_an_english_value(db_session: Session, scene: Scene) -> None:
    """A source whose procedure title and excerpt have an English value shows them in English, and ``en`` names the language."""
    _store_evidence(db_session, GERMAN_EXCERPT, ENGLISH_EXCERPT)
    source = _source_of(db_session, scene, _english_procedure(scene, "Antrag", "Application"), "en")

    assert source.procedure_title == "Application"
    assert source.text_locale == "en"


def test_source_names_german_when_its_procedure_title_has_no_english_value(db_session: Session, scene: Scene) -> None:
    """A source whose procedure title has no English value shows the German title, and ``de`` names the language."""
    source = _source_of(db_session, scene, scene.procedure("Antrag"), "en")

    assert source.procedure_title == "Antrag"
    assert source.text_locale == "de"


def _bundle_columns(candidate: DiscoveryDocumentCandidate) -> tuple[str | None, str | None, int | None]:
    """Return the three bundle pointer columns of ``candidate``, in the order :func:`bundle_pointer` takes them."""
    return candidate.excerpt_bundle_storage_key, candidate.excerpt_bundle_sha256, candidate.excerpt_bundle_size_bytes
