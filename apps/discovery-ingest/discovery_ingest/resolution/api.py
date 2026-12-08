"""Resolution routes: claim packets, post verdicts and count the queue."""

from __future__ import annotations

from collections.abc import Sequence

from discovery_ingest.client.http_client import MachineHttpClient
from discovery_ingest.resolution.models import (
    ClaimResponse,
    CompleteItem,
    CompleteRequest,
    CompleteResponse,
    ResolutionSummary,
)


class ResolutionAPI:
    """The machine routes of the resolution queue; a refusal raises :class:`DiscoveryMachineApiError`."""

    def __init__(self, http: MachineHttpClient) -> None:
        """Keep the shared HTTP client."""
        self._http = http

    def claim(self, limit: int) -> ClaimResponse:
        """Lease up to ``limit`` packets to this API key."""
        return self._http.request_model(ClaimResponse, "POST", "/resolution/claim", json={"limit": limit})

    def complete(self, items: Sequence[CompleteItem]) -> CompleteResponse:
        """Post verdicts; every item answers ``applied`` or ``rejected`` with a reason."""
        body = CompleteRequest(items=list(items))
        return self._http.request_model(
            CompleteResponse, "POST", "/resolution/complete", json=body.model_dump(mode="json")
        )

    def summary(self) -> ResolutionSummary:
        """Count the resolution queue without leasing anything."""
        return self._http.request_model(ResolutionSummary, "GET", "/resolution/summary")
