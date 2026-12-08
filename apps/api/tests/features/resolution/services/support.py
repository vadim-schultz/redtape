"""Fixtures shared by the resolver service tests: a policy, weights, a calibration table and titled candidates.

The weights count only the member cosine, so a raw score equals the best member cosine. The policy and the
calibration are test values; production values come from D7.
"""

from __future__ import annotations

import uuid
from typing import Final

from app.features.resolution.domain.calibration import Calibration, CalibrationPoint
from app.features.resolution.domain.settings import ResolutionSettings
from app.features.resolution.services.known_links import KnownLinks
from app.features.resolution.services.policy import ResolutionPolicy
from app.features.resolution.services.resolver import CandidateResolver
from app.features.search.repositories.vector_scan import apply_vector_scan
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.jurisdiction import Jurisdiction
from sqlalchemy.orm import Session

from features.resolution.repositories.support import EMBEDDING_MODEL

POLICY: Final = ResolutionPolicy(
    accept=0.8,
    floor=0.5,
    hysteresis_margin=0.1,
    neighbour_limit=10,
    embedding_model=EMBEDDING_MODEL,
    algorithm_version="test",
    calibration_version="test",
)
"""A policy whose accept and floor sit below and above the test cosines. The algorithm version matches make_run."""

WEIGHTS: Final = ResolutionSettings(
    weight_title=0.0,
    weight_member=1.0,
    weight_category=0.0,
    weight_edge=0.0,
    weight_jurisdiction=0.0,
    weight_url=0.0,
)
"""Only the member cosine carries weight, so a raw score equals the best member cosine."""

CALIBRATION: Final = Calibration(
    points=(
        CalibrationPoint(score=0.0, precision=0.0),
        CalibrationPoint(score=0.5, precision=0.3),
        CalibrationPoint(score=1.0, precision=0.9),
    ),
)
"""A table whose precision differs from the raw score, so a test can tell a calibrated confidence from a raw one."""


def make_resolver(known: KnownLinks | None = None, *, policy: ResolutionPolicy = POLICY) -> CandidateResolver:
    """Return a resolver with the test policy, weights and calibration, and the real vector scan."""
    return CandidateResolver(
        policy=policy,
        weights=WEIGHTS,
        calibration=CALIBRATION,
        known=KnownLinks.empty() if known is None else known,
        scan=apply_vector_scan,
    )


def make_titled_candidate(
    session: Session, jurisdiction: Jurisdiction, title: str, *, url: str | None = None
) -> DiscoveryDocumentCandidate:
    """Insert and return a candidate in ``jurisdiction`` whose German title is ``title``."""
    row = DiscoveryDocumentCandidate(
        jurisdiction_id=jurisdiction.id,
        key=uuid.uuid4().hex,
        title_i18n={"de": title},
        official_url=url,
    )
    session.add(row)
    session.flush()
    return row
