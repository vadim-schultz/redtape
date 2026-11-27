"""Read-only discovery admin queries for allowlisted operators."""

from __future__ import annotations

from dataclasses import asdict
from uuid import UUID

from app.features.discovery.emit_preview import build_emit_preview_items
from app.features.discovery.flow.summary import artifact_totals, last_run_read, task_totals
from app.features.discovery.lookups import require_catalogue
from app.features.discovery.pipeline_rows import stage_of
from app.features.discovery.read_mappers import (
    catalogue_read,
    claim_row,
    entity_row,
    event_row,
    fetch_log_row,
    task_read,
)
from app.features.discovery.repository import (
    CatalogueFilter,
    DiscoveryRepository,
    Page,
    TaskFilter,
)
from app.schema.discovery.read import (
    CandidateCountsRead,
    CatalogueListResponse,
    CataloguePipelineResponse,
    CatalogueSummaryChips,
    DiscoveryCoverageResponse,
    DiscoveryTaskListResponse,
    EmitPreviewItemRead,
    EmitPreviewResponse,
    LlmOutcomesRead,
)


class DiscoveryAdminService:
    """Read-only discovery data for allowlisted operators."""

    def __init__(self, repository: DiscoveryRepository) -> None:
        """Bind the service to ``repository``."""
        self._repo = repository

    def list_tasks(self, task_filter: TaskFilter, page: Page) -> DiscoveryTaskListResponse:
        """Return one page of tasks matching ``task_filter`` with the total count."""
        total = self._repo.count_tasks(task_filter)
        rows = self._repo.list_tasks_page(page, task_filter)
        items = [task_read(task, source=task_source) for task, task_source in rows]
        return DiscoveryTaskListResponse(items=items, total=total, offset=page.offset, limit=page.limit)

    def list_catalogue(self, catalogue_filter: CatalogueFilter, page: Page) -> CatalogueListResponse:
        """Return one page of catalogue rows matching ``catalogue_filter`` with the summary chips of the whole catalogue."""
        total = self._repo.count_catalogue(catalogue_filter)
        rows = self._repo.list_catalogue_page(offset=page.offset, limit=page.limit, catalogue_filter=catalogue_filter)
        items = [catalogue_read(row) for row in rows]
        return CatalogueListResponse(
            items=items, summary=self._summary(), total=total, offset=page.offset, limit=page.limit
        )

    def coverage(self) -> DiscoveryCoverageResponse:
        """Return coverage counters across sources."""
        counts = self._repo.fetch_coverage_metrics()
        return DiscoveryCoverageResponse(
            by_source=counts.by_source,
            tasks_pending=counts.task_counts.pending,
            tasks_failed=counts.task_counts.failed,
            emit_ready_count=counts.emit_ready_count,
            task_counts=task_totals(counts.task_counts),
            task_counts_by_kind={kind.value: task_totals(c) for kind, c in counts.task_counts_by_kind.items()},
            candidates=CandidateCountsRead(**asdict(counts.candidates)),
            llm_outcomes=LlmOutcomesRead(**asdict(counts.llm_outcomes)),
            artifacts=artifact_totals(counts),
            fetch_attempts_total=counts.fetch_attempts_total,
            stale_claims=counts.stale_claims,
            stale_runs=counts.stale_runs,
            failures_by_source=counts.failures_by_source,
            last_successful_run=last_run_read(counts.last_successful_run),
        )

    def emit_preview(self, catalogue_id: UUID) -> EmitPreviewResponse:
        """Preview the suggestions an emit would create."""
        row = require_catalogue(self._repo, catalogue_id)
        entities_by_id = {e.id: e for e in self._repo.list_catalogue_entities(catalogue_id)}
        preview_rows = build_emit_preview_items(
            claims=self._repo.list_catalogue_claims(catalogue_id),
            entities_by_id=entities_by_id,
            jurisdiction_id=row.jurisdiction_id,
        )
        return EmitPreviewResponse(items=[EmitPreviewItemRead.model_validate(i) for i in preview_rows])

    def catalogue_pipeline(self, catalogue_id: UUID) -> CataloguePipelineResponse:
        """Return the read-only pipeline aggregate for one catalogue row."""
        row = require_catalogue(self._repo, catalogue_id)
        task_rows = self._repo.list_catalogue_tasks(catalogue_id)
        fetch_logs = self._repo.list_catalogue_fetch_logs(catalogue_id)
        claims = self._repo.list_catalogue_claims(catalogue_id)
        return CataloguePipelineResponse(
            service=catalogue_read(row),
            derived_stage=stage_of(len(task_rows), fetch_logs, claims),
            tasks=[task_read(task, source=source) for task, source in task_rows],
            fetch_logs=[fetch_log_row(log) for log in fetch_logs],
            entities=[entity_row(e) for e in self._repo.list_catalogue_entities(catalogue_id)],
            claims=[claim_row(claim) for claim in claims],
            events=[event_row(e) for e in self._repo.list_catalogue_events(catalogue_id)],
        )

    def _summary(self) -> CatalogueSummaryChips:
        """Return the chips of the whole catalogue, so filter chips stay switchable while a filter is active."""
        total, by_source, by_stage = self._repo.catalogue_summary()
        return CatalogueSummaryChips(total=total, by_source=by_source, by_pipeline_stage=by_stage)
