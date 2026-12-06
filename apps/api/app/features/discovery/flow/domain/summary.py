"""Map the coverage counts into the read models that the coverage route and the pipeline flow share."""

from __future__ import annotations

from dataclasses import asdict

from app.config import settings
from app.features.discovery.repositories import DiscoveryRepository, TaskStatusCounts
from app.features.discovery.repositories.coverage import DiscoveryCoverageCounts
from app.models.discovery import DiscoveryRun
from app.schema.discovery.flow import FlowCandidatesRead, FlowSummary
from app.schema.discovery.read import (
    ArtifactCoverageRead,
    ArtifactTotalsRead,
    CatalogueSummaryChips,
    DiscoveryRunRead,
    LlmOutcomesRead,
    TaskCountsRead,
)


def task_totals(counts: TaskStatusCounts) -> TaskCountsRead:
    """Return the status counts of one task set in the response form."""
    return TaskCountsRead(**asdict(counts))


def artifact_totals(counts: DiscoveryCoverageCounts) -> ArtifactCoverageRead:
    """Return the stored artifacts per kind, their total bytes and the storage cap."""
    return ArtifactCoverageRead(
        by_kind={kind.value: ArtifactTotalsRead(**asdict(totals)) for kind, totals in counts.artifacts.items()},
        total_bytes=sum(totals.bytes for totals in counts.artifacts.values()),
        bytes_cap=settings.object_store_max_bytes,
    )


def last_run_read(run: DiscoveryRun | None) -> DiscoveryRunRead | None:
    """Return the response form of the newest successful run, or ``None`` when no run succeeded."""
    return DiscoveryRunRead.model_validate(run) if run is not None else None


def read_summary(repository: DiscoveryRepository) -> FlowSummary:
    """Read the catalogue summary and the coverage counts from ``repository`` and map them for the flow."""
    total, by_source, by_stage = repository.catalogue_summary()
    chips = CatalogueSummaryChips(total=total, by_source=by_source, by_pipeline_stage=by_stage)
    return summary_of(repository.fetch_coverage_metrics(), chips)


def summary_of(counts: DiscoveryCoverageCounts, catalogue: CatalogueSummaryChips) -> FlowSummary:
    """Map the coverage counts and the catalogue chips into the flow summary, without reading anything."""
    return FlowSummary(
        catalogue=catalogue,
        candidates=FlowCandidatesRead(**asdict(counts.candidates), emit_ready=counts.emit_ready_count),
        sources=counts.by_source,
        tasks=task_totals(counts.task_counts),
        llm_outcomes=LlmOutcomesRead(**asdict(counts.llm_outcomes)),
        artifacts=artifact_totals(counts),
        fetch_attempts_total=counts.fetch_attempts_total,
        stale_claims=counts.stale_claims,
        stale_runs=counts.stale_runs,
        failures_by_source=counts.failures_by_source,
        last_successful_run=last_run_read(counts.last_successful_run),
    )
