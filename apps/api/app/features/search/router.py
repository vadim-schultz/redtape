"""The embedding machine router: mounted inside the discovery machine router, so it shares its guards and handlers."""

from __future__ import annotations

from litestar import Router
from litestar.di import Provide
from sqlalchemy.orm import Session

from app.features.resolution.dependencies import provide_resolution_policy
from app.features.resolution.router import provide_candidate_resolver, provide_resolution_queue
from app.features.resolution.services.queue import ResolutionQueue
from app.features.search.controllers.machine import EmbeddingMachineController
from app.features.search.services.complete import EmbeddingCompletion
from app.features.search.services.queue import EmbeddingQueue
from app.features.search.services.resolution_subscriber import enqueue_resolution_on_embedded


def provide_embedding_queue(session: Session) -> EmbeddingQueue:
    """Build the embedding queue on the request session."""
    return EmbeddingQueue(session)


def provide_embedding_completion(session: Session, resolution_queue: ResolutionQueue) -> EmbeddingCompletion:
    """Build the completion step on the request session; a stored vector queues its candidate for resolution."""
    return EmbeddingCompletion(session, subscribers=(enqueue_resolution_on_embedded(resolution_queue),))


embedding_machine_router = Router(
    path="/embeddings",
    route_handlers=[EmbeddingMachineController],
    dependencies={
        "embedding_queue": Provide(provide_embedding_queue, sync_to_thread=False),
        "embedding_completion": Provide(provide_embedding_completion, sync_to_thread=False),
        "resolution_policy": Provide(provide_resolution_policy, sync_to_thread=False),
        "candidate_resolver": Provide(provide_candidate_resolver, sync_to_thread=False),
        "resolution_queue": Provide(provide_resolution_queue, sync_to_thread=False),
    },
    tags=["search-machine"],
)
