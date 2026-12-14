"""Read the rows of one page of document cards: each kind once for the whole page, in one batch."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID

from app.features.candidates.domain.card_builder import CardContext, card_for, german_title
from app.features.candidates.repositories import CardRow
from app.features.candidates.services.card_context import CardContextBuilder
from app.features.documents.domain.card import GermanText
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_page import DocumentPage
from app.models.document import Document
from app.schema.candidate import CandidateCard
from app.shared.locale import ResolvedLocale


class DocumentPageReader:
    """Read the members, cards, excerpts, links, groups, notes and translations of a page of documents."""

    def __init__(self, repository: DocumentRepository, contexts: CardContextBuilder) -> None:
        """Bind the reader to the document repository and the candidate card context."""
        self._repo = repository
        self._contexts = contexts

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
            excerpts=self._repo.member_excerpts(document_ids),
            links=self._repo.category_links(_memberless_ids(documents, members)),
            groups=self._repo.groups_of(_group_ids(documents)),
            notes=self._repo.requirement_notes_of(document_ids),
            translations=self._repo.member_translations_in(document_ids, locale.code),
            locale=locale,
        )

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
