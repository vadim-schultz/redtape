"""Dependencies: the resolution provider binds the search vector scan to the resolver's port."""

from __future__ import annotations

from app.features.resolution.dependencies import provide_vector_scan
from app.features.search.repositories.vector_scan import apply_vector_scan


def test_vector_scan_provider_binds_the_search_scan() -> None:
    """Happy path: the provider returns the search vector scan, so the resolver scans as search does."""
    assert provide_vector_scan() is apply_vector_scan
