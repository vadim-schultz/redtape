"""HTTP handlers of the resolution machine routes: workers claim packets, post verdicts and read the queue summary."""

from __future__ import annotations

from litestar import Controller, get, post
from litestar.status_codes import HTTP_200_OK

from app.features.auth.domain.principal import MachinePrincipal
from app.features.discovery.controllers.database_headroom import DB_WRITE_GUARDS
from app.features.discovery.controllers.guards import require_discovery_machine
from app.features.resolution.services.queue import ResolutionQueue
from app.schema.resolution.machine import (
    MAX_BODY_BYTES,
    ResolutionClaimRequest,
    ResolutionClaimResponse,
    ResolutionCompleteRequest,
    ResolutionCompleteResponse,
    ResolutionSummaryClaimResponse,
    ResolutionSummaryResponse,
    SummaryCompleteRequest,
)
from app.shared.object_store.http import object_store_exception_handlers


class ResolutionMachineController(Controller):
    """Lease resolution packets to a machine key, settle the verdicts it posts and report the queue."""

    path = "/"
    guards = [require_discovery_machine]
    request_max_body_size = MAX_BODY_BYTES

    @post("/claim", sync_to_thread=True, status_code=HTTP_200_OK, guards=DB_WRITE_GUARDS)
    def claim(
        self, resolution_queue: ResolutionQueue, machine_principal: MachinePrincipal, data: ResolutionClaimRequest
    ) -> ResolutionClaimResponse:
        """Lease up to ``limit`` candidates to the calling key; each ambiguous one comes back as a packet."""
        return resolution_queue.claim(machine_principal.api_key.id, data.limit)

    @post(
        "/complete",
        sync_to_thread=True,
        status_code=HTTP_200_OK,
        guards=DB_WRITE_GUARDS,
        exception_handlers=object_store_exception_handlers,
    )
    def complete(
        self,
        resolution_queue: ResolutionQueue,
        machine_principal: MachinePrincipal,
        data: ResolutionCompleteRequest,
    ) -> ResolutionCompleteResponse:
        """Settle the posted verdicts; each item answers ``applied`` or ``rejected`` with a reason."""
        return resolution_queue.complete(machine_principal.api_key.id, data.items)

    @post("/summary/claim", sync_to_thread=True, status_code=HTTP_200_OK, guards=DB_WRITE_GUARDS)
    def summary_claim(
        self, resolution_queue: ResolutionQueue, machine_principal: MachinePrincipal, data: ResolutionClaimRequest
    ) -> ResolutionSummaryClaimResponse:
        """Lease up to ``limit`` summary tasks to the calling key; each one whose document needs a summary comes back with its excerpts."""
        return resolution_queue.claim_summaries(machine_principal.api_key.id, data.limit)

    @post("/summary/complete", sync_to_thread=True, status_code=HTTP_200_OK, guards=DB_WRITE_GUARDS)
    def summary_complete(
        self,
        resolution_queue: ResolutionQueue,
        machine_principal: MachinePrincipal,
        data: SummaryCompleteRequest,
    ) -> ResolutionCompleteResponse:
        """Settle the posted summary results; each item answers ``applied`` or ``rejected`` with a reason."""
        return resolution_queue.complete_summaries(machine_principal.api_key.id, data.items)

    @get("/summary", sync_to_thread=True, status_code=HTTP_200_OK)
    def summary(self, resolution_queue: ResolutionQueue) -> ResolutionSummaryResponse:
        """Count the resolution queue so a workflow can stop early when nothing is ready."""
        return resolution_queue.summary()
