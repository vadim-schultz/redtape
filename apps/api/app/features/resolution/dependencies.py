"""Dependency providers of document resolution: the policy and the vector scan setup that the resolver uses."""

from __future__ import annotations

from typing import Final

from litestar.di import Provide

from app.config import Settings, settings
from app.features.discovery.dependencies import (
    provide_discovery_budget_service,
    provide_discovery_repository,
    provide_metered_object_store,
)
from app.features.resolution.repositories.ports import VectorScanSetup
from app.features.resolution.services.groups import GroupPass
from app.features.resolution.services.policy import ResolutionPolicy
from app.features.search.repositories.vector_scan import apply_vector_scan

NEIGHBOUR_LIMIT: Final = 10
"""How many nearest assigned members a candidate retrieves. D0 measures recall at k=10."""
ALGORITHM_VERSION: Final = "document-resolution-v1"
"""The rules version that every resolution run records. Bump it when the rules change."""
CALIBRATION_VERSION: Final = "uncalibrated"
"""The calibration that the thresholds came from. D7 replaces it with the gold-set calibration."""


def build_policy(source: Settings) -> ResolutionPolicy:
    """Return the policy of one resolver, with its thresholds read from ``source`` and its versions from the constants."""
    return ResolutionPolicy(
        accept=source.resolution_accept,
        floor=source.resolution_floor,
        hysteresis_margin=source.resolution_hysteresis_margin,
        neighbour_limit=NEIGHBOUR_LIMIT,
        embedding_model=source.embedding_model,
        algorithm_version=ALGORITHM_VERSION,
        calibration_version=CALIBRATION_VERSION,
    )


def build_group_pass(source: Settings) -> GroupPass:
    """Return the group pass whose threshold is the ``resolution_group_threshold`` of ``source``."""
    return GroupPass(build_policy(source), threshold=source.resolution_group_threshold)


def provide_resolution_policy() -> ResolutionPolicy:
    """Return the resolution policy built from the application settings."""
    return build_policy(settings)


def provide_vector_scan() -> VectorScanSetup:
    """Return the search vector scan, bound to the resolver's port, so resolution scans the index as search does."""
    return apply_vector_scan


resolution_dependencies = {
    "resolution_policy": Provide(provide_resolution_policy, sync_to_thread=False),
    "resolution_vector_scan": Provide(provide_vector_scan, sync_to_thread=False),
    "discovery_repository": Provide(provide_discovery_repository, sync_to_thread=False),
    "discovery_budget_service": Provide(provide_discovery_budget_service, sync_to_thread=False),
    "object_store": Provide(provide_metered_object_store, sync_to_thread=False),
}
