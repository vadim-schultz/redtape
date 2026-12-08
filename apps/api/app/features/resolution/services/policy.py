"""Resolution policy: the thresholds and the versions that one resolver run applies."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ResolutionPolicy:
    """The accept and floor thresholds, the hysteresis margin and the versions of one resolver.

    ``accept`` joins a document, ``floor`` below which no merge is proposed, and ``hysteresis_margin`` is the gain a
    new document must show before a member moves. The values are injected; the resolver never holds a literal.
    """

    accept: float
    floor: float
    hysteresis_margin: float
    neighbour_limit: int
    embedding_model: str
    algorithm_version: str
    calibration_version: str
