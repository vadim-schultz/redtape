"""Map document and jurisdiction rows to localized read schemas."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from app.features.documents.domain.neighbours import Neighbour
from app.features.taxonomy.service import TaxonomyService
from app.i18n_resolution import pick_i18n
from app.models.discovery import DiscoveryDocumentCandidate
from app.models.document import Document, DocumentRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentMember
from app.models.taxonomy import Category
from app.schema.document.members import DocumentMemberRead
from app.schema.document.neighbours import DocumentNeighbour
from app.schema.document.read import (
    CategoryTagRead,
    DocumentDetail,
    DocumentSummary,
    JurisdictionPathNode,
    RequirementRead,
)
from app.shared.locale import ResolvedLocale

_FIXED_KIND_LABELS = {
    JurisdictionKind.COUNTRY: "COUNTRY",
    JurisdictionKind.MUNICIPALITY: "MUNICIPALITY",
}


def jurisdiction_kind_label(jurisdiction: Jurisdiction) -> str:
    """Label a jurisdiction; a REGION with the DISTRICT role is shown as DISTRICT."""
    fixed = _FIXED_KIND_LABELS.get(jurisdiction.kind)
    if fixed is not None:
        return fixed
    return "DISTRICT" if "DISTRICT" in (jurisdiction.administrative_roles or []) else "REGION"


@dataclass(frozen=True, slots=True)
class DetailFacts:
    """What a document detail reads besides its row: the jurisdiction path, the persisted category confidence and both neighbour sides."""

    path: Sequence[Jurisdiction]
    confidence: dict[UUID, float]
    ingress: list[DocumentNeighbour]
    egress: list[DocumentNeighbour]


class DocumentReadMapper:
    """Build localized read models from document rows."""

    def __init__(self, taxonomy: TaxonomyService) -> None:
        """Bind the mapper to the taxonomy service used for term labels."""
        self._taxonomy = taxonomy

    def summary(self, doc: Document, locale: ResolvedLocale) -> DocumentSummary:
        """Map a document to its list summary."""
        return DocumentSummary(
            id=doc.id,
            slug=doc.slug,
            title=pick_i18n(doc.title_i18n, locale),
            description=pick_i18n(doc.description_i18n, locale),
        )

    def detail(self, doc: Document, locale: ResolvedLocale, facts: DetailFacts) -> DocumentDetail:
        """Map a document and the facts its detail reads to the detail view."""
        summary = self.summary(doc, locale)
        return DocumentDetail(
            id=doc.id,
            slug=doc.slug,
            title=summary.title,
            description=summary.description,
            official_url=doc.official_url,
            jurisdiction_id=doc.jurisdiction_id,
            jurisdiction_path=[self.path_node(j, locale) for j in facts.path],
            requirements=[self.requirement(edge, locale) for edge in doc.outgoing_requirements],
            categories=self._category_tags(doc.categories, facts.confidence, locale),
            ingress=facts.ingress,
            egress=facts.egress,
        )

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
        summary = self.summary(document, locale)
        return DocumentNeighbour(
            id=document.id,
            slug=document.slug,
            title=summary.title,
            description=summary.description,
            condition=fact.condition,
            is_optional=fact.is_optional,
            excerpt=fact.excerpt,
            basis=fact.basis,
        )

    def requirement(self, edge: DocumentRequirement, locale: ResolvedLocale) -> RequirementRead:
        """Map a requirement edge to its read model."""
        notes = pick_i18n(edge.notes_i18n, locale)
        return RequirementRead(
            id=edge.id,
            required_document=self.summary(edge.required_document, locale),
            notes=notes or None,
        )

    def path_node(self, jurisdiction: Jurisdiction, locale: ResolvedLocale) -> JurisdictionPathNode:
        """Map a jurisdiction to a breadcrumb node."""
        return JurisdictionPathNode(
            code=str(jurisdiction.code or ""),
            name=pick_i18n(jurisdiction.name_i18n, locale),
            kind=jurisdiction_kind_label(jurisdiction),
            openplz_type=jurisdiction.openplz_type,
        )

    def _category_tags(
        self, categories: Sequence[Category], confidence: dict[UUID, float], locale: ResolvedLocale
    ) -> list[CategoryTagRead]:
        """Map canonical document links to localized tags with persisted confidence."""
        return [
            self._taxonomy.to_category_tag(category, locale=locale, confidence=confidence.get(category.id, 1.0))
            for category in sorted(categories, key=lambda item: (-confidence.get(item.id, 1.0), item.code))
        ]
