"""Grounding rule for category codes: vocabulary first, then the calibrated threshold (K4)."""

from __future__ import annotations

from collections.abc import Collection, Sequence

from discovery_ingest.extract.llm.calibration import meets_threshold
from discovery_ingest.extract.llm.ground_state import Tally
from discovery_ingest.extract.llm.schema import CategoryVote


def _first_votes(votes: Sequence[CategoryVote]) -> list[CategoryVote]:
    """Return the first vote of each code, in order."""
    first: dict[str, CategoryVote] = {}
    for vote in votes:
        first.setdefault(vote.code, vote)
    return list(first.values())


def _known_votes(votes: Sequence[CategoryVote], vocabulary: Collection[str], tally: Tally) -> list[CategoryVote]:
    """Return the votes whose code is in the vocabulary; count the others as unknown codes."""
    known = [vote for vote in votes if vote.code in vocabulary]
    tally.unknown_codes += len(votes) - len(known)
    return known


def _confident_codes(votes: Sequence[CategoryVote], tally: Tally) -> list[str]:
    """Return the codes whose calibrated precision reaches the target; count the others as below threshold."""
    confident = [vote.code for vote in votes if meets_threshold(vote.code, vote.confidence)]
    tally.below_threshold += len(votes) - len(confident)
    return confident


def keep_codes(votes: Sequence[CategoryVote], vocabulary: Collection[str], limit: int, tally: Tally) -> tuple[str, ...]:
    """Keep the distinct vocabulary codes whose calibrated precision reaches the target, in order, capped at ``limit``.

    Codes outside the vocabulary count as unknown; codes below the target count as ``below_threshold``.
    """
    known = _known_votes(_first_votes(votes), vocabulary, tally)
    return tuple(_confident_codes(known, tally)[:limit])
