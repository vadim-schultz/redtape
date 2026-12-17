"""Machine HTTP handlers that write catalogue rows, entities, claims and runs, emit candidates and prune retention."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from litestar import Controller, post
from litestar.status_codes import HTTP_200_OK, HTTP_201_CREATED

from app.features.auth.domain.principal import MachinePrincipal
from app.features.discovery.controllers.database_headroom import DB_WRITE_GUARDS
from app.features.discovery.controllers.guards import require_discovery_machine
from app.features.discovery.services.emit import DiscoveryEmitService
from app.features.discovery.services.machine import DiscoveryMachineService
from app.features.discovery.services.retention import DiscoveryRetentionService
from app.features.discovery.services.run import DiscoveryRunService
from app.schema.discovery.machine import (
    CatalogueBatchRequest,
    CatalogueBatchResponse,
    CatalogueEmitResponse,
    ClaimAppendRequest,
    ClaimAppendResponse,
    EntityUpsertRequest,
    EntityUpsertResponse,
    RetentionPruneResponse,
    RunFinishRequest,
    RunRead,
    RunStartRequest,
)
from app.shared.object_store.http import object_store_exception_handlers


class DiscoveryMachineIngestController(Controller):
    """Machine clients write catalogue rows, entities, claims and runs, emit candidates and prune retention."""

    path = "/"
    guards = [require_discovery_machine]

    @post(
        "/catalogue/batch",
        sync_to_thread=True,
        status_code=HTTP_201_CREATED,
        exception_handlers=object_store_exception_handlers,
    )
    def batch_catalogue(
        self,
        discovery_machine_service: DiscoveryMachineService,
        data: CatalogueBatchRequest,
    ) -> CatalogueBatchResponse:
        """Upsert a batch of catalogue rows."""
        return discovery_machine_service.batch_upsert(data)

    @post("/retention/prune", sync_to_thread=True, status_code=HTTP_200_OK)
    def prune_retention(
        self,
        discovery_retention_service: DiscoveryRetentionService,
    ) -> RetentionPruneResponse:
        """Delete fetch logs and events past the retention window, keeping the latest fetch of every target."""
        totals = discovery_retention_service.prune(now=datetime.now(UTC))
        return RetentionPruneResponse(fetch_logs_deleted=totals.fetch_logs, events_deleted=totals.events)

    @post("/runs", sync_to_thread=True, status_code=HTTP_201_CREATED)
    def start_run(
        self,
        discovery_run_service: DiscoveryRunService,
        data: RunStartRequest,
    ) -> RunRead:
        """Start a discovery run for the calling machine."""
        return discovery_run_service.start(data)

    @post("/runs/{run_id:uuid}/finish", sync_to_thread=True, status_code=HTTP_200_OK)
    def finish_run(
        self,
        discovery_run_service: DiscoveryRunService,
        run_id: UUID,
        data: RunFinishRequest,
    ) -> RunRead:
        """Close a discovery run with its outcome."""
        return discovery_run_service.finish(run_id, data)

    @post("/entities", sync_to_thread=True, status_code=HTTP_201_CREATED, guards=DB_WRITE_GUARDS)
    def upsert_entity(
        self,
        discovery_machine_service: DiscoveryMachineService,
        data: EntityUpsertRequest,
    ) -> EntityUpsertResponse:
        """Create or update one entity from the request."""
        return discovery_machine_service.upsert_entity(data)

    @post("/claims", sync_to_thread=True, status_code=HTTP_201_CREATED, guards=DB_WRITE_GUARDS)
    def append_claim(
        self,
        discovery_machine_service: DiscoveryMachineService,
        data: ClaimAppendRequest,
    ) -> ClaimAppendResponse:
        """Append one claim to the staging pipeline."""
        return discovery_machine_service.append_claim(data)

    @post("/catalogue/{catalogue_id:uuid}/emit", sync_to_thread=True, status_code=HTTP_200_OK)
    def emit_catalogue(
        self,
        discovery_emit_service: DiscoveryEmitService,
        machine_principal: MachinePrincipal,
        catalogue_id: UUID,
    ) -> CatalogueEmitResponse:
        """Emit the suggestions of one catalogue row under the calling machine key."""
        return discovery_emit_service.emit_catalogue(catalogue_id, api_key=machine_principal.api_key)
