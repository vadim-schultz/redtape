"""Read-only discovery admin HTTP handlers."""

from __future__ import annotations

from litestar import Controller, get

from app.features.discovery.controllers.guards import DISCOVERY_ADMIN_GUARDS
from app.features.discovery.flow.service import FlowService
from app.schema.discovery.flow import FlowResponse


class DiscoveryAdminController(Controller):
    """Allowlisted operators review the staging pipeline."""

    path = "/"
    guards = DISCOVERY_ADMIN_GUARDS

    @get("/flow", sync_to_thread=True)
    def flow(self, discovery_flow_service: FlowService) -> FlowResponse:
        """Describe the pipeline: every stage with its state and last run, the edges, the allotments and the unused headroom."""
        return discovery_flow_service.flow()
