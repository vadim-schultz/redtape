"""Dependencies: the resolution provider binds the search vector scan to the resolver's port."""

from __future__ import annotations

from app.features.resolution.dependencies import provide_vector_scan
from app.features.search.repositories.vector_scan import apply_vector_scan


def test_vector_scan_provider_binds_the_search_scan() -> None:
    """Happy path: the provider returns the search vector scan, so the resolver scans as search does."""
    assert provide_vector_scan() is apply_vector_scan


def test_policy_takes_its_thresholds_from_settings() -> None:
    """Happy path: the policy carries the accept, floor and margin of the settings, not literals of the resolver."""
    from app.config import Settings
    from app.features.resolution.dependencies import build_policy

    source = Settings(
        _env_file=None,  # type: ignore[call-arg]
        resolution_accept=0.7,
        resolution_floor=0.3,
        resolution_hysteresis_margin=0.2,
        resolution_group_threshold=0.5,
    )

    policy = build_policy(source)

    assert (policy.accept, policy.floor, policy.hysteresis_margin) == (0.7, 0.3, 0.2)
    assert policy.embedding_model == source.embedding_model
