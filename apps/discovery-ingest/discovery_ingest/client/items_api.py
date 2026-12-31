"""Item registry routes: read the undecided service keys and put the items that name them."""

from __future__ import annotations

from discovery_ingest.client.http_client import MachineHttpClient
from discovery_ingest.items.models import (
    EntriesPage,
    EntryDecisionPut,
    EntryDecisionRead,
    RegistryKeysResponse,
    RegistryListResponse,
    RegistryPutRequest,
    RegistryPutResponse,
)


class ItemsAPI:
    """Read the undecided keys and put items."""

    def __init__(self, http: MachineHttpClient) -> None:
        """Keep the shared HTTP client."""
        self._http = http

    def registry(self) -> RegistryListResponse:
        """Return every registry item, documents and tasks alike."""
        return self._http.request_model(RegistryListResponse, "GET", "/items/registry")

    def keys_page(self, *, cursor: str | None, limit: int) -> RegistryKeysResponse:
        """Return one page of undecided keys after ``cursor``, or the first page when it is ``None``."""
        return self._http.request_model(RegistryKeysResponse, "GET", "/items/keys", params=_page_params(cursor, limit))

    def put(self, body: RegistryPutRequest) -> RegistryPutResponse:
        """Put the items and unnamed keys of ``body``; a repeat of the same body changes nothing."""
        return self._http.request_model(RegistryPutResponse, "PUT", "/items", json=body.model_dump(mode="json"))

    def entries_page(self, *, cursor: str | None, limit: int) -> EntriesPage:
        """Return one page of distinct entry texts after ``cursor``, or the first page when it is ``None``."""
        return self._http.request_model(EntriesPage, "GET", "/items/entries", params=_page_params(cursor, limit))

    def put_decision(self, text_sha256: str, body: EntryDecisionPut) -> EntryDecisionRead:
        """Put the decision of one entry text; the API refuses a version it does not approve with 409."""
        return self._http.request_model(
            EntryDecisionRead,
            "PUT",
            f"/items/entries/{text_sha256}/decision",
            json=body.model_dump(mode="json"),
        )


def _page_params(cursor: str | None, limit: int) -> dict[str, str | int]:
    """Return the query of one page: its size, and the cursor after which it starts when there is one."""
    params: dict[str, str | int] = {"limit": limit}
    if cursor is not None:
        params["cursor"] = cursor
    return params
