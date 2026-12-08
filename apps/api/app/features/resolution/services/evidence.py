"""Evidence: the signals that compare one candidate with one document, and the calibrated score they give."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.features.resolution.domain.calibration import Calibration
from app.features.resolution.domain.evidence import PairEvidence, score_pair
from app.features.resolution.domain.settings import ResolutionSettings
from app.features.resolution.services.edge_overlap import edge_overlaps
from app.features.resolution.services.identity import CandidateIdentity
from app.features.resolution.services.known_links import KnownLinks
from app.features.resolution.services.retrieval import Retrieved
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.document import Document
from app.url_normalization import normalize_url


@dataclass(frozen=True, slots=True)
class DocumentScore:
    """One document offered for a candidate: its raw pair score, its calibrated confidence, and whether an alias hit."""

    document_id: uuid.UUID
    raw_score: float
    confidence: float
    exact_alias: bool


@dataclass(frozen=True, slots=True)
class ScoringContext:
    """The inputs that every document of one candidate is scored against."""

    candidate: DiscoveryDocumentCandidate
    identity: CandidateIdentity
    retrieved: Retrieved
    weights: ResolutionSettings
    calibration: Calibration
    known: KnownLinks


def score_documents(session: Session, context: ScoringContext) -> list[DocumentScore]:
    """Return one score for each live document that retrieval found, ordered by raw score, highest first."""
    ids = context.retrieved.exact_ids | {neighbour.document_id for neighbour in context.retrieved.neighbours}
    documents = [document for document_id in ids if (document := session.get(Document, document_id)) is not None]
    overlaps = edge_overlaps(session, context.candidate.id, [document.id for document in documents])
    scores = [_score(document, context, overlaps.get(document.id)) for document in documents]
    return sorted(scores, key=lambda score: (-score.raw_score, score.document_id))


def _score(document: Document, context: ScoringContext, edge_jaccard: float | None) -> DocumentScore:
    """Return the calibrated score of ``document`` for the candidate."""
    evidence = _evidence(document, context, edge_jaccard)
    raw = score_pair(evidence, context.weights)
    return DocumentScore(
        document_id=document.id,
        raw_score=raw,
        confidence=context.calibration.precision_for(raw),
        exact_alias=evidence.exact_alias,
    )


def _evidence(document: Document, context: ScoringContext, edge_jaccard: float | None) -> PairEvidence:
    """Return the signals that compare the candidate with ``document``. A signal that cannot be read is missing.

    Category agreement and title cosine are not read here, because D3 provides no reader for mention categories or
    title vectors, and D4 may not add one. Both stay absent, which is neutral: they take no part in the blend. The
    owner decides later whether to add them.
    """
    return PairEvidence(
        exact_alias=document.id in context.retrieved.exact_ids,
        cannot_link=context.known.cannot_link(context.identity.key, document.slug),
        member_cosine=_best_member_cosine(document.id, context.retrieved),
        edge_jaccard=edge_jaccard,
        jurisdiction_overlap=_jurisdiction_overlap(document, context.candidate),
        url_overlap=_url_overlap(document, context.candidate),
    )


def _best_member_cosine(document_id: uuid.UUID, retrieved: Retrieved) -> float | None:
    """Return the highest cosine of a retrieved member of ``document_id``, or None when none was retrieved."""
    cosines = [neighbour.similarity for neighbour in retrieved.neighbours if neighbour.document_id == document_id]
    return max(cosines, default=None)


def _jurisdiction_overlap(document: Document, candidate: DiscoveryDocumentCandidate) -> float:
    """Return 1 when the candidate lies in the document's jurisdiction, and 0 otherwise."""
    return 1.0 if document.jurisdiction_id == candidate.jurisdiction_id else 0.0


def _url_overlap(document: Document, candidate: DiscoveryDocumentCandidate) -> float | None:
    """Return 1 when both normalised URLs are equal, 0 when both exist and differ, and None when one is missing."""
    if candidate.official_url is None or document.normalized_url is None:
        return None
    return 1.0 if normalize_url(candidate.official_url) == document.normalized_url else 0.0
