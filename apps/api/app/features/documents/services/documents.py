"""Document read use cases: the filters of the list and the localized detail of one document."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from pydantic import JsonValue

from app.features.documents.domain.card import text_in
from app.features.documents.domain.neighbours import merge_neighbours
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_cards import DocumentCardAssembler
from app.features.documents.services.document_links import DocumentLinkMapper, DocumentMemberReader
from app.features.documents.services.document_read import DetailFacts, DocumentReadMapper
from app.models.document import Document, DocumentRequirement
from app.models.resolution import DocumentGroup
from app.schema.document.members import DocumentMemberListResponse
from app.schema.document.neighbours import DocumentNeighbour
from app.schema.document.read import DocumentDetail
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


class DocumentService:
    """Read-only document logic for localized details."""

    def __init__(
        self,
        repository: DocumentRepository,
        cards: DocumentCardAssembler,
        members: DocumentMemberReader | None = None,
    ) -> None:
        """Bind the service to its repository, the card assembler and, for the member fields, the member reader.

        Without a ``members`` reader a detail carries its standing fields and no member cards, sources or captures.
        """
        self._repo = repository
        self._cards = cards
        self._members = members
        self._reader = DocumentReadMapper()
        self._links = DocumentLinkMapper()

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
        group = self._group_of(doc)
        companions = {doc.id: _companion_texts(group, doc.outgoing_requirements, resolved.code)}
        card = self._cards.cards([doc], locale=resolved, category_codes=(), companions=companions)[0]
        detail = self._reader.detail(doc, resolved, self._facts(doc, resolved, group), card)
        if self._members is None:
            return detail
        return detail.model_copy(update=self._members.fields(doc, resolved))

    def _group_of(self, doc: Document) -> DocumentGroup | None:
        """Return the group of ``doc``, or ``None`` when it has none."""
        if doc.group_id is None:
            return None
        return self._repo.groups_of({doc.group_id}).get(doc.group_id)

    def _moved(self, document_id: UUID) -> DocumentMoved | None:
        """Return the redirect of a tombstone to its survivor, or ``None`` when the survivor is not live."""
        survivor_id = self._repo.live_survivor_id(document_id)
        return None if survivor_id is None else DocumentMoved(survivor_id)

    def list_members(
        self, *, document_id: UUID, locale: ResolvedLocale
    ) -> DocumentMemberListResponse | DocumentMoved | None:
        """Return the candidates behind a live document, its survivor's redirect for a tombstone, or ``None``."""
        if not self._repo.is_live(document_id):
            return self._moved(document_id)
        return DocumentMemberListResponse(
            items=[
                self._links.member(member, candidate, locale)
                for member, candidate in self._repo.member_rows(document_id)
            ]
        )

    def _facts(self, doc: Document, locale: ResolvedLocale, group: DocumentGroup | None) -> DetailFacts:
        """Return what the detail of ``doc`` reads besides its card: the path, the neighbours, the aliases and the group."""
        ingress, egress = self._neighbours(doc.id, locale)
        return DetailFacts(
            path=self._repo.get_jurisdiction_path(jurisdiction_id=doc.jurisdiction_id),
            ingress=ingress,
            egress=egress,
            aliases=self._repo.aliases_of(doc.id),
            group=group,
        )

    def _neighbours(
        self, document_id: UUID, locale: ResolvedLocale
    ) -> tuple[list[DocumentNeighbour], list[DocumentNeighbour]]:
        """Return the ingress and egress of ``document_id``: its candidate edges lifted to live documents and merged."""
        ingress = merge_neighbours(self._repo.ingress_edges(document_id))
        egress = merge_neighbours(self._repo.egress_edges(document_id))
        documents = self._repo.live_documents({fact.document_id for fact in (*ingress, *egress)})
        return self._links.neighbours(ingress, documents, locale), self._links.neighbours(egress, documents, locale)


def _companion_texts(
    group: DocumentGroup | None, requirements: Sequence[DocumentRequirement], code: str
) -> list[str | None]:
    """Return the texts in ``code`` that a detail shows beside its card: the group label and each note that has a value."""
    values: list[Mapping[str, JsonValue] | None] = [] if group is None else [group.label_i18n]
    values.extend(edge.notes_i18n for edge in requirements if edge.notes_i18n)
    return [text_in(item, code) for item in values]
