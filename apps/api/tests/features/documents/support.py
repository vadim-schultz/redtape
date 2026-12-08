"""Builders shared by the document detail, member and redirect tests: resolved documents and their members."""

from __future__ import annotations

from collections.abc import Sequence

from app.models.discovery import DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.resolution import AssignmentMethod, DocumentMember, DocumentOrigin, ResolutionRun
from sqlalchemy.orm import Session

from candidates_public_world import Scene


def resolved_document(
    session: Session,
    scene: Scene,
    slug: str,
    members: Sequence[DiscoveryDocumentCandidate] = (),
    *,
    merged_into: Document | None = None,
) -> Document:
    """Persist a resolved document in the scene's jurisdiction, with each candidate of ``members`` as a singleton member."""
    document = Document(
        jurisdiction_id=scene.jurisdiction.id,
        slug=slug,
        title_i18n={"de": slug},
        description_i18n={"de": ""},
        merged_into_id=None if merged_into is None else merged_into.id,
        origin=DocumentOrigin.RESOLVED,
    )
    session.add(document)
    session.flush()
    for candidate in members:
        assign(session, document, candidate)
    return document


def assign(
    session: Session,
    document: Document,
    candidate: DiscoveryDocumentCandidate,
    *,
    confidence: float = 1.0,
    method: AssignmentMethod = AssignmentMethod.SINGLETON,
) -> DocumentMember:
    """Make ``candidate`` a member of ``document`` with ``confidence`` and ``method``, under a run of its own."""
    run = ResolutionRun(algorithm_version="test", calibration_version="test")
    session.add(run)
    session.flush()
    member = DocumentMember(
        candidate_id=candidate.id,
        document_id=document.id,
        confidence=confidence,
        method=method,
        run_id=run.id,
    )
    session.add(member)
    session.flush()
    return member
