"""Pydantic models for document API (read-only MVP)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schema.candidate.read import CandidateFlags, CandidateScreenshot, CandidateSource
from app.schema.candidate.translation import CandidateTranslationSummary
from app.schema.document.members import DocumentMemberCard
from app.schema.document.neighbours import DocumentNeighbour
from app.schema.items.page import ItemPage
from app.schema.taxonomy.read import CategoryTagRead
from app.shared.locale import DEFAULT_LOCALE


class DocumentListQuery(BaseModel):
    """Query parameters for listing documents."""

    jurisdiction_id: UUID | None = None
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class DocumentSummary(BaseModel):
    """Lightweight document for lists and references."""

    model_config = ConfigDict(from_attributes=False)

    id: UUID
    slug: str
    title: str
    description: str


class RequirementRead(BaseModel):
    """Requirement edge with resolved required document; ``notes`` are in ``text_locale``, the response language (L2f)."""

    model_config = ConfigDict(from_attributes=False)

    id: UUID
    required_document: DocumentSummary
    notes: str | None
    text_locale: str = DEFAULT_LOCALE


def _no_flags() -> CandidateFlags:
    """Return the flags with none set, the default of a detail that carries no card."""
    return CandidateFlags(has_category=False, has_edges=False, has_snapshot=False, has_screenshot=False)


class DocumentAliasRead(BaseModel):
    """One name that a document is called by, with the locale the name is written in."""

    model_config = ConfigDict(from_attributes=False)

    text: str
    text_locale: str


class DocumentDetail(BaseModel):
    """Full document: its standing fields, its direct requirements, and the ingress and egress lifted from its candidates.

    The standing fields are those of the document card: ``categories`` is the union of the member categories,
    ``confidence`` and ``rating`` are the card's, and ``description`` is the representative's. A singleton reads
    like its candidate. ``text_locale`` names the language of ``description``. ``title`` is the document's own title in
    that language, German when the document has none in it.
    """

    model_config = ConfigDict(from_attributes=False)

    id: UUID
    slug: str
    title: str
    description: str
    official_url: str | None
    jurisdiction_id: UUID
    requirements: list[RequirementRead] = Field(default_factory=list)
    jurisdiction_path: list[JurisdictionPathNode] = Field(default_factory=list)
    categories: list[CategoryTagRead] = Field(default_factory=list)
    flags: CandidateFlags = Field(default_factory=_no_flags)
    rating: float = 0.0
    confidence: float = 0.0
    mention_count: int = 0
    description_source: str | None = None
    text_locale: str = DEFAULT_LOCALE
    representative_candidate_id: UUID | None = None
    group: DocumentGroupRead | None = None
    aliases: list[DocumentAliasRead] = Field(default_factory=list)
    item: ItemPage | None = None
    ingress: list[DocumentNeighbour] = Field(default_factory=list)
    egress: list[DocumentNeighbour] = Field(default_factory=list)
    members: list[DocumentMemberCard] = Field(default_factory=list)
    members_truncated: bool = False
    sources: list[CandidateSource] = Field(default_factory=list)
    screenshots: list[CandidateScreenshot] = Field(default_factory=list)


class JurisdictionPathNode(BaseModel):
    """Resolved jurisdiction breadcrumb node."""

    model_config = ConfigDict(from_attributes=False)

    code: str
    name: str
    kind: str
    openplz_type: str | None = None


class DocumentListResponse(BaseModel):
    """Paginated list response."""

    items: list[DocumentSummary]
    total: int
    offset: int
    limit: int


class GroupLabelSource(Protocol):
    """The two fields of a document group that its read model shows; the ORM row satisfies it without an import."""

    @property
    def code(self) -> str:
        """Return the kebab-case code of the group."""
        ...

    @property
    def label_i18n(self) -> Mapping[str, object]:
        """Return the localized label of the group, keyed by locale."""
        ...


def text_in_locale(values: Mapping[str, object] | None, language: str) -> tuple[str, str]:
    """Return a text of ``values`` and the locale it is written in: ``language``, else German, else any stored locale.

    The locale names the text that is returned, so a label or a note never claims a language it is not written in.
    """
    stored = values or {}
    for code in (language, DEFAULT_LOCALE, *stored):
        value = stored.get(code)
        if isinstance(value, str) and value.strip():
            return value, code
    return "", DEFAULT_LOCALE


class DocumentGroupRead(BaseModel):
    """The group of sibling documents that a document belongs to, with its label and the locale the label is in (L2f)."""

    model_config = ConfigDict(from_attributes=False)

    code: str
    label: str
    text_locale: str = DEFAULT_LOCALE

    @classmethod
    def from_group(cls, group: GroupLabelSource, language: str) -> DocumentGroupRead:
        """Return the read model of ``group`` with its label in ``language``, the response language of its document."""
        label, locale = text_in_locale(group.label_i18n, language)
        return cls(code=group.code, label=label, text_locale=locale)


class DocumentCard(BaseModel):
    """One document in the list, read from its representative member.

    ``confidence`` is the best member confidence times the document's resolution confidence, so it never exceeds
    the best member. ``categories`` is the union of the member categories, each at its highest member score.
    ``mention_count`` sums the members. ``title`` and ``description`` are in ``text_locale``: the representative's
    pair, German for both when the card shows a composed excerpt or when the document's own title has no value in the
    request locale (L2c), or the document's own pair for a memberless document (German for both when it has no complete
    pair in the request locale). The other fields are those of the representative's candidate card. ``translation`` is
    deprecated; read ``text_locale`` instead.
    """

    model_config = ConfigDict(from_attributes=False)

    id: UUID
    slug: str
    title: str
    description: str | None
    text_locale: str = DEFAULT_LOCALE
    description_source: str | None
    categories: list[CategoryTagRead]
    mention_count: int
    confidence: float
    flags: CandidateFlags
    rating: float
    translation: CandidateTranslationSummary | None = Field(default=None, json_schema_extra={"deprecated": True})
    group: DocumentGroupRead | None = None


class DocumentCardListResponse(BaseModel):
    """One page of document cards, in the same shape as the candidate list."""

    model_config = ConfigDict(from_attributes=False)

    items: list[DocumentCard]
    total: int
    offset: int
    limit: int
