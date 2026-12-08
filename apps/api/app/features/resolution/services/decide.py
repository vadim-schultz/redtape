"""Decision: the outcome that the scored documents of one candidate support. It reads scores and writes nothing."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from app.features.resolution.services.evidence import DocumentScore
from app.features.resolution.services.outcomes import Adjudicate, Create, Hold, Join, Outcome
from app.features.resolution.services.packet import build_packet
from app.features.resolution.services.policy import ResolutionPolicy
from app.models.resolution import AssignmentMethod, DocumentMember


def choose(
    candidate_id: uuid.UUID,
    scores: Sequence[DocumentScore],
    policy: ResolutionPolicy,
    current: DocumentMember | None,
) -> Outcome:
    """Return the outcome for the scored documents of a candidate, given its current membership.

    A candidate that has a membership moves only when a new document beats it by the hysteresis margin, and it is held
    otherwise. Without a membership, at or above ``accept`` it joins the best document, between ``floor`` and
    ``accept`` it goes to the adjudicator, and below ``floor`` it becomes a singleton.
    ``scores`` is ordered by raw score, highest first, as :func:`score_documents` returns it.
    """
    join = _join(scores, policy, current)
    if join is not None:
        return join
    if current is not None:
        return Hold(document_id=current.document_id, confidence=current.confidence)
    return _adjudicate(candidate_id, scores, policy) or Create()


def beats_hysteresis(new_confidence: float, current_confidence: float, margin: float) -> bool:
    """Return whether ``new_confidence`` exceeds ``current_confidence`` by at least ``margin``."""
    return new_confidence - current_confidence >= margin


def _join(scores: Sequence[DocumentScore], policy: ResolutionPolicy, current: DocumentMember | None) -> Join | None:
    """Return a join to the best accepted document, or None when there is none or the candidate should stay put.

    The other accepted documents are bridged, so they are merged into the target.
    """
    accepted = [score for score in scores if score.raw_score >= policy.accept]
    if not accepted or _holds_against(accepted[0], current, policy):
        return None
    best = accepted[0]
    return Join(
        target_id=best.document_id,
        method=_method(best),
        confidence=best.confidence,
        moved_from=_moved_from(current, best.document_id),
        merge_ids=tuple(score.document_id for score in accepted[1:]),
    )


def _holds_against(best: DocumentScore, current: DocumentMember | None, policy: ResolutionPolicy) -> bool:
    """Return whether the candidate stays in its current document rather than move to ``best``.

    It stays unless ``best`` is a different document whose confidence beats the current one by the margin.
    """
    if current is None or current.document_id == best.document_id:
        return False
    return not beats_hysteresis(best.confidence, current.confidence, policy.hysteresis_margin)


def _moved_from(current: DocumentMember | None, target_id: uuid.UUID) -> uuid.UUID | None:
    """Return the document that the candidate leaves for ``target_id``, or None when it does not move."""
    if current is None or current.document_id == target_id:
        return None
    return current.document_id


def _adjudicate(
    candidate_id: uuid.UUID, scores: Sequence[DocumentScore], policy: ResolutionPolicy
) -> Adjudicate | None:
    """Return the adjudication of the candidate when a document reaches ``floor``, and None otherwise."""
    packet = build_packet(candidate_id, scores, floor=policy.floor)
    return None if packet is None else Adjudicate(packet=packet)


def _method(score: DocumentScore) -> AssignmentMethod:
    """Return the method that names how the candidate reached ``score``'s document."""
    return AssignmentMethod.ALIAS if score.exact_alias else AssignmentMethod.SCORE
