"""Item registry routes: read the undecided service keys and put the items that name them."""

from __future__ import annotations

from uuid import UUID

from discovery_ingest.client.http_client import MachineHttpClient
from discovery_ingest.items.models import (
    DescriptionPut,
    DescriptionPutResponse,
    DescriptionsDuePage,
    DueEmbeddingsPage,
    EmbeddingsPut,
    EmbeddingsPutResponse,
    EntriesPage,
    EntryDecisionPut,
    EntryDecisionRead,
    RefreshPageResponse,
    RegistryKeysResponse,
    RegistryListResponse,
    RegistryPutRequest,
    RegistryPutResponse,
)
from discovery_ingest.json_types import JsonObject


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

    def due_descriptions(self, *, cursor: str | None, limit: int) -> DescriptionsDuePage:
        """Return one page of registry items whose description is due, after ``cursor`` or from the first item."""
        return self._http.request_model(
            DescriptionsDuePage, "GET", "/items/descriptions/due", params=_page_params(cursor, limit)
        )

    def put_description(self, document_id: UUID, body: DescriptionPut) -> DescriptionPutResponse:
        """Put the German description of one registry item; the API answers stored, unchanged or stale."""
        return self._http.request_model(
            DescriptionPutResponse,
            "PUT",
            f"/items/{document_id}/description",
            json=body.model_dump(mode="json"),
        )

    def refresh(self, *, cursor: UUID | None, limit: int) -> RefreshPageResponse:
        """Refresh one page of registry items after ``cursor``, or the first page when it is ``None``."""
        body: JsonObject = {"cursor": None if cursor is None else str(cursor), "limit": limit}
        return self._http.request_model(RefreshPageResponse, "POST", "/items/refresh", json=body)

    def embeddings_due(self, *, cursor: str | None, limit: int) -> DueEmbeddingsPage:
        """Return one page of item texts that have no vector of the configured model, after ``cursor`` or from the start."""
        return self._http.request_model(
            DueEmbeddingsPage, "GET", "/items/embeddings/due", params=_page_params(cursor, limit)
        )

    def put_embeddings(self, body: EmbeddingsPut) -> EmbeddingsPutResponse:
        """Store one batch of vectors; the API answers stored, stale, or rejected for each one."""
        return self._http.request_model(
            EmbeddingsPutResponse, "PUT", "/items/embeddings", json=body.model_dump(mode="json")
        )


def _page_params(cursor: str | None, limit: int) -> dict[str, str | int]:
    """Return the query of one page: its size, and the cursor after which it starts when there is one."""
    params: dict[str, str | int] = {"limit": limit}
    if cursor is not None:
        params["cursor"] = cursor
    return params
