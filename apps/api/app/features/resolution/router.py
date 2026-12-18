"""The resolution machine router, mounted under the discovery machine prefix, and the providers its queue needs."""

from __future__ import annotations

from functools import cache
from typing import Final

from litestar import Router
from litestar.di import Provide
from sqlalchemy.orm import Session

from app.config import settings
from app.features.auth.dependencies import provide_machine_principal
from app.features.auth.dependencies import router_dependencies as auth_dependencies
from app.features.discovery.dependencies import (
    provide_discovery_budget_service,
    provide_discovery_repository,
    provide_metered_object_store,
)
from app.features.resolution.controllers.machine import ResolutionMachineController
from app.features.resolution.dependencies import provide_vector_scan, resolution_dependencies
from app.features.resolution.domain.calibration import Calibration, CalibrationPoint
from app.features.resolution.domain.settings import ResolutionSettings
from app.features.resolution.services.known_links import KnownLinks, load_seed
from app.features.resolution.services.policy import ResolutionPolicy
from app.features.resolution.services.queue import ResolutionQueue
from app.features.resolution.services.resolver import CandidateResolver, ResolverCollaborators
from app.shared.object_store.http import InjectedObjectStore
from app.shared.object_store.provider import require_store

UNCALIBRATED: Final = Calibration(
    points=(CalibrationPoint(score=0.0, precision=0.0), CalibrationPoint(score=1.0, precision=1.0))
)
"""The identity calibration, which matches the ``uncalibrated`` version of the policy until D7 supplies the gold-set table."""


@cache
def _known_links() -> KnownLinks:
    """Return the must-link and cannot-link facts of the seed file, read once per process."""
    return KnownLinks.from_seed(load_seed())


def provide_candidate_resolver(
    resolution_policy: ResolutionPolicy, object_store: InjectedObjectStore
) -> CandidateResolver:
    """Return the resolver the queue plans with, built from the policy, the settings weights, the seed and the store.

    The store is required: without one the provider raises :class:`ObjectStoreUnavailableError`, which maps to HTTP 503,
    and no resolver is built with a default store.

    The vector scan is read from its provider rather than injected: Litestar checks injected values against their
    annotations, and the scan is a protocol that such a check cannot use.
    """
    return CandidateResolver(
        ResolverCollaborators(
            policy=resolution_policy,
            weights=ResolutionSettings.from_settings(settings),
            calibration=UNCALIBRATED,
            known=_known_links(),
            scan=provide_vector_scan(),
            object_store=require_store(object_store),
        )
    )


def provide_resolution_queue(
    session: Session, candidate_resolver: CandidateResolver, object_store: InjectedObjectStore
) -> ResolutionQueue:
    """Build the resolution queue on the request session, planning with the resolver and writing summaries to the store."""
    return ResolutionQueue(session, candidate_resolver, object_store=object_store)


resolution_machine_router = Router(
    path="/api/v1/discovery/machine/resolution",
    route_handlers=[ResolutionMachineController],
    dependencies={
        **auth_dependencies,
        **resolution_dependencies,
        "machine_principal": Provide(provide_machine_principal, sync_to_thread=False),
        "candidate_resolver": Provide(provide_candidate_resolver, sync_to_thread=False),
        "discovery_repository": Provide(provide_discovery_repository, sync_to_thread=False),
        "discovery_budget_service": Provide(provide_discovery_budget_service, sync_to_thread=False),
        "object_store": Provide(provide_metered_object_store, sync_to_thread=False),
        "resolution_queue": Provide(provide_resolution_queue, sync_to_thread=False),
    },
    tags=["resolution-machine"],
)
