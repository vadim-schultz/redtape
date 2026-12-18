"""Dependency providers for the discovery feature."""

from __future__ import annotations

from datetime import timedelta
from typing import Literal
from uuid import UUID

from litestar.di import Provide
from litestar.params import Parameter
from sqlalchemy.orm import Session

from app.config import settings
from app.features.auth.dependencies import provide_machine_principal
from app.features.auth.dependencies import router_dependencies as auth_dependencies
from app.features.discovery.adapters.budget_meter import ledger_meter
from app.features.discovery.flow.service import FlowService, FlowSources
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.artifact_read import ArtifactReadService
from app.features.discovery.services.artifact_upload import ArtifactUploadService
from app.features.discovery.services.budget_access import BudgetApiService
from app.features.discovery.services.budgets import BudgetService
from app.features.discovery.services.candidate import CandidateService
from app.features.discovery.services.candidate_admin import CandidateAdminService
from app.features.discovery.services.candidate_emit import DiscoveryCandidateEmitService
from app.features.discovery.services.catalogue_upsert import CatalogueUpsertService
from app.features.discovery.services.claim_ingest import ClaimIngest
from app.features.discovery.services.dependency_helpers import artifact_upload_policy
from app.features.discovery.services.edge import EdgeService
from app.features.discovery.services.emit import DiscoveryEmitService
from app.features.discovery.services.excerpt_bundle import ExcerptBundleWriter
from app.features.discovery.services.machine import DiscoveryMachineService
from app.features.discovery.services.machine_lists import (
    MachineArtifactQuery,
    MachineCandidateQuery,
    MachineCandidateSourceQuery,
)
from app.features.discovery.services.page_reads import ProcedurePageReads
from app.features.discovery.services.procedure_categories import ProcedureCategoryService
from app.features.discovery.services.retention import DiscoveryRetentionService
from app.features.discovery.services.run import DiscoveryRunService
from app.features.discovery.services.task_queue import TaskQueue
from app.features.documents.dependencies import router_dependencies as document_dependencies
from app.features.events.dependencies import router_dependencies as event_dependencies
from app.features.search.services.search import SearchTextService
from app.features.suggestions.dependencies import (
    provide_suggestion_repository,
    provide_suggestion_service,
)
from app.features.suggestions.services.suggestion import SuggestionService
from app.features.taxonomy.service import TaxonomyService
from app.features.translation.dependencies import provide_snapshot_enqueuer, provide_translation_enqueuer
from app.features.translation.services.enqueue import TranslationEnqueuer
from app.features.translation.services.snapshot_enqueue import SnapshotEnqueuer
from app.models.discovery import DiscoveryArtifactKind, DiscoveryCandidateStatus
from app.shared.object_store import ObjectStore
from app.shared.object_store.http import InjectedObjectStore
from app.shared.object_store.provider import get_object_store
from app.shared.paging import PageParams


def provide_discovery_repository(session: Session) -> DiscoveryRepository:
    """Bind a discovery repository to the request session."""
    return DiscoveryRepository(session)


def provide_discovery_machine_service(
    discovery_repository: DiscoveryRepository, object_store: InjectedObjectStore
) -> DiscoveryMachineService:
    """Build the machine service with its upsert, queue and claim collaborators and the refresh age of fetched pages."""
    return DiscoveryMachineService(
        discovery_repository,
        CatalogueUpsertService(discovery_repository, object_store),
        TaskQueue(discovery_repository),
        ClaimIngest(discovery_repository, object_store),
        refresh_max_age=timedelta(days=settings.refresh_max_age_days),
    )


def provide_discovery_retention_service(discovery_repository: DiscoveryRepository) -> DiscoveryRetentionService:
    """Build the retention service over the repository, with the configured window for fetch logs and events."""
    return DiscoveryRetentionService(discovery_repository, retention=timedelta(days=settings.event_retention_days))


def provide_procedure_page_reads(discovery_repository: DiscoveryRepository) -> ProcedurePageReads:
    """Build the procedure page reads other features use, over the discovery repository."""
    return ProcedurePageReads(discovery_repository)


