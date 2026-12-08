"""The machine routes the resolution worker uses, the queue and the neuron ledger, over one shared connection."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

import httpx
from pydantic import SecretStr

from discovery_ingest.client.budget_api import BudgetAPI
from discovery_ingest.client.http_client import MachineHttpClient
from discovery_ingest.resolution.api import ResolutionAPI

if TYPE_CHECKING:
    from discovery_ingest.config import IngestSettings


class ResolutionMachine:
    """Reach the resolution queue and the budget ledger through one connection, grouped by API area."""

    def __init__(self, base_url: str, api_key: SecretStr, *, transport: httpx.BaseTransport | None = None) -> None:
        """Open one HTTP client for both areas; ``transport`` is the test seam."""
        self._http = MachineHttpClient(base_url, api_key, transport=transport)
        self.resolution = ResolutionAPI(self._http)
        self.budget = BudgetAPI(self._http)

    @classmethod
    def from_settings(cls, settings: IngestSettings) -> Self:
        """Build the machine from the discovery URL and key in ``settings``."""
        return cls(settings.discovery_api_url, settings.discovery_api_key)

    def close(self) -> None:
        """Close the shared connection pool."""
        self._http.close()

    def __enter__(self) -> Self:
        """Return the machine for a ``with`` block."""
        return self

    def __exit__(self, *_: object) -> None:
        """Close the connection pool when the block ends."""
        self.close()
