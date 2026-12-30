"""Read the distinct entry texts of the catalogue, with their decisions and link counts (D2, step 1)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.items import EntryDecision, EntryLink, ServiceRequirement


class EntryListRepository:
    """Read one page of distinct entry texts and the decisions of those texts, on the request session."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the request session."""
        self._session = session

    def text_page(self, *, after: str | None, limit: int) -> list[tuple[str, str, int]]:
        """Return up to ``limit`` distinct texts after the hash ``after``, as ``(hash, text, service count)``."""
        stmt = (
            select(
                ServiceRequirement.text_sha256,
                func.min(ServiceRequirement.text),
                func.count(ServiceRequirement.id),
            )
            .group_by(ServiceRequirement.text_sha256)
            .order_by(ServiceRequirement.text_sha256)
            .limit(limit)
        )
        if after is not None:
            stmt = stmt.where(ServiceRequirement.text_sha256 > after)
        return [(text_hash, text, count) for text_hash, text, count in self._session.execute(stmt).tuples()]

    def decisions(self, hashes: Sequence[str]) -> dict[str, tuple[EntryDecision, int]]:
        """Return the decision of each hash in ``hashes`` that has one, with its link count."""
        if not hashes:
            return {}
        links = dict(self._link_counts(hashes))
        stmt = select(EntryDecision).where(EntryDecision.text_sha256.in_(hashes))
        return {row.text_sha256: (row, links.get(row.text_sha256, 0)) for row in self._session.scalars(stmt)}

    def _link_counts(self, hashes: Sequence[str]) -> list[tuple[str, int]]:
        """Return ``(hash, number of links)`` for each hash that has at least one link."""
        stmt = (
            select(EntryLink.text_sha256, func.count())
            .where(EntryLink.text_sha256.in_(hashes))
            .group_by(EntryLink.text_sha256)
        )
        return [(text_hash, count) for text_hash, count in self._session.execute(stmt).tuples()]
