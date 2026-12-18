"""The collaborators that one candidate resolver is built from: policy, weights, calibration, known links, scan and store."""

from __future__ import annotations

from dataclasses import dataclass

from app.features.resolution.domain.calibration import Calibration
from app.features.resolution.domain.settings import ResolutionSettings
from app.features.resolution.repositories.ports import VectorScanSetup
from app.features.resolution.services.known_links import KnownLinks
from app.features.resolution.services.policy import ResolutionPolicy
from app.shared.object_store.port import ObjectStore


@dataclass(frozen=True, slots=True)
class ResolverCollaborators:
    """The collaborators of one :class:`CandidateResolver`: policy, weights, calibration, known links, scan and store."""

    policy: ResolutionPolicy
    weights: ResolutionSettings
    calibration: Calibration
    known: KnownLinks
    scan: VectorScanSetup
    object_store: ObjectStore
