"""Composite of the per-aggregate discovery repositories."""

from __future__ import annotations

from app.features.discovery.repositories.activity import ActivityRepository
from app.features.discovery.repositories.artifact_listing import ArtifactListingRepository
from app.features.discovery.repositories.artifacts import ArtifactRepository
from app.features.discovery.repositories.budgets import BudgetRepository
from app.features.discovery.repositories.candidate_completeness_repository import CompletenessRepository
from app.features.discovery.repositories.candidate_listing import CandidateListingRepository
from app.features.discovery.repositories.candidate_sources import CandidateSourceRepository
from app.features.discovery.repositories.candidates import CandidateRepository
from app.features.discovery.repositories.catalogue import CatalogueRepository
from app.features.discovery.repositories.claims import ClaimRepository
from app.features.discovery.repositories.coverage import CoverageRepository
from app.features.discovery.repositories.edges import EdgeRepository
from app.features.discovery.repositories.entities import EntityRepository
from app.features.discovery.repositories.procedure_categories import ProcedureCategoryRepository
from app.features.discovery.repositories.retention import RetentionRepository
from app.features.discovery.repositories.runs import RunRepository
from app.features.discovery.repositories.stale_fetches import StaleFetchRepository
from app.features.discovery.repositories.task_listing import TaskListingRepository
from app.features.discovery.repositories.tasks import TaskRepository


class DiscoveryRepository(
    CatalogueRepository,
    TaskRepository,
    TaskListingRepository,
    EntityRepository,
    ClaimRepository,
    CandidateRepository,
    CandidateListingRepository,
    CandidateSourceRepository,
    CompletenessRepository,
    ActivityRepository,
    ArtifactListingRepository,
    CoverageRepository,
    RunRepository,
    ArtifactRepository,
    BudgetRepository,
    EdgeRepository,
    ProcedureCategoryRepository,
    RetentionRepository,
    StaleFetchRepository,
):
    """One session-bound handle exposing every discovery aggregate repository."""
