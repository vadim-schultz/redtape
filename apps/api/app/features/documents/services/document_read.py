"""Map document and jurisdiction rows to localized read schemas."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TypedDict

from app.i18n_resolution import pick_i18n
from app.models.document import Document, DocumentRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentAlias
from app.schema.candidate import CandidateFlags
from app.schema.document.neighbours import DocumentNeighbour
from app.schema.document.read import (
    DocumentAliasRead,
    DocumentCard,
    DocumentDetail,
    DocumentGroupRead,
    DocumentSummary,
    JurisdictionPathNode,
    RequirementRead,
)
from app.schema.taxonomy.read import CategoryTagRead
from app.shared.locale import DEFAULT_LOCALE, ResolvedLocale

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
    """What a document detail reads besides its card: the jurisdiction path, both neighbour sides and its aliases."""

    path: Sequence[Jurisdiction]
    ingress: list[DocumentNeighbour]
    egress: list[DocumentNeighbour]
    aliases: Sequence[DocumentAlias]


class _StandingFields(TypedDict):
    """The fields a detail takes from its card: the members' shared fields, or the document's own row without members."""

    categories: list[CategoryTagRead]
    flags: CandidateFlags
    rating: float
    confidence: float
    mention_count: int
    description: str
    text_locale: str
    description_source: str | None
    group: DocumentGroupRead | None


def _own_title(values: Mapping[str, str] | None, text_locale: str) -> str:
    """Return the document's own title in ``text_locale``, German when the document has none in that locale."""
    stored = values or {}
    if stored.get(text_locale, "").strip():
        return stored[text_locale]
    return stored.get(DEFAULT_LOCALE, "")


def _standing_fields(card: DocumentCard) -> _StandingFields:
    """Return the standing fields of ``card`` in the shape the detail stores them."""
    return {
        "categories": card.categories,
        "flags": card.flags,
        "rating": card.rating,
        "confidence": card.confidence,
        "mention_count": card.mention_count,
        "description": card.description or "",
        "text_locale": card.text_locale,
        "description_source": card.description_source,
        "group": card.group,
    }


class DocumentReadMapper:
    """Build localized read models from document rows."""

    def summary(self, doc: Document, locale: ResolvedLocale) -> DocumentSummary:
        """Map a document to its list summary."""
        return DocumentSummary(
            id=doc.id,
            slug=doc.slug,
            title=pick_i18n(doc.title_i18n, locale),
            description=pick_i18n(doc.description_i18n, locale),
        )

    def detail(self, doc: Document, locale: ResolvedLocale, facts: DetailFacts, card: DocumentCard) -> DocumentDetail:
        """Map a document, its card and the facts its detail reads to the detail view."""
        return DocumentDetail(
            id=doc.id,
            slug=doc.slug,
            title=_own_title(doc.title_i18n, card.text_locale),
            official_url=doc.official_url,
            jurisdiction_id=doc.jurisdiction_id,
            jurisdiction_path=[self.path_node(j, locale) for j in facts.path],
            requirements=[self.requirement(edge, locale) for edge in doc.outgoing_requirements],
            ingress=facts.ingress,
            egress=facts.egress,
            representative_candidate_id=doc.representative_candidate_id,
            aliases=[DocumentAliasRead(text=row.text, text_locale=row.locale) for row in facts.aliases],
            **_standing_fields(card),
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
