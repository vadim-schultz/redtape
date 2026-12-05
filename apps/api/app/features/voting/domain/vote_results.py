"""Value types and errors of casting a vote: the cast outcome and the rules a vote can break."""

from __future__ import annotations

from dataclasses import dataclass

from app.models.suggestion_vote import SuggestionVote

__all__ = ["CastResult", "NotFoundError", "SelfVoteError", "SuggestionNotVotableError"]


class NotFoundError(ValueError):
    """Raised when the suggestion being voted on does not exist."""


class SuggestionNotVotableError(ValueError):
    """Raised when the suggestion is not `pending`."""


class SelfVoteError(ValueError):
    """Raised when the caller is the suggestion's submitter (D2)."""


@dataclass(frozen=True, slots=True)
class CastResult:
    """Outcome of casting a vote: the stored vote, and why the suggestion was not decided if a threshold was crossed."""

    vote: SuggestionVote
    promotion_blocked: str | None = None
