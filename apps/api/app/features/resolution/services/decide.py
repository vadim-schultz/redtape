"""Decision: the outcome that the scored documents of one candidate support. It reads scores and writes nothing."""

from __future__ import annotations

from collections.abc import Sequence

from app.features.resolution.services.evidence import DocumentScore
from app.features.resolution.services.outcomes import Create, Join, Outcome
from app.features.resolution.services.policy import ResolutionPolicy
from app.models.resolution import AssignmentMethod


def choose(scores: Sequence[DocumentScore], policy: ResolutionPolicy) -> Outcome:
    """Return a join to the best document when its raw score reaches ``accept``, and a singleton otherwise.

    ``scores`` is ordered by raw score, highest first, as :func:`score_documents` returns it.
    """
    if not scores or scores[0].raw_score < policy.accept:
        return Create()
    best = scores[0]
    return Join(target_id=best.document_id, method=_method(best), confidence=best.confidence)


def _method(score: DocumentScore) -> AssignmentMethod:
    """Return the method that names how the candidate reached ``score``'s document."""
    return AssignmentMethod.ALIAS if score.exact_alias else AssignmentMethod.SCORE
