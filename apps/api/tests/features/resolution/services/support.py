"""Fixtures shared by the resolver service tests: a policy, weights, a calibration table and titled candidates.

The weights count only the member cosine, so a raw score equals the best member cosine. The policy and the
calibration are test values; production values come from D7.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from typing import Final

from app.features.resolution.domain.calibration import Calibration, CalibrationPoint
from app.features.resolution.domain.settings import ResolutionSettings
from app.features.resolution.services.known_links import KnownLinks
from app.features.resolution.services.policy import ResolutionPolicy
from app.features.resolution.services.resolver import CandidateResolver, ResolverCollaborators
from app.features.search.repositories.vector_scan import apply_vector_scan
from app.models.discovery.catalogue_service import CatalogueService
from app.models.discovery.discovery_candidate_mention import DiscoveryCandidateMention
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.discovery.enums import DiscoveryMentionRole
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction
from app.models.resolution import DocumentAlias, DocumentMember, ResolutionDecision
from app.shared.object_store import InMemoryObjectStore
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from excerpt_bundle_support import remember_text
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

EDGE_WEIGHTS: Final = replace(WEIGHTS, weight_edge=1.0)
"""The member cosine and the edge overlap carry equal weight, so a raw score is their mean when both are present."""


def make_resolver(
    known: KnownLinks | None = None,
    *,
    policy: ResolutionPolicy = POLICY,
    weights: ResolutionSettings = WEIGHTS,
) -> CandidateResolver:
    """Return a resolver with the test policy, weights and calibration, and the real vector scan."""
    return CandidateResolver(
        ResolverCollaborators(
            policy=policy,
            weights=weights,
            calibration=CALIBRATION,
            known=KnownLinks.empty() if known is None else known,
            scan=apply_vector_scan,
            object_store=InMemoryObjectStore(),
        )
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


def make_slugged_document(session: Session, jurisdiction: Jurisdiction, slug: str) -> Document:
    """Insert and return a document in ``jurisdiction`` whose slug is ``slug``, the key of its members."""
    row = Document(jurisdiction_id=jurisdiction.id, slug=slug, title_i18n={"de": slug})
    session.add(row)
    session.flush()
    return row


def row_counts(session: Session) -> tuple[int, int, int, int]:
    """Return the row counts of documents, aliases, memberships and decisions, to show that nothing was written."""
    models = (Document, DocumentAlias, DocumentMember, ResolutionDecision)
    return tuple(session.scalar(select(func.count()).select_from(model)) or 0 for model in models)


def make_mentions(
    session: Session, candidate: DiscoveryDocumentCandidate, service: CatalogueService, count: int
) -> None:
    """Insert ``count`` mentions of ``candidate`` in ``service``, one for each distinct source field."""
    for index in range(count):
        added = DiscoveryCandidateMention(
            candidate_id=candidate.id,
            catalogue_service_id=service.id,
            role=DiscoveryMentionRole.REQUIRED,
            source_field=f"field-{index}",
            extractor="llm",
            extractor_version="1",
        )
        session.add(added)
        session.flush()
        remember_text(added.id, "Reisepass")


def membership_of(session: Session, candidate_id: uuid.UUID) -> DocumentMember:
    """Return the membership of ``candidate_id``, failing the test when the candidate has none."""
    membership = session.get(DocumentMember, candidate_id)
    assert membership is not None, f"candidate {candidate_id} has no membership"
    return membership
