"""Map the neighbours and the members of a document to read models; both read rows beside the document itself."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID

from app.features.documents.domain.neighbours import Neighbour
from app.i18n_resolution import pick_i18n
from app.models.discovery import DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.resolution import DocumentMember
from app.schema.document.members import DocumentMemberRead
from app.schema.document.neighbours import DocumentNeighbour
from app.shared.locale import ResolvedLocale


class DocumentLinkMapper:
    """Build the neighbour and member read models of a document."""

    def member(
        self, member: DocumentMember, candidate: DiscoveryDocumentCandidate, locale: ResolvedLocale
    ) -> DocumentMemberRead:
        """Map one member and its candidate to the member read model, with the candidate's localized title."""
        return DocumentMemberRead(
            id=candidate.id,
            key=candidate.key,
            title=pick_i18n(candidate.title_i18n, locale),
            confidence=member.confidence,
            method=member.method,
        )

    def neighbours(
        self, facts: Sequence[Neighbour], documents: Mapping[UUID, Document], locale: ResolvedLocale
    ) -> list[DocumentNeighbour]:
        """Map the neighbours whose document is in ``documents``, ordered by title then id; the others are dropped."""
        mapped = [
            self.neighbour(fact, documents[fact.document_id], locale) for fact in facts if fact.document_id in documents
        ]
        return sorted(mapped, key=lambda item: (item.title.casefold(), item.id))

    def neighbour(self, fact: Neighbour, document: Document, locale: ResolvedLocale) -> DocumentNeighbour:
        """Map one neighbour and the document it names to its read model."""
        return DocumentNeighbour(
            id=document.id,
            slug=document.slug,
            title=pick_i18n(document.title_i18n, locale),
            description=pick_i18n(document.description_i18n, locale),
            condition=fact.condition,
            is_optional=fact.is_optional,
            excerpt=fact.excerpt,
            basis=fact.basis,
        )
