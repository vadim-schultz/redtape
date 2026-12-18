"""Dependency providers for the public candidate view."""

from __future__ import annotations

from litestar.di import Provide
from sqlalchemy.orm import Session

from app.config import settings
from app.features.candidates.domain.search_plan import SearchPlanner
from app.features.candidates.repositories import PublicCandidateRepository
from app.features.candidates.services.candidates import CandidateReadService
from app.features.candidates.services.screenshot import ScreenshotService
from app.features.discovery.dependencies import (
    provide_discovery_artifact_read_service,
    provide_discovery_budget_service,
    provide_discovery_repository,
    provide_metered_object_store,
)
from app.features.discovery.services.artifact_read import ArtifactReadService
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader
from app.features.search.dependencies import InjectedQueryEmbedder, provide_query_embedder
from app.features.search.domain.params import RetrievalParams
from app.features.taxonomy.dependencies import router_dependencies as taxonomy_dependencies
from app.features.taxonomy.service import TaxonomyService
from app.features.translation.repositories.snapshot import SnapshotRepository
from app.features.translation.repositories.source import SourceRepository
from app.features.translation.services.document_read import DocumentTranslationReadService
from app.features.translation.services.read import TranslationReadService
from app.shared.object_store.http import InjectedObjectStore


def provide_candidate_repository(session: Session) -> PublicCandidateRepository:
    """Bind a public candidate repository to the request session."""
    return PublicCandidateRepository(session)


def provide_search_planner(query_embedder: InjectedQueryEmbedder) -> SearchPlanner:
    """Build the search planner over the shared query embedder and the current search settings."""
    return SearchPlanner(query_embedder, RetrievalParams.from_settings(settings), settings.search_hybrid_enabled)


def provide_candidate_service(
    candidate_repository: PublicCandidateRepository,
    taxonomy_service: TaxonomyService,
    search_planner: SearchPlanner,
    object_store: InjectedObjectStore,
) -> CandidateReadService:
    """Bind the public candidate read service to its repository, the taxonomy, the search planner and the bundles."""
    return CandidateReadService(
        candidate_repository, taxonomy_service, search_planner, ExcerptBundleReader(object_store)
    )


def provide_candidate_screenshot_service(
    candidate_repository: PublicCandidateRepository, object_store: InjectedObjectStore
) -> ScreenshotService:
    """Bind the screenshot service to the candidate repository and the object store."""
    return ScreenshotService(candidate_repository, object_store)


def provide_translation_read_service(
    candidate_repository: PublicCandidateRepository, session: Session, object_store: InjectedObjectStore
) -> TranslationReadService:
    """Bind the stored-translation read service to the candidate repository's index, the German sources and the store."""
    return TranslationReadService(candidate_repository, SourceRepository(session), object_store)


def provide_document_translation_service(
    candidate_service: CandidateReadService,
    discovery_artifact_read_service: ArtifactReadService,
    session: Session,
    object_store: InjectedObjectStore,
) -> DocumentTranslationReadService:
    """Bind the document read to the candidate service, the discovery artifact service, the snapshot index and the store."""
    index = SnapshotRepository(session)
    return DocumentTranslationReadService(candidate_service, discovery_artifact_read_service, index, object_store)


router_dependencies = {
    **taxonomy_dependencies,
    "discovery_repository": Provide(provide_discovery_repository, sync_to_thread=False),
    "discovery_budget_service": Provide(provide_discovery_budget_service, sync_to_thread=False),
    "object_store": Provide(provide_metered_object_store, sync_to_thread=False),
    "query_embedder": Provide(provide_query_embedder, sync_to_thread=False),
    "search_planner": Provide(provide_search_planner, sync_to_thread=False),
    "candidate_repository": Provide(provide_candidate_repository, sync_to_thread=False),
    "candidate_service": Provide(provide_candidate_service, sync_to_thread=False),
    "candidate_screenshot_service": Provide(provide_candidate_screenshot_service, sync_to_thread=False),
    "translation_read_service": Provide(provide_translation_read_service, sync_to_thread=False),
    "discovery_artifact_read_service": Provide(provide_discovery_artifact_read_service, sync_to_thread=False),
    "document_translation_service": Provide(provide_document_translation_service, sync_to_thread=False),
}
