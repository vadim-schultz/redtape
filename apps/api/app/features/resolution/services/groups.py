"""Group pass: links sibling documents by centroid similarity. It writes no membership and merges no document."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.features.resolution.domain.groups import GroupPlan, group_plans
from app.features.resolution.repositories.groups import centroid_pairs, write_groups
from app.features.resolution.services.policy import ResolutionPolicy


@dataclass(frozen=True, slots=True)
class GroupPassResult:
    """The groups the pass holds after it ran, each with its members and confidence."""

    groups: tuple[GroupPlan, ...]


class GroupPass:
    """Link documents whose centroids are at least ``threshold`` similar.

    The threshold sits below the merge accept of ``policy``: a group is looser than a merge. It defaults to the merge
    floor. A threshold outside the open interval from zero to the accept is refused.
    """

    def __init__(self, policy: ResolutionPolicy, threshold: float | None = None) -> None:
        """Bind the pass to the embedding model of ``policy`` and to its group threshold."""
        self._model = policy.embedding_model
        self._threshold = policy.floor if threshold is None else threshold
        if not 0.0 < self._threshold < policy.accept:
            raise ValueError(
                f"group threshold {self._threshold} must lie between 0 and the merge accept {policy.accept}"
            )

    def run(self, session: Session) -> GroupPassResult:
        """Link the documents of the current centroids into groups, and return the groups that hold after the pass."""
        pairs = centroid_pairs(session, model=self._model, threshold=self._threshold)
        plans = group_plans(pairs, self._threshold)
        write_groups(session, plans)
        return GroupPassResult(groups=plans)