def provide_discovery_candidate_service(
    discovery_repository: DiscoveryRepository,
    taxonomy_service: TaxonomyService,
    translation_enqueuer: TranslationEnqueuer,
    object_store: InjectedObjectStore,
) -> CandidateService:
    """Build the candidate service with the taxonomy it tags against, the translation enqueuer and the metered store."""
    session = discovery_repository.session
    return CandidateService(
        discovery_repository,
        taxonomy_service,
        SearchTextService.for_session(session, object_store),
        translation_enqueuer,
    )


def provide_discovery_edge_service(discovery_repository: DiscoveryRepository) -> EdgeService:
    """Build the edge service over the discovery repository."""
    return EdgeService(discovery_repository)


def provide_excerpt_bundle_writer(
    discovery_repository: DiscoveryRepository, object_store: InjectedObjectStore
) -> ExcerptBundleWriter:
    """Build the writer of candidate excerpt bundles over the discovery repository and the metered store."""
    return ExcerptBundleWriter(discovery_repository, object_store)


def provide_discovery_procedure_category_service(
    discovery_repository: DiscoveryRepository, taxonomy_service: TaxonomyService
) -> ProcedureCategoryService:
    """Build the procedure category service over the discovery repository and the taxonomy that vets codes."""
    return ProcedureCategoryService(discovery_repository, taxonomy_service)


def provide_discovery_candidate_admin_service(
    discovery_repository: DiscoveryRepository, taxonomy_service: TaxonomyService
) -> CandidateAdminService:
    """Build the candidate admin service with the taxonomy it reads."""
    return CandidateAdminService(discovery_repository, taxonomy_service)


def provide_discovery_candidate_emit_service(
    discovery_repository: DiscoveryRepository,
    suggestion_service: SuggestionService,
) -> DiscoveryCandidateEmitService:
    """Build the candidate emit service, which tags candidates through the suggestion service."""
    return DiscoveryCandidateEmitService(discovery_repository, suggestion_service)


def provide_discovery_artifact_upload_service(
    discovery_repository: DiscoveryRepository, object_store: InjectedObjectStore, snapshot_enqueuer: SnapshotEnqueuer
) -> ArtifactUploadService:
    """Build the artifact upload service with the object store, the configured byte cap and the snapshot listener."""
    return ArtifactUploadService(discovery_repository, object_store, artifact_upload_policy(snapshot_enqueuer))


def provide_discovery_artifact_read_service(
    discovery_repository: DiscoveryRepository, object_store: InjectedObjectStore
) -> ArtifactReadService:
    """Build the artifact read service over the repository, the object store and the configured byte cap."""
    return ArtifactReadService(discovery_repository, object_store, max_bytes=settings.object_store_max_bytes)


def provide_discovery_budget_service(discovery_repository: DiscoveryRepository) -> BudgetService:
    """Build the budget ledger service over the discovery repository."""
    return BudgetService(discovery_repository)


def provide_discovery_budget_api_service(discovery_budget_service: BudgetService) -> BudgetApiService:
    """Build the budget API service over the budget ledger."""
    return BudgetApiService(discovery_budget_service)


def provide_metered_object_store(discovery_budget_service: BudgetService) -> ObjectStore | None:
    """Override of the shared ``object_store`` dependency: every operation is counted in the budget ledger."""
    return get_object_store(ledger_meter(discovery_budget_service))


def provide_discovery_run_service(discovery_repository: DiscoveryRepository) -> DiscoveryRunService:
    """Build the run service over the discovery repository."""
    return DiscoveryRunService(discovery_repository)


def provide_discovery_emit_service(
    discovery_repository: DiscoveryRepository,
    suggestion_service: SuggestionService,
) -> DiscoveryEmitService:
    """Build the emit service, which tags suggestions through the suggestion service."""
    return DiscoveryEmitService(discovery_repository, suggestion_service)


def provide_discovery_flow_service(
    discovery_repository: DiscoveryRepository,
    discovery_budget_service: BudgetService,
    discovery_artifact_read_service: ArtifactReadService,
) -> FlowService:
    """Build the pipeline flow service over the repository, the queues, the artifact reads and the budget ledger."""
    sources = FlowSources(discovery_repository, discovery_budget_service, discovery_artifact_read_service)
    return FlowService(sources)


