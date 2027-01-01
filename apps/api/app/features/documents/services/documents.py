"""Document read use cases: the filters of the list and the localized detail of one document."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.features.discovery.services.excerpt_stored import ExcerptBundleReader, bundled_entries
from app.features.documents.domain.card import MemberTranslation, members_complete, response_locale
from app.features.documents.domain.item_page_port import ItemPagePort
from app.features.documents.domain.neighbours import LiftedEdge, LiftedEdgeRef, merge_neighbours
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_cards import DocumentCardAssembler
from app.features.documents.services.document_links import DocumentLinkMapper, DocumentMemberReader, listed_title
from app.features.documents.services.document_read import DetailFacts, DocumentReadMapper
from app.features.documents.services.member_translations import MemberTranslationReader
from app.features.documents.services.static_text import StaticTextReader
from app.models.document import Document
from app.models.resolution import DocumentOrigin
from app.schema.document.members import DocumentMemberListResponse, DocumentMemberRead
from app.schema.document.neighbours import DocumentNeighbour
from app.schema.document.read import DocumentDetail
from app.schema.items.page import UsedForPage
from app.shared.locale import ResolvedLocale


@dataclass(frozen=True)
class DocumentFilters:
    """Optional jurisdiction scope and canonical category narrowing for the document list."""

    jurisdiction_id: UUID | None = None
    municipality_code: str | None = None
    category_codes: Sequence[str] = ()


@dataclass(frozen=True, slots=True)
class DocumentMoved:
    """A tombstoned document id whose survivor is live: the one hop that a client follows."""

    survivor_id: UUID


@dataclass(frozen=True, slots=True)
class DocumentReaders:
    """The optional readers of a document detail: the member reader, the bundles, the text blobs, the item page and the member translations.

    Each field that is ``None`` leaves its part of the detail empty, as an unconfigured store does.
    """

    members: DocumentMemberReader | None = None
    excerpts: ExcerptBundleReader | None = None
    texts: StaticTextReader | None = None
    items: ItemPagePort | None = None
    translations: MemberTranslationReader | None = None


class DocumentService:
    """Read-only document logic for localized details."""

    def __init__(
        self,
        repository: DocumentRepository,
        cards: DocumentCardAssembler,
        readers: DocumentReaders | None = None,
    ) -> None:
        """Bind the service to its repository, the card assembler and its optional readers.

        Without a ``members`` reader a detail carries its standing fields and no member cards, sources or captures.
        Without ``excerpts`` the neighbours carry empty excerpts, as an unconfigured store gives. Without ``texts`` a
        description or notes pointer raises, because no store is configured. Without ``items`` a detail carries no
        item page, and the used-for route answers nothing.
        """
        readers = DocumentReaders() if readers is None else readers
        self._repo = repository
        self._cards = cards
        self._members = readers.members
        self._excerpts = ExcerptBundleReader(None) if readers.excerpts is None else readers.excerpts
        self._texts = StaticTextReader(None) if readers.texts is None else readers.texts
        self._items = readers.items
        self._translations = (
            MemberTranslationReader(repository, None) if readers.translations is None else readers.translations
        )
        self._reader = DocumentReadMapper(self._texts)
        self._links = DocumentLinkMapper(self._texts)

    def get_document_detail(
        self,
        *,
        document_id: UUID,
        locale: str,
        enabled_locales: set[str],
    ) -> DocumentDetail | DocumentMoved | None:
        """Return the localized detail of a live document, its redirect when it is a tombstone, or ``None``."""
        doc = self._repo.get_by_id(document_id)
        if doc is None:
            return None
        if doc.merged_into_id is not None:
            return self._moved(document_id)
        resolved = ResolvedLocale(code=locale, enabled=enabled_locales)
        card = self._cards.detail_card(doc, locale=resolved)
        detail = self._with_item(doc, self._reader.detail(doc, resolved, self._facts(doc, resolved), card), locale)
        if self._members is None:
            return detail
        language = ResolvedLocale(code=card.text_locale, enabled=resolved.enabled)
        return detail.model_copy(update=self._members.fields(doc, language))

    def used_for(self, *, document_id: UUID, offset: int, limit: int, locale: str) -> UsedForPage | None:
        """Return one window of the used-for lines of a registry document in ``locale``, or ``None`` for any other document."""
        if self._items is None:
            return None
        return self._items.used_for(document_id, offset=offset, limit=limit, locale=locale)

    def _with_item(self, doc: Document, detail: DocumentDetail, locale: str) -> DocumentDetail:
        """Return ``detail`` with the item page of a registry document in ``locale``; every other document carries none."""
        if self._items is None or doc.origin is not DocumentOrigin.REGISTRY:
            return detail
        return detail.model_copy(update={"item": self._items.page(doc.id, locale=locale)})

    def _moved(self, document_id: UUID) -> DocumentMoved | None:
        """Return the redirect of a tombstone to its survivor, or ``None`` when the survivor is not live."""
        survivor_id = self._repo.live_survivor_id(document_id)
        return None if survivor_id is None else DocumentMoved(survivor_id)

    def list_members(
        self, *, document_id: UUID, locale: ResolvedLocale
    ) -> DocumentMemberListResponse | DocumentMoved | None:
        """Return the candidates behind a live document, its survivor's redirect for a tombstone, or ``None``.

        The titles are in one language: English only when every member has an English title and description (L2f).
        """
        if not self._repo.is_live(document_id):
            return self._moved(document_id)
        translations = self._translations.of_documents([document_id], locale.code).get(document_id, [])
        return DocumentMemberListResponse(items=self._listed(document_id, locale.code, translations))

    def _listed(
        self, document_id: UUID, code: str, translations: Sequence[MemberTranslation]
    ) -> list[DocumentMemberRead]:
        """Return the members of ``document_id`` with their titles in one language, English only when all members have it."""
        rows = self._repo.member_rows(document_id)
        language = response_locale(
            code,
            texts=(),
            members_are_complete=members_complete([candidate.id for _, candidate in rows], translations),
        )
        by_candidate = {row.candidate_id: row for row in translations}
        return [
            self._links.member(member, candidate, listed_title(candidate, by_candidate.get(candidate.id), language))
            for member, candidate in rows
        ]

    def _facts(self, doc: Document, locale: ResolvedLocale) -> DetailFacts:
        """Return what the detail of ``doc`` reads besides its card: the jurisdiction path, the neighbours and the aliases."""
        ingress, egress = self._neighbours(doc.id, locale)
        return DetailFacts(
            path=self._repo.get_jurisdiction_path(jurisdiction_id=doc.jurisdiction_id),
            ingress=ingress,
            egress=egress,
            aliases=self._repo.aliases_of(doc.id),
        )

    def _lifted(self, refs: list[LiftedEdgeRef]) -> list[LiftedEdge]:
        """Return the lifted edges of ``refs``, each excerpt and condition read from the bundle of its near candidate."""
        texts = bundled_entries(self._excerpts, [ref.bundled for ref in refs])
        return [ref.lifted(text) for ref, text in zip(refs, texts, strict=True)]

    def _neighbours(
        self, document_id: UUID, locale: ResolvedLocale
    ) -> tuple[list[DocumentNeighbour], list[DocumentNeighbour]]:
        """Return the ingress and egress of ``document_id``: its candidate edges lifted to live documents and merged."""
        ingress = merge_neighbours(self._lifted(self._repo.ingress_edges(document_id)))
        egress = merge_neighbours(self._lifted(self._repo.egress_edges(document_id)))
        documents = self._repo.live_documents({fact.document_id for fact in (*ingress, *egress)})
        return self._links.neighbours(ingress, documents, locale), self._links.neighbours(egress, documents, locale)
