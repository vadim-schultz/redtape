"""Test composition of the discovery machine service from its collaborators."""

from __future__ import annotations

from datetime import timedelta

import pytest
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.catalogue_upsert import CatalogueUpsertService
from app.features.discovery.services.claim_ingest import ClaimIngest
from app.features.discovery.services.machine import DiscoveryMachineService
from app.features.discovery.services.task_queue import TaskQueue
from app.shared.object_store import InMemoryObjectStore, ObjectStore
from app.shared.object_store import provider as object_store_provider


def machine_service(
    repository: DiscoveryRepository, object_store: ObjectStore | None = None
) -> DiscoveryMachineService:
    """Build the machine service as the app's provider does, over ``object_store`` or a fresh in-memory store."""
    store = InMemoryObjectStore() if object_store is None else object_store
    return DiscoveryMachineService(
        repository,
        CatalogueUpsertService(repository, store),
        TaskQueue(repository, store),
        ClaimIngest(repository, store),
        refresh_max_age=timedelta(days=30),
        object_store=store,
    )


def serve_object_store(monkeypatch: pytest.MonkeyPatch) -> InMemoryObjectStore:
    """Serve one in-memory store to the discovery routes and return it."""
    store = InMemoryObjectStore()

    def served_store() -> ObjectStore:
        return store

    monkeypatch.setattr(object_store_provider, "get_object_store", served_store)
    return store
