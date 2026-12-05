"""Read the completeness of chosen candidates."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select

from app.features.discovery.repositories.base import SessionRepository
from app.features.discovery.repositories.candidate_completeness import (
    CandidateCompleteness,
    completeness_columns,
    completeness_subquery,
)


class CompletenessRepository(SessionRepository):
    """Expose the completeness read model to services."""

    def completeness_for(self, candidate_ids: Sequence[UUID]) -> dict[UUID, CandidateCompleteness]:
        """Return the completeness of ``candidate_ids``, keyed by candidate id."""
        if not candidate_ids:
            return {}
        sub = completeness_subquery()
        stmt = select(*completeness_columns(sub)).where(sub.c.candidate_id.in_(candidate_ids))
        values = (CandidateCompleteness.from_row(row) for row in self._session.execute(stmt))
        return {value.candidate_id: value for value in values}
