"""Persistence of service keys: the rows that name an item, or no item, and the titles that ``GET /keys`` reads."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.features.items.domain.keys import KeyTitleRow
from app.models.discovery import CatalogueService
from app.models.items import DocumentServiceKey


class ServiceKeyRepository:
    """Read and write service keys on the request session."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the request session."""
        self._session = session

    def insert_keys(self, owners: Mapping[str, UUID | None]) -> int:
        """Insert the keys that have no row, each with its item or with no item (``None``). Return the inserted count."""
        if not owners:
            return 0
        rows = [{"leika_key": key, "document_id": owner} for key, owner in owners.items()]
        stmt = (
            pg_insert(DocumentServiceKey)
            .values(rows)
            .on_conflict_do_nothing(index_elements=["leika_key"])
            .returning(DocumentServiceKey.leika_key)
        )
        return len(self._session.scalars(stmt).all())

    def keys_held_by_other_items(self, expected: Mapping[str, UUID]) -> list[str]:
        """Return the keys in ``expected`` whose stored row names another item, sorted."""
        if not expected:
            return []
        stmt = select(DocumentServiceKey.leika_key, DocumentServiceKey.document_id).where(
            DocumentServiceKey.leika_key.in_(list(expected))
        )
        held = [
            key for key, owner in self._session.execute(stmt).tuples() if owner is not None and owner != expected[key]
        ]
        return sorted(held)

    def undecided_keys(self, *, after: str | None, limit: int) -> list[str]:
        """Return up to ``limit`` distinct service keys with no row, in key order, after ``after``."""
        key = CatalogueService.steckbrief_key
        stmt = select(key).where(key.is_not(None), key.not_in(select(DocumentServiceKey.leika_key))).distinct()
        if after is not None:
            stmt = stmt.where(key > after)
        rows = self._session.scalars(stmt.order_by(key).limit(limit))
        return [row for row in rows if row is not None]

    def key_title_rows(self, keys: Sequence[str]) -> dict[str, list[KeyTitleRow]]:
        """Return the catalogue rows of each key in ``keys``, each with its German title."""
        if not keys:
            return {}
        stmt = select(CatalogueService.steckbrief_key, CatalogueService.external_id, CatalogueService.title_i18n).where(
            CatalogueService.steckbrief_key.in_(keys)
        )
        grouped: dict[str, list[KeyTitleRow]] = defaultdict(list)
        for key, external_id, title in self._session.execute(stmt).tuples():
            if key is not None:
                grouped[key].append(KeyTitleRow(external_id=external_id, title=title.get("de")))
        return dict(grouped)
