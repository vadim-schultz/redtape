"""Machine HTTP handlers for document candidates."""

from __future__ import annotations

from functools import partial
from uuid import UUID

from litestar import Controller, get, post
from litestar.di import Provide
from litestar.status_codes import HTTP_200_OK

from app.features.auth.domain.principal import MachinePrincipal
from app.features.discovery.controllers.database_headroom import DB_WRITE_GUARDS
from app.features.discovery.controllers.guards import require_discovery_machine
from app.features.discovery.dependencies import (
    provide_machine_candidate_query,
    provide_machine_candidate_source_query,
)
from app.features.discovery.services.candidate import CandidateService
from app.features.discovery.services.candidate_admin import CandidateAdminService
from app.features.discovery.services.candidate_emit import DiscoveryCandidateEmitService
from app.features.discovery.services.edge import EdgeService
from app.features.discovery.services.excerpt_bundle import ExcerptBundleWriter
from app.features.discovery.services.machine_lists import (
    MachineCandidateQuery,
    MachineCandidateSourceQuery,
    list_machine_candidate_sources,
    list_machine_candidates,
)
from app.features.discovery.services.procedure_categories import ProcedureCategoryService
from app.schema.discovery.candidate_edges import CandidateEdgesRequest, CandidateEdgesResponse
from app.schema.discovery.candidate_emit import CandidateEmitPreview, CandidateEmitRequest, CandidateEmitResponse
from app.schema.discovery.candidate_sources import CandidateSourceListResponse
from app.schema.discovery.candidates import (
    CandidateMentionsRequest,
    CandidateMentionsResponse,
    ProcedureCategoriesRequest,
    ProcedureCategoriesResponse,
)
from app.schema.discovery.read import CandidateListResponse


class DiscoveryCandidateMachineController(Controller):
    """Workers report where documents are mentioned and emit reviewed candidates."""

    path = "/candidates"
    guards = [require_discovery_machine]

    @post("/mentions", sync_to_thread=True, status_code=HTTP_200_OK, guards=DB_WRITE_GUARDS)
    def record_mentions(
        self,
        discovery_candidate_service: CandidateService,
        discovery_excerpt_bundle_writer: ExcerptBundleWriter,
        data: CandidateMentionsRequest,
    ) -> CandidateMentionsResponse:
        """Record where documents are mentioned; each candidate's bundle is put before its rows, so a refused put writes none."""
        pending = discovery_excerpt_bundle_writer.put_for_mentions(data)
        attach = partial(discovery_excerpt_bundle_writer.attach, pending)
        return discovery_candidate_service.record_mentions(data, attach)

    @post("/procedure-categories", sync_to_thread=True, status_code=HTTP_200_OK, guards=DB_WRITE_GUARDS)
    def record_procedure_categories(
        self,
        discovery_procedure_category_service: ProcedureCategoryService,
        data: ProcedureCategoriesRequest,
    ) -> ProcedureCategoriesResponse:
        """Store the category codes each procedure page states; the batch is written all or nothing."""
        return discovery_procedure_category_service.record(data)

    @post("/edges", sync_to_thread=True, status_code=HTTP_200_OK, guards=DB_WRITE_GUARDS)
    def record_edges(
        self,
        discovery_edge_service: EdgeService,
        discovery_excerpt_bundle_writer: ExcerptBundleWriter,
        data: CandidateEdgesRequest,
    ) -> CandidateEdgesResponse:
        """Record staged edges; each endpoint's bundle is put before the rows, so a refused put writes none."""
        pending = discovery_excerpt_bundle_writer.put_for_edges(data)
        response = discovery_edge_service.record_edges(data)
        discovery_excerpt_bundle_writer.attach(pending)
        return response

    @get(
        "/",
        sync_to_thread=True,
        dependencies={"discovery_query": Provide(provide_machine_candidate_query, sync_to_thread=False)},
    )
    def select_candidates(
        self,
        discovery_candidate_admin_service: CandidateAdminService,
        discovery_query: MachineCandidateQuery,
    ) -> CandidateListResponse:
        """Page through candidates for workers, optionally filtered by status and minimum mentions."""
        return list_machine_candidates(discovery_candidate_admin_service, discovery_query)

    @get(
        "/sources",
        sync_to_thread=True,
        dependencies={"discovery_query": Provide(provide_machine_candidate_source_query, sync_to_thread=False)},
    )
    def select_candidate_sources(
        self,
        discovery_candidate_admin_service: CandidateAdminService,
        discovery_query: MachineCandidateSourceQuery,
    ) -> CandidateSourceListResponse:
        """Page through procedures with candidate mentions, narrowed by missing screenshot, host or candidate."""
        return list_machine_candidate_sources(discovery_candidate_admin_service, discovery_query)

    @get("/{candidate_id:uuid}/emit-preview", sync_to_thread=True)
    def preview_emit(
        self,
        discovery_candidate_emit_service: DiscoveryCandidateEmitService,
        candidate_id: UUID,
    ) -> CandidateEmitPreview:
        """Return what emitting one candidate would create, for workers, without writing."""
        return discovery_candidate_emit_service.preview(candidate_id)

    @post("/emit", sync_to_thread=True, status_code=HTTP_200_OK)
    def emit_candidates(
        self,
        discovery_candidate_emit_service: DiscoveryCandidateEmitService,
        machine_principal: MachinePrincipal,
        data: CandidateEmitRequest,
    ) -> CandidateEmitResponse:
        """Emit a batch of candidates under the machine's API key and total the outcomes."""
        return discovery_candidate_emit_service.emit_batch(data.candidate_ids, machine_principal.api_key)
