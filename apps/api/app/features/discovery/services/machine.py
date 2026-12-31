"""Machine ingest and crawler queue operations."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.features.discovery.domain.errors import InvalidDiscoveryInputError
from app.features.discovery.domain.machine_views import (
    batch_item_result,
    catalogue_upserted_event,
    claimed_task_read,
    enqueue_target,
)
from app.features.discovery.domain.render_gate import refresh_key
from app.features.discovery.domain.task_target import ExtractedText
from app.features.discovery.domain.url_normalize import normalize_canonical_url
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.catalogue_upsert import CatalogueUpsertService
from app.features.discovery.services.claim_ingest import ClaimIngest
from app.features.discovery.services.fanout import apply_fanout_for_service
from app.features.discovery.services.lookups import require_artifact, require_catalogue
from app.features.discovery.services.machine_claims import FetchLogRecorder
from app.features.discovery.services.task_queue import TaskQueue
from app.models.api_key import ApiKey
from app.models.discovery import DiscoveryTaskKind
from app.schema.discovery.machine import (
    CatalogueBatchItem,
    CatalogueBatchItemResult,
    CatalogueBatchRequest,
    CatalogueBatchResponse,
    CatalogueMachineRead,
    ClaimAppendRequest,
    ClaimAppendResponse,
    EntityUpsertRequest,
    EntityUpsertResponse,
    FetchLogAppendRequest,
    FetchLogAppendResponse,
    StaleFetchesResponse,
    StaleFetchRead,
    TaskClaimRequest,
    TaskClaimResponse,
    TaskCompleteRequest,
    TaskCompleteResponse,
    TaskEnqueueRequest,
    TaskEnqueueResponse,
    TaskFailRequest,
    TaskFailResponse,
    TaskReleaseRequest,
    TaskReleaseResponse,
    TaskRequeueRequest,
    TaskRequeueResponse,
    TaskSummaryResponse,
    TaskSupersededRequest,
    TaskSupersededResponse,
    TextExtractedResponse,
    resolve_task_kinds,
)
from app.shared.object_store import ObjectStore


def _normalised_url(raw: str) -> str:
    try:
        return normalize_canonical_url(raw)
    except ValueError as err:
        raise InvalidDiscoveryInputError(str(err)) from err


class DiscoveryMachineService:
    """Machine ingest and crawler queue operations."""

    def __init__(
        self,
        repository: DiscoveryRepository,
        catalogue_upserts: CatalogueUpsertService,
        queue: TaskQueue,
        claim_ingest: ClaimIngest,
        refresh_max_age: timedelta,
        object_store: ObjectStore | None,
    ) -> None:
        """Bind the service to ``repository``, its write collaborators, the refresh age and the blob store."""
        self._repo = repository
        self._catalogue_upserts = catalogue_upserts
        self._queue = queue
        self._claim_ingest = claim_ingest
        self._refresh_max_age = refresh_max_age
        self._fetch_logs = FetchLogRecorder(repository, refresh_max_age, object_store)

    def batch_upsert(self, body: CatalogueBatchRequest) -> CatalogueBatchResponse:
        """Upsert catalogue rows, enqueue their tasks and fan out."""
        return CatalogueBatchResponse(items=[self._upsert_item(item) for item in body.items])

    def get_catalogue_for_machine(self, catalogue_id: UUID) -> CatalogueMachineRead:
        """Return the machine view of one catalogue row."""
        row = require_catalogue(self._repo, catalogue_id)
        return CatalogueMachineRead(
            id=row.id,
            source=row.source,
            portal_url=row.portal_url,
            title_i18n=row.title_i18n,
            raw_payload=self._catalogue_upserts.source_record(row),
        )

    def claim_tasks(self, body: TaskClaimRequest, *, api_key: ApiKey) -> TaskClaimResponse:
        """Lease pending tasks to the calling key."""
        now = datetime.now(UTC)
        claimed = self._queue.claim_pending(api_key=api_key, limit=body.limit, now=now, kinds=body.resolved_kinds)
        return TaskClaimResponse(items=[claimed_task_read(task, now) for task in claimed])

    def task_summary(self, kinds: Sequence[DiscoveryTaskKind] | None) -> TaskSummaryResponse:
        """Count the queue for ``kinds`` (the legacy kinds when none are named) without leasing."""
        summary = self._repo.task_summary(kinds=resolve_task_kinds(kinds), now=datetime.now(UTC))
        return TaskSummaryResponse.model_validate(asdict(summary))

    def enqueue_task(self, body: TaskEnqueueRequest) -> TaskEnqueueResponse:
        """Enqueue a follow-up task idempotently for an existing catalogue row."""
        require_catalogue(self._repo, body.catalogue_service_id)
        self._require_own_artifact(body)
        outcome = self._queue.enqueue(enqueue_target(body), priority=body.priority)
        return TaskEnqueueResponse(id=outcome.task.id, created=outcome.created)

    def complete_task(self, task_id: UUID, body: TaskCompleteRequest | None = None) -> TaskCompleteResponse:
        """Mark a task completed, keeping the optional note and the text hash it read."""
        request = body or TaskCompleteRequest()
        task = self._queue.complete(task_id, note=request.note, text_hash=request.text_hash)
        return TaskCompleteResponse(id=task.id, status=task.status)

    def text_extracted(self, extracted: ExtractedText) -> TextExtractedResponse:
        """Report whether a completed extraction of this page under the same input key recorded the same text hash."""
        return TextExtractedResponse(extracted=self._repo.text_extracted(extracted))

    def release_task(self, task_id: UUID, body: TaskReleaseRequest) -> TaskReleaseResponse:
        """Return a claimed task to the queue without consuming an attempt."""
        task = self._queue.release(task_id, body.reason, not_before=body.not_before)
        return TaskReleaseResponse(id=task.id, status=task.status, last_error=body.reason)

    def fail_task(self, task_id: UUID, body: TaskFailRequest) -> TaskFailResponse:
        """Mark a task failed with the crawler's error."""
        task = self._queue.fail(
            task_id, body.error, retryable=body.retryable, now=datetime.now(UTC), failure_class=body.failure_class
        )
        return TaskFailResponse(id=task.id, status=task.status, last_error=body.error)

    def requeue_transient(self, body: TaskRequeueRequest) -> TaskRequeueResponse:
        """Return cooled-down transient failures to the queue with a fresh attempt count; ``kinds`` narrows them."""
        requeued = self._queue.requeue_transient(limit=body.limit, now=datetime.now(UTC), kinds=body.kinds)
        return TaskRequeueResponse(requeued=requeued)

    def requeue_superseded(self, body: TaskSupersededRequest) -> TaskSupersededResponse:
        """Re-pend completed tasks that completed under an older input key, under the current one, once per page."""
        found = self._queue.requeue_superseded(
            kind=body.kind, input_key=body.input_key, limit=body.limit, dry_run=body.dry_run
        )
        return TaskSupersededResponse(matched=found.matched, requeued=found.requeued)

    def upsert_entity(self, body: EntityUpsertRequest) -> EntityUpsertResponse:
        """Upsert a discovery entity under a catalogue row."""
        require_catalogue(self._repo, body.catalogue_service_id)
        row, created = self._repo.upsert_entity(
            catalogue_service_id=body.catalogue_service_id,
            canonical_url=_normalised_url(body.canonical_url),
            label=body.label,
        )
        return EntityUpsertResponse(
            id=row.id,
            catalogue_service_id=row.catalogue_service_id,
            canonical_url=row.canonical_url,
            created=created,
        )

    def append_claim(self, body: ClaimAppendRequest) -> ClaimAppendResponse:
        """Append a claim to an entity."""
        return self._claim_ingest.append(body)

    def append_fetch_log(self, task_id: UUID, body: FetchLogAppendRequest) -> FetchLogAppendResponse:
        """Record a fetch attempt, answer whether its body earns a render, and advance the catalogue stage."""
        return self._fetch_logs.record(task_id, body)

    def stale_fetches(self, limit: int) -> StaleFetchesResponse:
        """List up to ``limit`` portal pages due a refresh, stalest first, with the week's key their refresh fetches go under."""
        now = datetime.now(UTC)
        rows = self._repo.stale_fetch_targets(cutoff=now - self._refresh_max_age, limit=limit)
        return StaleFetchesResponse(
            input_key=refresh_key(now), items=[StaleFetchRead.model_validate(asdict(row)) for row in rows]
        )

    def _require_own_artifact(self, body: TaskEnqueueRequest) -> None:
        if body.artifact_id is None:
            return
        if require_artifact(self._repo, body.artifact_id).catalogue_service_id != body.catalogue_service_id:
            raise InvalidDiscoveryInputError("Artifact belongs to another catalogue row")

    def _upsert_item(self, item: CatalogueBatchItem) -> CatalogueBatchItemResult:
        row, _created = self._catalogue_upserts.upsert(item)
        self._repo.record_event(catalogue_upserted_event(row))
        task = self._queue.enqueue_for_service(row)
        apply_fanout_for_service(self._repo, row, self._catalogue_upserts.source_record)
        return batch_item_result(row, task)
