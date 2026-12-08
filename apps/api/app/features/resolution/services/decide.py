"""Decision: the outcome that the scored documents of one candidate support. It reads scores and writes nothing."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from app.features.resolution.services.evidence import DocumentScore
from app.features.resolution.services.outcomes import Adjudicate, Create, Join, Outcome
from app.features.resolution.services.packet import build_packet
from app.features.resolution.services.policy import ResolutionPolicy
from app.models.resolution import AssignmentMethod


def choose(candidate_id: uuid.UUID, scores: Sequence[DocumentScore], policy: ResolutionPolicy) -> Outcome:
    """Return the outcome for the band of the best score.

    At or above ``accept``, the candidate joins the best document. Between ``floor`` and ``accept``, it goes to the
    adjudicator with a packet. Below ``floor``, or with no document at all, it becomes a singleton.
    ``scores`` is ordered by raw score, highest first, as :func:`score_documents` returns it.
    """
    if scores and scores[0].raw_score >= policy.accept:
        best = scores[0]
        return Join(target_id=best.document_id, method=_method(best), confidence=best.confidence)
    packet = build_packet(candidate_id, scores, floor=policy.floor)
    if packet is None:
        return Create()
    return Adjudicate(packet=packet)


def _method(score: DocumentScore) -> AssignmentMethod:
    """Return the method that names how the candidate reached ``score``'s document."""
    return AssignmentMethod.ALIAS if score.exact_alias else AssignmentMethod.SCORE
