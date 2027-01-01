"""The discovery machine service takes its collaborators instead of building them (B3, L11)."""

from __future__ import annotations

import inspect
from datetime import timedelta

from app.features.discovery.dependencies import provide_discovery_machine_service
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.catalogue_upsert import CatalogueUpsertService
from app.features.discovery.services.claim_ingest import ClaimIngest
from app.features.discovery.services.machine import DiscoveryMachineService
from app.features.discovery.services.task_queue import TaskQueue
from app.features.items.repositories.entries import EntryRepository
from app.features.items.services.entries import EntryService
from sqlalchemy.orm import Session


def test_discovery_machine_service_receives_its_collaborators(db_session: Session) -> None:
    repo = DiscoveryRepository(db_session)
    upserts = CatalogueUpsertService(repo)
    queue = TaskQueue(repo, None)
    claim_ingest = ClaimIngest(repo, None)

    service = DiscoveryMachineService(
        repo, upserts, queue, claim_ingest, refresh_max_age=timedelta(days=30), object_store=None
    )

    assert service._catalogue_upserts is upserts
    assert service._queue is queue
    assert service._claim_ingest is claim_ingest


def test_discovery_machine_service_signature_lists_every_collaborator() -> None:
    parameters = list(inspect.signature(DiscoveryMachineService.__init__).parameters)

    assert parameters == [
        "self",
        "repository",
        "catalogue_upserts",
        "queue",
        "claim_ingest",
        "refresh_max_age",
        "object_store",
    ]


def test_provider_wires_the_collaborators_for_one_repository(db_session: Session) -> None:
    repo = DiscoveryRepository(db_session)

    service = provide_discovery_machine_service(repo, None, EntryService(EntryRepository(db_session)))

    assert isinstance(service._catalogue_upserts, CatalogueUpsertService)
    assert isinstance(service._queue, TaskQueue)
    assert isinstance(service._claim_ingest, ClaimIngest)
