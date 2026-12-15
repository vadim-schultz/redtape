"""Response models for the admin pipeline flow route."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.discovery import DiscoverySource, DiscoveryTaskKind
from app.schema.discovery.read import (
    ArtifactCoverageRead,
    CandidateCountsRead,
    CatalogueSummaryChips,
    DiscoveryRunRead,
    LlmOutcomesRead,
    TaskCountsRead,
)
from app.schema.translation.admin import TranslationLocaleCoverage

FlowStageState = Literal[
    "dead",
    "budget_stopped",
    "throttled",
    "blocked",
    "starved",
    "overdue",
    "backlogged",
    "flowing",
    "idle",
]
"""The stage states, named as ``app.features.discovery.flow.domain.state.StageState`` names them."""

FlowResource = Literal[
    "r2_class_a",
    "r2_class_b",
    "browser_seconds",
    "neurons",
    "actions_minutes",
    "azure_translator_chars",
]
"""The budget resources, named as ``app.features.discovery.domain.budget_resources.BudgetResource`` names them."""


class FlowLastRunRead(BaseModel):
    """The newest run of a stage's run stage."""

    status: Literal["running", "succeeded", "failed"]
    stop_reason: str | None
    started_at: datetime
    finished_at: datetime | None


class FlowFailureRead(BaseModel):
    """One failed task of a stage: its kind, its catalogue source, its target and its last attempt."""

    id: UUID
    kind: DiscoveryTaskKind
    source: DiscoverySource
    target_url: str
    attempt_count: int
    result_note: str | None
    updated_at: datetime


class FlowStageRead(BaseModel):
    """One stage: its state, ready work, failures of the last day, last run, task counts and newest failures."""

    id: str
    label: str
    state: FlowStageState
    ready: int
    failed_24h: int
    last_run: FlowLastRunRead | None
    tasks: TaskCountsRead | None
    recent_failures: list[FlowFailureRead]


class FlowTranslationRead(BaseModel):
    """Translation coverage: the candidates with a German card, the pages with a snapshot, and each locale's counts."""

    denominator: int
    snapshot_denominator: int
    locales: list[TranslationLocaleCoverage]


class FlowEdgeRead(BaseModel):
    """One edge: how many tasks its target took in the last day, and whether an operator command alone feeds it."""

    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    from_stage: str = Field(alias="from")
    to: str
    tasks_created_24h: int
    manual_only: bool


class FlowAllotmentRead(BaseModel):
    """One allotment: its period, whether the period is exhausted, its use, its cap and the spend of the last day."""

    resource: FlowResource
    period: str
    exhausted: bool
    used: float
    cap: int | None
    spent_by_stage: dict[str, float]


class FlowHeadroomRead(BaseModel):
    """Unused headroom: a stage with ready work draws on an allotment with room left."""

    resource: FlowResource
    stage: str


class FlowCandidatesRead(CandidateCountsRead):
    """Document candidate totals, plus the catalogue rows that are ready to emit."""

    emit_ready: int


class FlowSummary(BaseModel):
    """The totals of the catalogue, the candidates, the coverage counters and the last successful run."""

    catalogue: CatalogueSummaryChips
    candidates: FlowCandidatesRead
    sources: dict[str, int]
    tasks: TaskCountsRead
    llm_outcomes: LlmOutcomesRead
    artifacts: ArtifactCoverageRead
    fetch_attempts_total: int
    stale_claims: int
    stale_runs: int
    failures_by_source: dict[str, int]
    last_successful_run: DiscoveryRunRead | None


class FlowResponse(FlowSummary):
    """The whole pipeline flow: stages, edges, allotments, unused headroom, translation and the summary totals."""

    stages: list[FlowStageRead]
    edges: list[FlowEdgeRead]
    allotments: list[FlowAllotmentRead]
    unused_headroom: list[FlowHeadroomRead]
    translation: FlowTranslationRead
