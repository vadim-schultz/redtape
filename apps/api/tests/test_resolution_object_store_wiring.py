"""Object store wiring of the resolution pass: the provider takes the store and hands it to the resolver."""

from __future__ import annotations

import pytest

from app.features.resolution.dependencies import provide_resolution_policy
from app.features.resolution.router import provide_candidate_resolver
from app.shared.object_store import InMemoryObjectStore, ObjectStoreUnavailableError


def test_candidate_resolver_provider_receives_object_store() -> None:
    """The resolver that the provider builds holds the same object store instance it was given."""
    store = InMemoryObjectStore()
    resolver = provide_candidate_resolver(provide_resolution_policy(), object_store=store)
    assert resolver.object_store is store


def test_candidate_resolver_provider_without_store_raises_unavailable() -> None:
    """Without a store the provider raises the unavailable error and returns no resolver with a default store."""
    with pytest.raises(ObjectStoreUnavailableError):
        provide_candidate_resolver(provide_resolution_policy(), object_store=None)
