"""Machine HTTP handlers that read the catalogue, the stale-fetch list, the task summary and extraction state."""

from __future__ import annotations

from uuid import UUID

from litestar import Controller, get
from litestar.params import Parameter
from litestar.status_codes import HTTP_200_OK

from app.features.discovery.controllers.guards import require_discovery_machine
from app.features.discovery.domain.task_target import ExtractedText
from app.features.discovery.services.machine import DiscoveryMachineService
from app.models.discovery import DiscoveryTaskKind
from app.schema.discovery.machine import (
    TEXT_HASH_PATTERN,
    CatalogueMachineRead,
    StaleFetchesResponse,
    TaskSummaryResponse,
    TextExtractedResponse,
)

STALE_FETCH_LIMIT = 50
"""Pages listed per request when the caller names no limit; the weekly run passes its own bound."""
STALE_FETCH_CEILING = 500
"""The most pages one listing may return."""


class DiscoveryMachineReadController(Controller):
    """Machine clients read catalogue rows, the stale-fetch list, the task summary and extraction state."""

    path = "/"
    guards = [require_discovery_machine]

    @get("/catalogue/{catalogue_id:uuid}", sync_to_thread=True, status_code=HTTP_200_OK)
    def get_catalogue(
        self,
        discovery_machine_service: DiscoveryMachineService,
        catalogue_id: UUID,
    ) -> CatalogueMachineRead:
        """Return one catalogue row in the shape machine clients read it."""
        return discovery_machine_service.get_catalogue_for_machine(catalogue_id)

    @get("/catalogue/stale-fetches", sync_to_thread=True, status_code=HTTP_200_OK)
    def stale_fetches(
        self,
        discovery_machine_service: DiscoveryMachineService,
        limit: int = Parameter(query="limit", default=STALE_FETCH_LIMIT, ge=1, le=STALE_FETCH_CEILING),
    ) -> StaleFetchesResponse:
        """List the portal pages due a weekly refresh, stalest first, at most ``limit``, with the key their fetches go under."""
        return discovery_machine_service.stale_fetches(limit)

    @get("/tasks/summary", sync_to_thread=True, status_code=HTTP_200_OK)
    def tasks_summary(
        self,
        discovery_machine_service: DiscoveryMachineService,
        kinds: list[DiscoveryTaskKind] | None = None,
    ) -> TaskSummaryResponse:
        """Count the task queue for the given kinds without leasing anything."""
        return discovery_machine_service.task_summary(kinds)

    @get("/tasks/text-extracted", sync_to_thread=True, status_code=HTTP_200_OK)
    def text_extracted(
        self,
        discovery_machine_service: DiscoveryMachineService,
        catalogue_service_id: UUID,
        target_url: str = Parameter(min_length=1, max_length=500),
        input_key: str = Parameter(min_length=1, max_length=128),
        text_hash: str = Parameter(pattern=TEXT_HASH_PATTERN),
    ) -> TextExtractedResponse:
        """Report whether a completed extraction of the page under ``input_key`` already read the same cleaned text."""
        extracted = ExtractedText(
            catalogue_service_id=catalogue_service_id, target_url=target_url, input_key=input_key, text_hash=text_hash
        )
        return discovery_machine_service.text_extracted(extracted)
