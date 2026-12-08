"""Merge: fold one document into a live survivor, moving its members and aliases, and tombstone the loser."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session


def merge_documents(session: Session, *, survivor_id: uuid.UUID, loser_id: uuid.UUID) -> None:
    """Move the members and aliases of ``loser_id`` to ``survivor_id`` and tombstone the loser. Placeholder."""
    raise NotImplementedError
