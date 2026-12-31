"""Read the rows of one page of document cards: each kind once for the whole page, in one batch."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID

from app.features.candidates.domain.card_builder import CardContext, card_for, german_title
from app.features.candidates.repositories import CardRow
from app.features.candidates.services.card_context import CardContextBuilder
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader, bundled_excerpts
from app.features.documents.domain.card import GermanText
from app.features.documents.domain.summary import MemberExcerpt
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_page import DocumentPage
from app.features.documents.services.member_translations import MemberTranslationReader
from app.features.documents.services.static_text import StaticTextReader
from app.models.document import Document
from app.schema.candidate import CandidateCard
from app.shared.locale import ResolvedLocale


def member_excerpts(
    repository: DocumentRepository, excerpts: ExcerptBundleReader, document_ids: Sequence[UUID]
) -> dict[UUID, list[MemberExcerpt]]:
    """Return the mention excerpts of each document's members, best role first; each text is read from its member's bundle."""
    flat = [
        (document_id, ref) for document_id, refs in repository.member_mentions(document_ids).items() for ref in refs
    ]
    texts = bundled_excerpts(excerpts, [ref.bundled for _, ref in flat])
    grouped: dict[UUID, list[MemberExcerpt]] = {}
    for (document_id, ref), text in zip(flat, texts, strict=True):
        grouped.setdefault(document_id, []).append(MemberExcerpt(text, ref.role_rank, ref.source, ref.source_title))
    return grouped


class DocumentPageReader:
    """Read the members, cards, excerpts, links, groups, notes and translations of a page of documents."""

    def __init__(
        self,
        repository: DocumentRepository,
        contexts: CardContextBuilder,
        excerpts: ExcerptBundleReader,
        texts: StaticTextReader,
        translations: MemberTranslationReader,
    ) -> None:
        """Bind the reader to the document repository, the candidate card context, the member bundles, the text blobs and the translations."""
        self._repo = repository
        self._contexts = contexts
        self._excerpts = excerpts
        self._texts = texts
        self._translations = translations

    def read(
        self, documents: Sequence[Document], locale: ResolvedLocale, category_codes: Sequence[str]
    ) -> DocumentPage:
        """Return the page of ``documents``; ``category_codes`` select the member confidence."""
        document_ids = [document.id for document in documents]
        members = self._repo.member_candidate_ids(document_ids)
        cards, sources = self._member_cards(_distinct(members), locale, category_codes)
        return DocumentPage(
            members=members,
            cards=cards,
            sources=sources,
            excerpts=member_excerpts(self._repo, self._excerpts, document_ids),
            links=self._repo.category_links(_memberless_ids(documents, members)),
            groups=self._repo.groups_of(_group_ids(documents)),
            notes=self._notes(document_ids),
            translations=self._translations.of_documents(document_ids, locale.code),
            locale=locale,
        )

    def _notes(self, document_ids: Sequence[UUID]) -> dict[UUID, list[Mapping[str, str]]]:
        """Return the non-empty requirement notes of each document, each read through its notes pointer."""
        grouped: dict[UUID, list[Mapping[str, str]]] = {}
        for document_id, edges in self._repo.requirements_with_notes_of(document_ids).items():
            notes: list[Mapping[str, str]] = [text for text in map(self._texts.notes_of, edges) if text]
            if notes:
                grouped[document_id] = notes
        return grouped

    def _member_cards(
        self, candidate_ids: Sequence[UUID], locale: ResolvedLocale, category_codes: Sequence[str]
    ) -> tuple[dict[UUID, CandidateCard], dict[UUID, GermanText]]:
        """Return the cards of the members and their German texts, read in one batch for the page."""
        if not candidate_ids:
            return {}, {}
        context = self._contexts.for_candidates(candidate_ids, locale)
        rows = self._repo.member_card_rows(candidate_ids, category_codes)
        cards = {row.candidate.id: card_for(row, context) for row in rows}
        sources = {row.candidate.id: _member_german_text(row, context) for row in rows}
        return cards, sources


def _memberless_ids(documents: Sequence[Document], members: Mapping[UUID, Sequence[UUID]]) -> list[UUID]:
    """Return the ids of the documents of the page that have no member."""
    return [document.id for document in documents if not members.get(document.id)]


def _group_ids(documents: Sequence[Document]) -> set[UUID]:
    """Return the ids of the groups that the documents of the page belong to."""
    return {document.group_id for document in documents if document.group_id is not None}


def _distinct(members: Mapping[UUID, Sequence[UUID]]) -> list[UUID]:
    """Return every member candidate id of the page once, in the order first seen."""
    return list(dict.fromkeys(candidate_id for ids in members.values() for candidate_id in ids))


def _member_german_text(row: CardRow, context: CardContext) -> GermanText:
    """Return the German title and excerpt of the member of ``row``, the text its summary is composed from."""
    return GermanText(german_title(row.candidate.title_i18n), context.describe(row.candidate.id)[0])
