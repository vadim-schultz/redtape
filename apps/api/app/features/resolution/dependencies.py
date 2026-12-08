"""Dependency providers of document resolution: the vector scan setup that the resolver's neighbour query uses."""

from __future__ import annotations

from litestar.di import Provide

from app.features.resolution.repositories.ports import VectorScanSetup


def provide_vector_scan() -> VectorScanSetup:
    """Return the vector scan setup. Placeholder until the implementation lands."""
    raise NotImplementedError


resolution_dependencies = {"resolution_vector_scan": Provide(provide_vector_scan, sync_to_thread=False)}
