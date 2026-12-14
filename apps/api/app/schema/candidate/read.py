"""Read models of the public candidate API: a ranked card, and the detail with its neighbours and sources."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.discovery import DiscoveryEdgeBasis, DiscoveryMentionRole
from app.schema.candidate.translation import CandidateTranslationSummary
from app.schema.search import SearchMode
from app.schema.taxonomy.read import CategoryTagRead
from app.shared.locale import DEFAULT_LOCALE


class CandidateFlags(BaseModel):
    """The four completeness flags of a candidate."""

    model_config = ConfigDict(from_attributes=False)

    has_category: bool
    has_edges: bool
    has_snapshot: bool
    has_screenshot: bool


class CandidateCard(BaseModel):
    """One candidate in the ranked list; ``confidence`` is its best score among the selected codes, else overall.

    ``similarity`` (0..1) is the vector leg's cosine rescaled to its cut-off; ``null`` without a vector hit.
    ``score`` (0..1, four decimals) is the combined ranking score; it equals ``confidence`` outside a search.
    ``flags`` are the four completeness flags of the candidate.
    ``rating`` (0..1, four decimals) blends the flags, ``confidence`` and ``similarity``; it is for display only and never orders the list.
    ``title`` and ``description`` are in ``text_locale``: the request locale when a translation is served, German otherwise.
    ``translation`` is deprecated: it says a stored translation exists for the request locale, and is ``null`` for German
    readers. Read ``text_locale`` instead.
    """

    model_config = ConfigDict(from_attributes=False)

    id: UUID
    key: str
    title: str
    description: str | None
    text_locale: str = DEFAULT_LOCALE
    description_source: str | None
    categories: list[CategoryTagRead]
    mention_count: int
    confidence: float
    score: float
    similarity: float | None
    flags: CandidateFlags
    rating: float
    translation: CandidateTranslationSummary | None = Field(default=None, json_schema_extra={"deprecated": True})


class CandidateListResponse(BaseModel):
    """One page of candidate cards; ``total`` counts the full filtered result (the relevance pool for a search)."""

    model_config = ConfigDict(from_attributes=False)

    items: list[CandidateCard]
    total: int
    offset: int
    limit: int
    search_mode: SearchMode


class CandidateNeighbour(BaseModel):
    """A document one edge away, merged over the procedures that state the edge.

    ``title``, ``description``, ``procedure_title``, ``excerpt`` and ``condition`` are in ``text_locale``: the request locale
    when every one of them has a value there, German for all of them otherwise.
    """

    model_config = ConfigDict(from_attributes=False)

    id: UUID
    title: str
    description: str | None
    text_locale: str = DEFAULT_LOCALE
    condition: str | None
    is_optional: bool
    excerpt: str
    basis: DiscoveryEdgeBasis
    procedure_title: str


class CandidateSource(BaseModel):
    """The best mention of the candidate on one procedure; ``portal_url`` is only ever http or https.

    ``procedure_title``, ``excerpt`` and ``condition`` are in ``text_locale``: the request locale when every one of them has
    a value there, German for all of them otherwise.
    """

    model_config = ConfigDict(from_attributes=False)

    procedure_title: str
    text_locale: str = DEFAULT_LOCALE
    portal_url: str | None
    role: DiscoveryMentionRole
    excerpt: str
    condition: str | None
    is_optional: bool


class CandidateScreenshot(BaseModel):
    """The relative public proxy path of one screenshot and when it was fetched."""

    model_config = ConfigDict(from_attributes=False)

    url: str
    fetched_at: datetime


class CandidateDetail(CandidateCard):
    """A candidate with the documents it needs (ingress) and the documents that need it (egress).

    ``screenshots`` is the candidate's screenshot history, newest first, at most the keep limit.
    ``screenshot`` is the newest of them on the legacy route and stays until both deploys have moved (D13).
    """

    ingress: list[CandidateNeighbour] = Field(default_factory=list)
    ingress_truncated: bool = False
    egress: list[CandidateNeighbour] = Field(default_factory=list)
    egress_truncated: bool = False
    sources: list[CandidateSource] = Field(default_factory=list)
    screenshot: CandidateScreenshot | None = None
    screenshots: list[CandidateScreenshot] = Field(default_factory=list)
