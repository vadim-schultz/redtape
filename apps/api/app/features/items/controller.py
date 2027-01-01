"""HTTP handlers of the item registry: a machine writes items and keys, and reads the registry and the undecided keys."""

from __future__ import annotations

from uuid import UUID

from litestar import Controller, get, post, put
from litestar.params import Parameter
from litestar.status_codes import HTTP_200_OK

from app.features.discovery.controllers.guards import require_discovery_machine
from app.features.items.services.decisions import DecisionService
from app.features.items.services.description import DescriptionService
from app.features.items.services.entry_list import EntryListService
from app.features.items.services.refresh import RefreshService
from app.features.items.services.registry import RegistryService
from app.features.search.services.item_embeddings import ItemEmbeddingService
from app.schema.items.description import DescriptionPutRequest, DescriptionPutResponse, DescriptionsDueResponse
from app.schema.items.embeddings import DueEmbeddingsResponse, EmbeddingsPutRequest, EmbeddingsPutResponse
from app.schema.items.machine import (
    EntriesResponse,
    EntryDecisionPutRequest,
    EntryDecisionSummary,
    RegistryKeysResponse,
    RegistryListResponse,
    RegistryPutRequest,
    RegistryPutResponse,
)
from app.schema.items.refresh import RefreshRequest, RefreshResponse

DEFAULT_KEY_PAGE = 200
MAX_KEY_PAGE = 1000
DEFAULT_ENTRY_PAGE = 200
MAX_ENTRY_PAGE = 1000
DEFAULT_DESCRIPTION_PAGE = 50
MAX_DESCRIPTION_PAGE = 200
DEFAULT_EMBEDDING_PAGE = 50
MAX_EMBEDDING_PAGE = 200


class ItemsMachineController(Controller):
    """Write registry items and their keys, and read the registry and the keys that still need a name."""

    path = "/"
    guards = [require_discovery_machine]

    @put("/", sync_to_thread=True, status_code=HTTP_200_OK)
    def put_items(self, registry_service: RegistryService, data: RegistryPutRequest) -> RegistryPutResponse:
        """Store the items and the keys of the request; a repeat of the request changes nothing."""
        return registry_service.put_items(data)

    @post("/refresh", sync_to_thread=True, status_code=HTTP_200_OK)
    def refresh_registry(self, refresh_service: RefreshService, data: RefreshRequest) -> RefreshResponse:
        """Refresh one page of registry items: write their category links from the stored PVOG paths."""
        return refresh_service.refresh(cursor=data.cursor, limit=data.limit)

    @get("/registry", sync_to_thread=True, status_code=HTTP_200_OK)
    def list_registry(self, registry_service: RegistryService) -> RegistryListResponse:
        """Return every registry item."""
        return registry_service.list_registry()

    @get("/keys", sync_to_thread=True, status_code=HTTP_200_OK)
    def list_keys(
        self,
        registry_service: RegistryService,
        cursor: str | None = Parameter(query="cursor", default=None, max_length=14),
        limit: int = Parameter(query="limit", default=DEFAULT_KEY_PAGE, ge=1, le=MAX_KEY_PAGE),
    ) -> RegistryKeysResponse:
        """Return one page of service keys with no naming decision, in key order."""
        return registry_service.list_keys(cursor=cursor, limit=limit)

    @get("/entries", sync_to_thread=True, status_code=HTTP_200_OK)
    def list_entries(
        self,
        entry_list_service: EntryListService,
        cursor: str | None = Parameter(query="cursor", default=None, max_length=64),
        limit: int = Parameter(query="limit", default=DEFAULT_ENTRY_PAGE, ge=1, le=MAX_ENTRY_PAGE),
    ) -> EntriesResponse:
        """Return one page of distinct entry texts with their decisions, and the approved linker version."""
        return entry_list_service.list_entries(cursor=cursor, limit=limit)

    @get("/descriptions/due", sync_to_thread=True, status_code=HTTP_200_OK)
    def list_due_descriptions(
        self,
        description_service: DescriptionService,
        cursor: UUID | None = Parameter(query="cursor", default=None),
        limit: int = Parameter(query="limit", default=DEFAULT_DESCRIPTION_PAGE, ge=1, le=MAX_DESCRIPTION_PAGE),
    ) -> DescriptionsDueResponse:
        """Return one page of registry items whose description is due, with the excerpts each one is described from."""
        return description_service.due_descriptions(cursor=cursor, limit=limit)

    @put("/{document_id:uuid}/description", sync_to_thread=True, status_code=HTTP_200_OK)
    def put_description(
        self, description_service: DescriptionService, document_id: UUID, data: DescriptionPutRequest
    ) -> DescriptionPutResponse:
        """Store the German description of a registry item, built from the input hash it names; a stale hash writes nothing."""
        return description_service.put_description(document_id=document_id, body=data)

    @put("/entries/{text_sha256:str}/decision", sync_to_thread=True, status_code=HTTP_200_OK)
    def put_decision(
        self, decision_service: DecisionService, text_sha256: str, data: EntryDecisionPutRequest
    ) -> EntryDecisionSummary:
        """Store the decision of one entry text, from the approved linker version only (I4)."""
        return decision_service.put_decision(text_sha256, data)

    @get("/embeddings/due", sync_to_thread=True, status_code=HTTP_200_OK)
    def list_due_embeddings(
        self,
        item_embedding_service: ItemEmbeddingService,
        cursor: UUID | None = Parameter(query="cursor", default=None),
        limit: int = Parameter(query="limit", default=DEFAULT_EMBEDDING_PAGE, ge=1, le=MAX_EMBEDDING_PAGE),
    ) -> DueEmbeddingsResponse:
        """Return one page of item texts that have no vector of the configured model for their current hash."""
        return item_embedding_service.due_page(cursor=cursor, limit=limit)

    @put("/embeddings", sync_to_thread=True, status_code=HTTP_200_OK)
    def put_embeddings(
        self, item_embedding_service: ItemEmbeddingService, data: EmbeddingsPutRequest
    ) -> EmbeddingsPutResponse:
        """Store the vectors of one batch; each answers stored, stale or rejected, and a repeat changes nothing."""
        return item_embedding_service.put(data)
