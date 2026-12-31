"""HTTP handlers of the item embeddings: a machine reads the texts that are due for a vector and stores the vectors (D4b)."""

from __future__ import annotations

from uuid import UUID

from litestar import Controller, get, put
from litestar.params import Parameter
from litestar.status_codes import HTTP_200_OK

from app.features.discovery.controllers.guards import require_discovery_machine
from app.features.search.services.item_embeddings import ItemEmbeddingService
from app.schema.items.embeddings import DueEmbeddingsResponse, EmbeddingsPutRequest, EmbeddingsPutResponse

DEFAULT_EMBEDDING_PAGE = 50
MAX_EMBEDDING_PAGE = 200


class ItemEmbeddingsController(Controller):
    """Read the item texts that are due for a vector, and store the vectors that a worker computed."""

    path = "/"
    guards = [require_discovery_machine]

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
