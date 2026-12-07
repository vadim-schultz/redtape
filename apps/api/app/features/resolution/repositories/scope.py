"""Document scope: the lowest common ancestor of the jurisdictions of a document's members."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session


def document_scope(session: Session, *, document_id: uuid.UUID) -> uuid.UUID | None:
    """Return the lowest jurisdiction that contains every member of ``document_id``, or None without members."""
    raise NotImplementedError
