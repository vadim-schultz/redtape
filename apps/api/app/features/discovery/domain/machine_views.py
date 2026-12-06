"""Map machine requests and discovery rows to read models and event records."""

from __future__ import annotations

from datetime import datetime

from app.features.discovery.repositories import FetchLogEntry, NewEvent, TaskTarget
from app.models.discovery import CatalogueService, DiscoveryEventType, DiscoveryTask
from app.schema.discovery.machine import (
    CatalogueBatchItemResult,
    ClaimedTaskRead,
    FetchLogAppendRequest,
    TaskEnqueueRequest,
)


def claimed_task_read(task: DiscoveryTask, now: datetime) -> ClaimedTaskRead:
    """Return the machine view of a task leased to a crawler."""
    return ClaimedTaskRead(
        id=task.id,
        catalogue_service_id=task.catalogue_service_id,
        kind=task.kind,
        target_url=task.target_url,
        status=task.status,
        priority=task.priority,
        lease_expires_at=task.lease_expires_at or now,
        artifact_id=task.artifact_id,
        input_key=task.input_key,
    )


def enqueue_target(body: TaskEnqueueRequest) -> TaskTarget:
    """Return the enqueue target that ``body`` names."""
    return TaskTarget(
        catalogue_service_id=body.catalogue_service_id,
        kind=body.kind,
        target_url=body.target_url,
        input_key=body.input_key,
        artifact_id=body.artifact_id,
    )


def batch_item_result(row: CatalogueService, task: DiscoveryTask | None) -> CatalogueBatchItemResult:
    """Return the batch result for one upserted catalogue row and the task it enqueued, if any."""
    return CatalogueBatchItemResult(
        id=row.id,
        source=row.source,
        external_id=row.external_id,
        task_id=task.id if task is not None else None,
    )


def fetch_log_entry(task: DiscoveryTask, body: FetchLogAppendRequest, *, fetched_at: datetime) -> FetchLogEntry:
    """Return the fetch-log row that records ``body`` for ``task``, stamped with ``fetched_at``."""
    return FetchLogEntry(
        discovery_task_id=task.id,
        http_status=body.http_status,
        content_type=body.content_type,
        byte_length=body.byte_length,
        error_message=body.error_message,
        fetched_at=fetched_at,
        body_sha256=body.body_sha256,
    )


def fetch_logged_event(task: DiscoveryTask, fetch_log_id: str) -> NewEvent:
    """Return the event that records a fetch-log append for ``task``."""
    return NewEvent(
        event_type=DiscoveryEventType.FETCH_LOGGED,
        catalogue_service_id=task.catalogue_service_id,
        discovery_task_id=task.id,
        payload={"fetch_log_id": fetch_log_id},
    )


def catalogue_upserted_event(row: CatalogueService) -> NewEvent:
    """Return the event that records the upsert of catalogue row ``row``."""
    return NewEvent(
        event_type=DiscoveryEventType.CATALOGUE_UPSERTED,
        catalogue_service_id=row.id,
        payload={"source": row.source.value, "external_id": row.external_id},
    )
