"""Merge: fold one document into a live survivor, moving its members and aliases, and tombstone the loser."""

from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.features.resolution.services.documents import load_document_for_update
from app.features.resolution.services.errors import MergeRefused
from app.features.resolution.services.representative import reselect
from app.models.document import Document
from app.models.resolution import DocumentAlias, DocumentMember


def merge_documents(session: Session, *, survivor_id: uuid.UUID, loser_id: uuid.UUID) -> None:
    """Move the members and aliases of ``loser_id`` to ``survivor_id`` and tombstone the loser.

    Both documents must exist and be live, so no tombstone chain forms (I3). A refused merge writes nothing.
    Raises :class:`MergeRefused` otherwise.
    """
    survivor, loser = _live_pair(session, survivor_id, loser_id)
    if survivor.id == loser.id:
        raise MergeRefused(f"document {survivor.id} cannot merge into itself")
    _move_members(session, loser_id=loser.id, survivor_id=survivor.id)
    _move_aliases(session, loser_id=loser.id, survivor_id=survivor.id)
    loser.merged_into_id = survivor.id
    reselect(session, survivor.id)
    session.flush()


def _live_pair(session: Session, survivor_id: uuid.UUID, loser_id: uuid.UUID) -> tuple[Document, Document]:
    """Lock both documents in id order, then return them if both are live.

    Two merges that name the same pair lock it in one order, so they cannot deadlock. The liveness check runs after the
    lock, so a loser that a concurrent merge tombstoned is refused here.
    """
    locked = {document_id: _locked_live(session, document_id) for document_id in sorted({survivor_id, loser_id})}
    return locked[survivor_id], locked[loser_id]


def _locked_live(session: Session, document_id: uuid.UUID) -> Document:
    """Return the locked document, or raise :class:`MergeRefused` when it is missing or tombstoned."""
    document = load_document_for_update(session, document_id)
    if document is None:
        raise MergeRefused(f"document {document_id} does not exist")
    if document.merged_into_id is not None:
        raise MergeRefused(f"document {document_id} is tombstoned")
    return document


def _move_members(session: Session, *, loser_id: uuid.UUID, survivor_id: uuid.UUID) -> None:
    """Point every membership of the loser at the survivor."""
    session.execute(
        update(DocumentMember).where(DocumentMember.document_id == loser_id).values(document_id=survivor_id)
    )


def _move_aliases(session: Session, *, loser_id: uuid.UUID, survivor_id: uuid.UUID) -> None:
    """Move each alias of the loser to the survivor, or drop it when the survivor already has the same name."""
    held = set(
        session.execute(
            select(DocumentAlias.locale, DocumentAlias.normalized_text).where(DocumentAlias.document_id == survivor_id)
        ).all()
    )
    for alias in session.scalars(select(DocumentAlias).where(DocumentAlias.document_id == loser_id)).all():
        if (alias.locale, alias.normalized_text) in held:
            session.delete(alias)
        else:
            alias.document_id = survivor_id
