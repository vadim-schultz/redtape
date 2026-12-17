"""Test composition of the discovery machine service from its collaborators."""

from __future__ import annotations

from datetime import timedelta

import app.features.discovery.dependencies as discovery_dependencies
import pytest
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.catalogue_upsert import CatalogueUpsertService
from app.features.discovery.services.claim_ingest import ClaimIngest
from app.features.discovery.services.machine import DiscoveryMachineService
from app.features.discovery.services.task_queue import TaskQueue
from app.shared.object_store import InMemoryObjectStore, MeteredObjectStore, ObjectStore, ObjectStoreMeter, noop_meter


def machine_service(
    repository: DiscoveryRepository, object_store: ObjectStore | None = None
) -> DiscoveryMachineService:
    """Build the machine service the way the app's dependency provider does, over ``object_store`` or a fresh in-memory store."""
    store = InMemoryObjectStore() if object_store is None else object_store
    return DiscoveryMachineService(
        repository,
        CatalogueUpsertService(repository, store),
        TaskQueue(repository),
        ClaimIngest(repository),
        refresh_max_age=timedelta(days=30),
    )


def serve_object_store(monkeypatch: pytest.MonkeyPatch) -> InMemoryObjectStore:
    """Serve one in-memory store to the discovery routes under the ledger meter, and return it."""
    store = InMemoryObjectStore()

    def metered(meter: ObjectStoreMeter = noop_meter) -> MeteredObjectStore:
        return MeteredObjectStore(store, meter)

    monkeypatch.setattr(discovery_dependencies, "get_object_store", metered)
    return store
