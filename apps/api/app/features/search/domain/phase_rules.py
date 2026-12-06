"""Phase priority bands for embedding tasks: a pure rule."""

from __future__ import annotations


def embedding_priority(phase: int = 1) -> int:
    """Calculate priority for an embedding task.

    Priority bands by phase:
      phase=1: 0–99,999 (breadth-first)
      phase=2: 100,000–199,999 (depth-first)
      phase=3: 200,000–299,999 (refresh)

    Within phase, all embeddings have the same priority (uniform distribution).

    Args:
        phase: The phase number (default 1)

    Returns:
        The priority value within the phase band
    """
    phase_band = (phase - 1) * 100_000
    return phase_band + 100  # constant offset; no confidence ranking
