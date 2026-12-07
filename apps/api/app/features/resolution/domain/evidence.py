"""Evidence for one candidate and one document, and the raw score that the evidence gives."""

from __future__ import annotations

from dataclasses import dataclass

from app.features.resolution.domain.settings import ResolutionSettings


@dataclass(frozen=True, slots=True)
class PairEvidence:
    """The signals that compare a candidate with a document. A ``None`` signal is missing, not zero."""

    exact_alias: bool
    cannot_link: bool
    title_cosine: float | None = None
    member_cosine: float | None = None
    category_agreement: float | None = None
    edge_jaccard: float | None = None
    jurisdiction_overlap: float | None = None
    url_overlap: float | None = None


def score_pair(evidence: PairEvidence, settings: ResolutionSettings) -> float:
    """Return the raw score of a candidate and document pair, in [0, 1]."""
    raise NotImplementedError
