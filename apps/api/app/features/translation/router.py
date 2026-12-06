"""The translation machine router: mounted inside the discovery machine router, so it shares its guards and handlers."""

from __future__ import annotations

from litestar import Router
from litestar.di import Provide
from sqlalchemy.orm import Session

from app.features.discovery.dependencies import provide_procedure_page_reads
from app.features.discovery.services.artifact_read import ArtifactReadService
from app.features.search.services.translation_subscriber import refresh_search_text_on_stored
from app.features.translation.controllers.machine import TranslationMachineController
from app.features.translation.controllers.snapshot_machine import SnapshotMachineController
from app.features.translation.services.queue import TranslationQueue
from app.features.translation.services.snapshot_completion import SnapshotCompletion
from app.features.translation.services.snapshot_enqueue import SnapshotPageReads
from app.features.translation.services.snapshot_queue import SnapshotQueue
from app.features.translation.services.translation import TranslationCompletion
from app.shared.object_store.http import InjectedObjectStore


def provide_translation_queue(session: Session) -> TranslationQueue:
    """Build the translation queue on the request session."""
    return TranslationQueue(session)


def provide_snapshot_queue(session: Session, discovery_artifact_read_service: ArtifactReadService) -> SnapshotQueue:
    """Build the snapshot queue on the request session, stamping claims from the discovery artifact reads."""
    return SnapshotQueue(session, discovery_artifact_read_service)


def provide_snapshot_completion(
    session: Session, object_store: InjectedObjectStore, discovery_artifact_read_service: ArtifactReadService
) -> SnapshotCompletion:
    """Build the snapshot completion on the request session, the ledger-metered object store and the artifact reads."""
    return SnapshotCompletion(session, object_store, discovery_artifact_read_service)


def provide_translation_completion(
    session: Session, object_store: InjectedObjectStore, procedure_page_reads: SnapshotPageReads
) -> TranslationCompletion:
    """Build the completion step on the request session, the metered object store and the page reads."""
    return TranslationCompletion(
        session,
        object_store,
        subscribers=(refresh_search_text_on_stored(session),),
        pages=procedure_page_reads,
    )


translation_machine_router = Router(
    path="/translations",
    route_handlers=[TranslationMachineController],
    dependencies={
        "translation_queue": Provide(provide_translation_queue, sync_to_thread=False),
        "procedure_page_reads": Provide(provide_procedure_page_reads, sync_to_thread=False),
        "translation_completion": Provide(provide_translation_completion, sync_to_thread=False),
    },
    tags=["translation-machine"],
)

snapshot_machine_router = Router(
    path="/snapshots",
    route_handlers=[SnapshotMachineController],
    dependencies={
        "snapshot_queue": Provide(provide_snapshot_queue, sync_to_thread=False),
        "snapshot_completion": Provide(provide_snapshot_completion, sync_to_thread=False),
    },
    tags=["translation-machine"],
)
