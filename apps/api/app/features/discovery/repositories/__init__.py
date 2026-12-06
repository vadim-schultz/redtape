"""Discovery persistence, split by aggregate."""

from __future__ import annotations

from app.features.discovery.domain.artifact_filter import ArtifactFilter
from app.features.discovery.domain.artifact_values import ArtifactTotals, NewArtifact
from app.features.discovery.domain.task_summary import TaskStatusCounts, TaskSummary
from app.features.discovery.repositories.activity import ActivityRepository, FetchLogEntry, NewEvent
from app.features.discovery.repositories.artifact_listing import ArtifactListingRepository
from app.features.discovery.repositories.artifacts import ArtifactRepository
from app.features.discovery.repositories.budgets import BudgetRepository, LedgerKey, LedgerState
from app.features.discovery.repositories.candidate_completeness_repository import CompletenessRepository
from app.features.discovery.repositories.candidate_filter import CandidateFilter
from app.features.discovery.repositories.candidate_listing import CandidateListingRepository
from app.features.discovery.repositories.candidate_sort import LEGACY_SORTS, CandidateSort, CandidateSortKey
from app.features.discovery.repositories.candidate_source_filter import CandidateSourceFilter
from app.features.discovery.repositories.candidate_sources import (
    CandidateSourceRepository,
    CandidateSourceRow,
    CandidateSourceRows,
)
from app.features.discovery.repositories.candidates import CandidateRepository
from app.features.discovery.repositories.catalogue import CatalogueRepository
from app.features.discovery.repositories.claims import ClaimRepository
from app.features.discovery.repositories.composite import DiscoveryRepository
from app.features.discovery.repositories.coverage import CoverageRepository, DiscoveryCoverageCounts
from app.features.discovery.repositories.edges import EdgeRepository, EdgeRow
from app.features.discovery.repositories.entities import EntityRepository
from app.features.discovery.repositories.queue_metrics import QueueMetricsRepository
from app.features.discovery.repositories.runs import RunReport, RunRepository
from app.features.discovery.repositories.task_listing import Page, TaskListingRepository
from app.features.discovery.repositories.tasks import TaskRepository, TaskTarget

__all__ = [
    "ActivityRepository",
    "ArtifactFilter",
    "ArtifactListingRepository",
    "ArtifactRepository",
    "ArtifactTotals",
    "BudgetRepository",
    "CandidateFilter",
    "CandidateListingRepository",
    "CandidateRepository",
    "CandidateSort",
    "CandidateSourceFilter",
    "CandidateSourceRepository",
    "CandidateSourceRow",
    "CandidateSourceRows",
    "CandidateSortKey",
    "CatalogueRepository",
    "ClaimRepository",
    "CompletenessRepository",
    "CoverageRepository",
    "DiscoveryCoverageCounts",
    "DiscoveryRepository",
    "EdgeRepository",
    "EdgeRow",
    "EntityRepository",
    "FetchLogEntry",
    "LEGACY_SORTS",
    "LedgerKey",
    "LedgerState",
    "NewArtifact",
    "NewEvent",
    "Page",
    "QueueMetricsRepository",
    "RunReport",
    "RunRepository",
    "TaskListingRepository",
    "TaskRepository",
    "TaskStatusCounts",
    "TaskSummary",
    "TaskTarget",
]
