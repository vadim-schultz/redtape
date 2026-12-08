"""Adjudication packet: the closed set of documents that the adjudicator may choose from for one candidate."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Final

from app.features.resolution.services.evidence import DocumentScore
from app.features.resolution.services.outcomes import AdjudicationPacket, PacketEntry

PACKET_LIMIT: Final = 5
"""The most documents the adjudicator sees, which is the closed set of D-8. The adjudicator may also answer none."""


def build_packet(
    candidate_id: uuid.UUID, scores: Sequence[DocumentScore], *, floor: float
) -> AdjudicationPacket | None:
    """Return the packet of the highest-scoring documents at or above ``floor``, or None when no document qualifies.

    ``scores`` is ordered by raw score, highest first.
    """
    qualifying = [score for score in scores if score.raw_score >= floor][:PACKET_LIMIT]
    if not qualifying:
        return None
    return AdjudicationPacket(
        candidate_id=candidate_id,
        documents=tuple(
            PacketEntry(document_id=score.document_id, raw_score=score.raw_score, confidence=score.confidence)
            for score in qualifying
        ),
    )
