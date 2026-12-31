"""Fetch-log append for machine tasks: record each fetch and decide whether its body earns a render."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.features.discovery.domain.machine_views import fetch_log_entry, fetch_logged_event
from app.features.discovery.domain.render_gate import NO_RENDER, RenderHistory, RenderVerdict, decide_render
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.lookups import require_task
from app.features.discovery.services.stage_sync import advance_stage
from app.models.discovery import DiscoveryTask
from app.schema.discovery.machine import FetchLogAppendRequest, FetchLogAppendResponse
from app.shared.object_store import ObjectStore


class FetchLogRecorder:
    """Record fetch attempts and answer whether each fetched body earns a render."""

    def __init__(
        self, repository: DiscoveryRepository, refresh_max_age: timedelta, object_store: ObjectStore | None
    ) -> None:
        """Bind the recorder to ``repository``, to the age after which a page is due a refresh, and to the blob store."""
        self._repo = repository
        self._refresh_max_age = refresh_max_age
        self._store = object_store

    def record(self, task_id: UUID, body: FetchLogAppendRequest) -> FetchLogAppendResponse:
        """Record a fetch attempt, answer whether its body earns a render, and advance the catalogue stage."""
        task = require_task(self._repo, task_id)
        previous = self._repo.last_body_sha256(
            catalogue_service_id=task.catalogue_service_id, kind=task.kind, target_url=task.target_url
        )
        row = self._repo.append_fetch_log(fetch_log_entry(task, body, fetched_at=datetime.now(UTC)))
        self._repo.record_event(fetch_logged_event(task, str(row.id)))
        verdict = self._render_verdict(task, body, previous)
        self._advance_task_catalogue(task.catalogue_service_id)
        return FetchLogAppendResponse(
            id=row.id,
            discovery_task_id=task.id,
            task_status=task.status,
            render_due=verdict.due,
            render_input_key=verdict.input_key,
        )

    def _render_verdict(self, task: DiscoveryTask, body: FetchLogAppendRequest, previous: str | None) -> RenderVerdict:
        """Return the render verdict for a fetched body; a fetch that read no body, or landed nowhere, asks for no render."""
        if body.body_sha256 is None or body.final_url is None:
            return NO_RENDER
        last_completed_at = self._repo.last_render_completed_at(task.catalogue_service_id, body.final_url)
        return decide_render(
            previous_sha256=previous,
            body_sha256=body.body_sha256,
            history=RenderHistory(last_completed_at=last_completed_at),
            now=datetime.now(UTC),
            max_age=self._refresh_max_age,
        )

    def _advance_task_catalogue(self, catalogue_id: UUID) -> None:
        catalogue = self._repo.get_catalogue(catalogue_id)
        if catalogue is not None:
            advance_stage(self._repo, catalogue, self._store)
