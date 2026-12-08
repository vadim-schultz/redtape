"""The group operator script: two sibling documents form one group once, and a single document creates no group."""

from __future__ import annotations

import math
import uuid
from typing import Final

from app.config import Settings, settings
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction
from app.models.resolution import DocumentGroup
from app.models.search import EMBEDDING_DIM
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from scripts.resolve_groups import GroupCounts, run_group_pass

from features.resolution.repositories.support import (
    EMBEDDING_MODEL,
    assign,
    embed,
    make_candidate,
    make_document,
    make_jurisdiction,
    make_run,
)

SHARED: Final = 0.95
"""The first component of every identity vector; two identity vectors have cosine ``SHARED * SHARED``."""


def _identity_vector(own_axis: int) -> list[float]:
    """Return a unit vector with the shared first axis and its own axis ``own_axis``, close to every other one."""
    vector = [0.0] * EMBEDDING_DIM
    vector[0] = SHARED
    vector[own_axis] = math.sqrt(1.0 - SHARED * SHARED)
    return vector


def _document_with_vector(session: Session, jurisdiction: Jurisdiction, vector: list[float]) -> Document:
    """Return a document whose one member has ``vector`` as its embedding."""
    run = make_run(session)
    candidate = make_candidate(session, jurisdiction)
    embed(session, candidate, vector)
    document = make_document(session, jurisdiction)
    assign(session, candidate, document, run)
    return document


def _group_of(session: Session, document: Document) -> uuid.UUID | None:
    """Return the group of ``document`` as the database holds it now."""
    return session.scalar(select(Document.group_id).where(Document.id == document.id))


def _group_rows(session: Session) -> int:
    """Return how many group rows the database holds."""
    return int(session.scalar(select(func.count()).select_from(DocumentGroup)) or 0)


def _test_settings() -> Settings:
    """Return the application settings with the test embedding model, so the pass reads the vectors the test wrote."""
    return settings.model_copy(update={"embedding_model": EMBEDDING_MODEL})


def test_group_script_links_two_sibling_documents_once(db_session: Session) -> None:
    """Happy path: two sibling documents form one group on the first run, and a second run keeps that one group."""
    jurisdiction = make_jurisdiction(db_session)
    pair = [_document_with_vector(db_session, jurisdiction, _identity_vector(axis)) for axis in (1, 2)]

    first = run_group_pass(db_session, _test_settings())
    second = run_group_pass(db_session, _test_settings())

    groups = {_group_of(db_session, document) for document in pair}
    assert (first, second) == (GroupCounts(created=1, linked=2, dissolved=0), GroupCounts(0, 2, 0))
    assert len(groups) == 1
    assert None not in groups
    assert _group_rows(db_session) == 1


def test_group_script_with_one_document_creates_no_group(db_session: Session) -> None:
    """Negative path: a single document has no sibling, so the run creates no group and reports zero counts."""
    jurisdiction = make_jurisdiction(db_session)
    lone = _document_with_vector(db_session, jurisdiction, _identity_vector(1))

    counts = run_group_pass(db_session, _test_settings())

    assert counts == GroupCounts(created=0, linked=0, dissolved=0)
    assert _group_of(db_session, lone) is None
    assert _group_rows(db_session) == 0
