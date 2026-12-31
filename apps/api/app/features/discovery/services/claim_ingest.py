"""Machine claim ingest: validate, store each claim payload as a blob, append, advance the stage, record lineage."""

from __future__ import annotations

from app.features.discovery.domain.errors import DiscoveryEntityNotFoundError
from app.features.discovery.repositories import DiscoveryRepository, NewEvent
from app.features.discovery.services.claim import ClaimService
from app.features.discovery.services.claim_drafts import ClaimDrafter
from app.features.discovery.services.stage_sync import advance_stage
from app.models.discovery import DiscoveryClaim, DiscoveryEntity, DiscoveryEventType
from app.schema.discovery.machine import ClaimAppendRequest, ClaimAppendResponse
from app.shared.object_store import ObjectStore


class ClaimIngest:
    """Append machine-submitted claims and keep the pipeline stage current."""

    def __init__(self, repository: DiscoveryRepository, object_store: ObjectStore | None) -> None:
        """Bind the ingest to ``repository`` and to the object store that holds the claim payload blobs."""
        self._repo = repository
        self._claims = ClaimService(repository)
        self._drafts = ClaimDrafter(object_store)
        self._store = object_store

    def append(self, body: ClaimAppendRequest) -> ClaimAppendResponse:
        """Append one claim; record a lineage event only when it is new."""
        entity = self._require_entity(body)
        draft = self._drafts.draft(body)
        row, created = self._claims.append_claim(draft)
        self._advance(entity)
        if created:
            self._repo.record_event(_claim_recorded(entity, row))
        return ClaimAppendResponse(id=row.id, discovery_entity_id=row.discovery_entity_id, kind=row.kind)

    def _require_entity(self, body: ClaimAppendRequest) -> DiscoveryEntity:
        entity = self._repo.get_entity(body.discovery_entity_id)
        if entity is None:
            raise DiscoveryEntityNotFoundError()
        return entity

    def _advance(self, entity: DiscoveryEntity) -> None:
        catalogue = self._repo.get_catalogue(entity.catalogue_service_id)
        if catalogue is not None:
            advance_stage(self._repo, catalogue, self._store)


def _claim_recorded(entity: DiscoveryEntity, row: DiscoveryClaim) -> NewEvent:
    return NewEvent(
        event_type=DiscoveryEventType.CLAIM_RECORDED,
        catalogue_service_id=entity.catalogue_service_id,
        payload={"claim_id": str(row.id), "kind": row.kind.value},
    )
