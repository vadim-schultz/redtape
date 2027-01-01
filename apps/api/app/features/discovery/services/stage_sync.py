"""Persist catalogue pipeline stage advances on the machine write path."""

from __future__ import annotations

from uuid import UUID

from app.features.discovery.domain.pipeline import EMIT_CLAIM_KINDS, PipelineStage, derive_pipeline_stage, stage_input
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.claim_blob import ClaimPayloadReader
from app.models.discovery import CatalogueService, DiscoveryClaimKind
from app.shared.object_store import ObjectStore


def derive_stage_for(repo: DiscoveryRepository, catalogue_id: UUID, store: ObjectStore | None) -> PipelineStage:
    """Return the stage implied by the stored tasks, fetch logs and claims; emit claims are read through their blobs."""
    return derive_pipeline_stage(
        stage_input(
            task_count=int(repo.catalogue_has_tasks(catalogue_id)),
            has_fetch_log=repo.catalogue_has_fetch_log(catalogue_id),
            claims=_claim_kinds_and_payloads(repo, catalogue_id, store),
        )
    )


def _claim_kinds_and_payloads(
    repo: DiscoveryRepository, catalogue_id: UUID, store: ObjectStore | None
) -> list[tuple[DiscoveryClaimKind, dict[str, object]]]:
    """Return each claim's kind and, for an emit kind, its payload from the blob; other kinds never emit, so read nothing."""
    reader = ClaimPayloadReader(store)
    return [
        (kind, reader.payload(claim_id, pointer) if kind in EMIT_CLAIM_KINDS else {})
        for claim_id, kind, pointer in repo.catalogue_claim_kinds_and_pointers(catalogue_id)
    ]


def advance_stage(repo: DiscoveryRepository, catalogue: CatalogueService, store: ObjectStore | None) -> None:
    """Keep the stored stage in step with the evidence; stages only move forward."""
    stored = PipelineStage(catalogue.pipeline_stage)
    if stored is PipelineStage.T4:
        return
    derived = derive_stage_for(repo, catalogue.id, store)
    if derived.rank > stored.rank:
        catalogue.pipeline_stage = derived.value
