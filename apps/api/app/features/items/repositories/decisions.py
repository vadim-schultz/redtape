"""Persistence of link decisions: the decision row first, then its links, in the request transaction (D2, step 2)."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, exists, func, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.features.items.domain.decisions import DecisionDraft
from app.models.document import Document
from app.models.items import EntryDecision, EntryLink, ServiceRequirement
from app.models.resolution import DocumentOrigin


class DecisionRepository:
    """Read and write the decision of one entry text and its links on the request session."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the request session."""
        self._session = session

    def text_exists(self, text_sha256: str) -> bool:
        """Return whether some catalogue entry holds the text with this hash."""
        stmt = select(exists().where(ServiceRequirement.text_sha256 == text_sha256))
        return bool(self._session.scalar(stmt))

    def registry_document_ids(self, ids: Sequence[UUID]) -> set[UUID]:
        """Return the ids in ``ids`` that are registry document items (not tasks, not other documents)."""
        if not ids:
            return set()
        stmt = select(Document.id).where(
            Document.id.in_(ids),
            Document.origin == DocumentOrigin.REGISTRY,
            Document.item_kind == "document",
        )
        return set(self._session.scalars(stmt))

    def write_decision(self, draft: DecisionDraft) -> None:
        """Upsert the decision row, then, for a decided reply, replace its links; an invalid reply keeps its links."""
        self._upsert_decision(draft)
        if draft.outcome == "decided":
            self._replace_links(draft)

    def stored(self, text_sha256: str) -> tuple[EntryDecision, int]:
        """Return the stored decision of the text and its link count, read again after the write."""
        row = self._session.get(EntryDecision, text_sha256, populate_existing=True)
        if row is None:
            raise LookupError(f"no decision stored for {text_sha256}")
        return row, self._link_count(text_sha256)

    def _upsert_decision(self, draft: DecisionDraft) -> None:
        values = _decision_values(draft)
        stmt = pg_insert(EntryDecision).values(**values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[EntryDecision.text_sha256],
            set_={**{k: stmt.excluded[k] for k in values if k != "text_sha256"}, "decided_at": func.now()},
        )
        self._session.execute(stmt)

    def _replace_links(self, draft: DecisionDraft) -> None:
        self._session.execute(delete(EntryLink).where(EntryLink.text_sha256 == draft.text_sha256))
        if draft.links:
            self._session.execute(insert(EntryLink), _link_rows(draft))

    def _link_count(self, text_sha256: str) -> int:
        stmt = select(func.count()).select_from(EntryLink).where(EntryLink.text_sha256 == text_sha256)
        return int(self._session.scalar(stmt) or 0)


def _decision_values(draft: DecisionDraft) -> dict[str, str | int]:
    """Return the columns of the decision row of ``draft``."""
    return {
        "text_sha256": draft.text_sha256,
        "linker_version": draft.linker_version,
        "candidates_sha256": draft.candidates_sha256,
        "outcome": draft.outcome,
        "attempts": draft.attempts,
    }


def _link_rows(draft: DecisionDraft) -> list[dict[str, str | UUID]]:
    """Return the link rows of ``draft``, one for each linked document."""
    return [
        {
            "text_sha256": draft.text_sha256,
            "document_id": link.document_id,
            "finder_model": link.finder_model,
            "confirmer_model": link.confirmer_model,
        }
        for link in draft.links
    ]
