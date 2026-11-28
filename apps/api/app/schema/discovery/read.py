"""Read models for discovery admin HTTP responses."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from app.models.discovery import (
    DiscoveryCandidateStatus,
    DiscoveryMentionRole,
)
from app.schema.candidate import CandidateFlags

JsonObject = dict[str, JsonValue]


class CatalogueSummaryChips(BaseModel):
    """Aggregate counts for catalogue index chips."""

    total: int
    by_source: dict[str, int] = Field(default_factory=dict)
    by_pipeline_stage: dict[str, int] = Field(default_factory=dict)


class TaskCountsRead(BaseModel):
    """Task totals grouped by current status."""

    total: int
    pending: int
    claimed: int
    completed: int
    failed: int


class CandidateCountsRead(BaseModel):
    """Document candidate totals by lifecycle status, plus their mentions."""

    total: int
    staged: int
    emitted: int
    mentions: int


class LlmOutcomesRead(BaseModel):
    """Completed ``llm_extract`` tasks by what the model run produced."""

    extracted: int
    no_documents: int
    login_wall: int
    no_content: int


class ArtifactTotalsRead(BaseModel):
    """Artifact count and stored bytes of one kind."""

    count: int
    bytes: int


class ArtifactCoverageRead(BaseModel):
    """Stored artifacts per kind against the storage cap."""

    by_kind: dict[str, ArtifactTotalsRead]
    total_bytes: int
    bytes_cap: int


class DiscoveryRunRead(BaseModel):
    """Operational run record as shown to operators."""

    id: UUID
    kind: str
    status: str
    started_at: datetime
    finished_at: datetime | None = None
    claimed_count: int
    completed_count: int
    failed_count: int
    skipped_count: int
    remaining_count: int | None = None
    stop_reason: str | None = None
    error_detail: str | None = None

    model_config = ConfigDict(from_attributes=True)


class CandidateRead(BaseModel):
    """Document candidate with the number of procedures mentioning it."""

    model_config = ConfigDict(from_attributes=False)

    id: UUID
    jurisdiction_id: UUID
    key: str
    title_i18n: dict[str, str]
    official_url: str | None
    status: DiscoveryCandidateStatus
    suggestion_id: UUID | None
    mention_count: int
    created_at: datetime
    updated_at: datetime


class CandidateListItemRead(CandidateRead):
    """A listed candidate with its roles, jurisdiction name and completeness flags."""

    roles: list[DiscoveryMentionRole]
    jurisdiction_name_i18n: dict[str, str]
    completeness: int
    complete: bool
    flags: CandidateFlags


class CandidateListResponse(BaseModel):
    """Paginated document candidates."""

    items: list[CandidateListItemRead]
    total: int
    offset: int
    limit: int


