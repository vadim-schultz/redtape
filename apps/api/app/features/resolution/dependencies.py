"""Dependency providers of document resolution: the vector scan setup that the resolver's neighbour query uses."""

from __future__ import annotations

from litestar.di import Provide

from app.features.resolution.repositories.ports import VectorScanSetup
from app.features.search.repositories.vector_scan import apply_vector_scan


def provide_vector_scan() -> VectorScanSetup:
    """Return the search vector scan, bound to the resolver's port, so resolution scans the index as search does."""
    return apply_vector_scan


resolution_dependencies = {"resolution_vector_scan": Provide(provide_vector_scan, sync_to_thread=False)}
