"""Row builders shared by the resolution repository tests.

The session of ``db_session`` does not autoflush, so every builder flushes the row it adds.
"""

from __future__ import annotations

import math
import uuid
from typing import Final

from app.models.discovery.catalogue_service import CatalogueService
from app.models.discovery.discovery_candidate_edge import DiscoveryCandidateEdge
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.discovery.enums import DiscoveryEdgeBasis, DiscoverySource
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import (
    AssignmentMethod,
    DocumentAlias,
    DocumentMember,
    ResolutionRun,
    ResolutionRunStatus,
)
from app.models.search import CANONICAL_LOCALE, EMBEDDING_DIM, CandidateEmbedding
from sqlalchemy.orm import Session

from excerpt_bundle_support import remember_text

EMBEDDING_MODEL: Final = "test-embed"
"""Model name of every test embedding; the repositories take the model as an argument."""
TEXT_HASH: Final = "a" * 64


def unit_vector(cosine: float) -> list[float]:
    """Return a unit vector whose cosine with the first axis is ``cosine``, for ``cosine`` in [0, 1]."""
    vector = [0.0] * EMBEDDING_DIM
    vector[0] = cosine
    vector[1] = math.sqrt(1.0 - cosine * cosine)
    return vector


def make_jurisdiction(
    session: Session, *, kind: JurisdictionKind = JurisdictionKind.COUNTRY, parent: Jurisdiction | None = None
) -> Jurisdiction:
    """Insert and return a jurisdiction with a unique code under ``parent``."""
    row = Jurisdiction(
        kind=kind,
        geographic_parent_id=None if parent is None else parent.id,
        code=f"T{uuid.uuid4().hex[:8]}",
    )
    session.add(row)
    session.flush()
    return row


def make_candidate(session: Session, jurisdiction: Jurisdiction) -> DiscoveryDocumentCandidate:
    """Insert and return a candidate in ``jurisdiction``."""
    row = DiscoveryDocumentCandidate(jurisdiction_id=jurisdiction.id, key=uuid.uuid4().hex, title_i18n={"de": "Antrag"})
    session.add(row)
    session.flush()
    return row


def make_document(session: Session, jurisdiction: Jurisdiction) -> Document:
    """Insert and return a document in ``jurisdiction`` with a unique slug."""
    row = Document(jurisdiction_id=jurisdiction.id, slug=uuid.uuid4().hex)
    session.add(row)
    session.flush()
    return row


def make_run(session: Session) -> ResolutionRun:
    """Insert and return a completed resolution run, the owner of the memberships a test writes."""
    row = ResolutionRun(algorithm_version="test", calibration_version="test", status=ResolutionRunStatus.COMPLETED)
    session.add(row)
    session.flush()
    return row


def assign(session: Session, candidate: DiscoveryDocumentCandidate, document: Document, run: ResolutionRun) -> None:
    """Make ``candidate`` a member of ``document``, as ``run`` decided."""
    session.add(
        DocumentMember(
            candidate_id=candidate.id,
            document_id=document.id,
            confidence=1.0,
            method=AssignmentMethod.SINGLETON,
            run_id=run.id,
        )
    )
    session.flush()


def embed(
    session: Session, candidate: DiscoveryDocumentCandidate, vector: list[float], *, locale: str = CANONICAL_LOCALE
) -> None:
    """Store ``vector`` as the embedding of ``candidate`` for the test model and ``locale``."""
    session.add(
        CandidateEmbedding(
            candidate_id=candidate.id,
            model=EMBEDDING_MODEL,
            locale=locale,
            dim=EMBEDDING_DIM,
            text_hash=TEXT_HASH,
            embedding=vector,
        )
    )
    session.flush()


def make_alias(
    session: Session, document: Document, *, locale: str, normalized_text: str, confidence: float = 0.9
) -> DocumentAlias:
    """Insert and return an alias of ``document`` in ``locale`` with the given normalised text."""
    row = DocumentAlias(
        document_id=document.id,
        locale=locale,
        text=normalized_text,
        normalized_text=normalized_text,
        source="manual",
        confidence=confidence,
    )
    session.add(row)
    session.flush()
    return row


def make_service(session: Session, jurisdiction: Jurisdiction) -> CatalogueService:
    """Insert and return a catalogue service in ``jurisdiction``, the procedure that states a requirement edge."""
    row = CatalogueService(
        source=DiscoverySource.GOVDATA,
        external_id=uuid.uuid4().hex,
        jurisdiction_id=jurisdiction.id,
        title_i18n={"de": "Leistung"},
        pipeline_stage="T0",
    )
    session.add(row)
    session.flush()
    return row


def make_edge(
    session: Session,
    parent: DiscoveryDocumentCandidate,
    required: DiscoveryDocumentCandidate,
    service: CatalogueService,
) -> None:
    """Store a requirement edge: ``parent`` requires ``required``, as ``service`` states."""
    added = DiscoveryCandidateEdge(
        parent_candidate_id=parent.id,
        required_candidate_id=required.id,
        catalogue_service_id=service.id,
        basis=DiscoveryEdgeBasis.EXPLICIT,
        extractor="llm",
        extractor_version="1",
    )
    session.add(added)
    session.flush()
    remember_text(added.id, "Personalausweis")