def provide_machine_candidate_query(
    page: PageParams,
    status: DiscoveryCandidateStatus | None = Parameter(query="status", default=None),
    min_mentions: int | None = Parameter(query="min_mentions", default=None, ge=0),
) -> MachineCandidateQuery:
    """Collect the machine candidate list parameters and the page into one query."""
    return MachineCandidateQuery(status=status, min_mentions=min_mentions, offset=page.offset, limit=page.limit)


def provide_machine_candidate_source_query(
    page: PageParams,
    missing: Literal["screenshot"] | None = Parameter(query="missing", default=None),
    host: str | None = Parameter(query="host", default=None, min_length=1, max_length=253),
    candidate_id: UUID | None = Parameter(query="candidate_id", default=None),
    service_ids: list[UUID] | None = Parameter(query="catalogue_service_id", default=None, max_items=20),
) -> MachineCandidateSourceQuery:
    """Collect the candidate sources list parameters and the page into one query."""
    return MachineCandidateSourceQuery(
        missing=missing,
        host=host,
        candidate_id=candidate_id,
        service_ids=service_ids,
        offset=page.offset,
        limit=page.limit,
    )


def provide_machine_artifact_query(
    page: PageParams,
    kind: DiscoveryArtifactKind | None = Parameter(query="kind", default=None),
    host: str | None = Parameter(query="host", default=None, min_length=1, max_length=253),
) -> MachineArtifactQuery:
    """Collect the artifact list parameters and the page into one query."""
    return MachineArtifactQuery(kind=kind, host=host, offset=page.offset, limit=page.limit)


router_dependencies = {
    **auth_dependencies,
    **document_dependencies,
    **event_dependencies,
    "discovery_repository": Provide(provide_discovery_repository, sync_to_thread=False),
    "procedure_page_reads": Provide(provide_procedure_page_reads, sync_to_thread=False),
    "translation_enqueuer": Provide(provide_translation_enqueuer, sync_to_thread=False),
    "snapshot_enqueuer": Provide(provide_snapshot_enqueuer, sync_to_thread=False),
    "discovery_machine_service": Provide(provide_discovery_machine_service, sync_to_thread=False),
    "discovery_retention_service": Provide(provide_discovery_retention_service, sync_to_thread=False),
    "discovery_candidate_service": Provide(provide_discovery_candidate_service, sync_to_thread=False),
    "discovery_edge_service": Provide(provide_discovery_edge_service, sync_to_thread=False),
    "discovery_excerpt_bundle_writer": Provide(provide_excerpt_bundle_writer, sync_to_thread=False),
    "discovery_procedure_category_service": Provide(provide_discovery_procedure_category_service, sync_to_thread=False),
    "discovery_candidate_admin_service": Provide(provide_discovery_candidate_admin_service, sync_to_thread=False),
    "discovery_candidate_emit_service": Provide(provide_discovery_candidate_emit_service, sync_to_thread=False),
    "discovery_artifact_upload_service": Provide(provide_discovery_artifact_upload_service, sync_to_thread=False),
    "discovery_artifact_read_service": Provide(provide_discovery_artifact_read_service, sync_to_thread=False),
    "discovery_budget_service": Provide(provide_discovery_budget_service, sync_to_thread=False),
    "discovery_budget_api_service": Provide(provide_discovery_budget_api_service, sync_to_thread=False),
    "object_store": Provide(provide_metered_object_store, sync_to_thread=False),
    "discovery_run_service": Provide(provide_discovery_run_service, sync_to_thread=False),
    "discovery_emit_service": Provide(provide_discovery_emit_service, sync_to_thread=False),
    "discovery_flow_service": Provide(provide_discovery_flow_service, sync_to_thread=False),
    "suggestion_repository": Provide(provide_suggestion_repository, sync_to_thread=False),
    "suggestion_service": Provide(provide_suggestion_service, sync_to_thread=False),
    "machine_principal": Provide(provide_machine_principal, sync_to_thread=False),
}
