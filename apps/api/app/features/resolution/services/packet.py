"""Closed packets of the resolution queue: the documents an adjudicator may choose from, and the excerpts of a summary."""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from app.features.resolution.services.evidence import DocumentScore
from app.features.resolution.services.outcomes import AdjudicationPacket, PacketEntry
from app.schema.resolution.machine import MAX_EXCERPT_CHARS, MAX_SUMMARY_EXCERPTS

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


SUMMARY_ORIGIN: Final = "summary-v1"
"""The prompt version that writes a summary; a stored summary names it in ``summary_origin``. It mirrors the worker's prompt."""


@dataclass(frozen=True, slots=True)
class SummaryPacket:
    """The excerpts a summary is composed from, and the hash of them under :data:`SUMMARY_ORIGIN`."""

    excerpts: tuple[str, ...]
    input_hash: str


def build_summary_packet(texts: Sequence[str]) -> SummaryPacket | None:
    """Return the packet of the first distinct ``texts``, capped in count and length; ``None`` when none is usable."""
    excerpts = _capped(texts)
    if not excerpts:
        return None
    return SummaryPacket(excerpts=excerpts, input_hash=_input_hash(excerpts))


def _capped(texts: Sequence[str]) -> tuple[str, ...]:
    """Return the distinct non-blank ``texts`` in order, each cut to the excerpt length, at most the excerpt count."""
    cut = (text.strip()[:MAX_EXCERPT_CHARS] for text in texts)
    distinct = dict.fromkeys(text for text in cut if text)
    return tuple(distinct)[:MAX_SUMMARY_EXCERPTS]


def _input_hash(excerpts: tuple[str, ...]) -> str:
    """Return the SHA-256 of the origin and the sorted excerpts, so the order of the rows does not move the hash."""
    body = json.dumps([SUMMARY_ORIGIN, *sorted(excerpts)], ensure_ascii=False)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()
