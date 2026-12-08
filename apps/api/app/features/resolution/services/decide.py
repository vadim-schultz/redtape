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
    return _join(scores, policy) or _adjudicate(candidate_id, scores, policy) or Create()


def _join(scores: Sequence[DocumentScore], policy: ResolutionPolicy) -> Join | None:
    """Return a join to the best accepted document, merging the other accepted documents into it, or None.

    A candidate that reaches two or more documents bridges them, so the other accepted documents are the losers.
    """
    accepted = [score for score in scores if score.raw_score >= policy.accept]
    if not accepted:
        return None
    best = accepted[0]
    return Join(
        target_id=best.document_id,
        method=_method(best),
        confidence=best.confidence,
        merge_ids=tuple(score.document_id for score in accepted[1:]),
    )


def _adjudicate(
    candidate_id: uuid.UUID, scores: Sequence[DocumentScore], policy: ResolutionPolicy
) -> Adjudicate | None:
    """Return the adjudication of the candidate when a document reaches ``floor``, and None otherwise."""
    packet = build_packet(candidate_id, scores, floor=policy.floor)
    return None if packet is None else Adjudicate(packet=packet)


def _method(score: DocumentScore) -> AssignmentMethod:
    """Return the method that names how the candidate reached ``score``'s document."""
    return AssignmentMethod.ALIAS if score.exact_alias else AssignmentMethod.SCORE
