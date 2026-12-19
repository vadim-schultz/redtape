"""Builders shared by the resolution queue tests: an ambiguous candidate, a queue on a fixed clock and task reads."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Final
from uuid import UUID

import pytest
from app.features.discovery import dependencies as discovery_dependencies
from app.features.resolution.services.queue import ResolutionQueue
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.resolution import ResolutionRun, ResolutionTask
from app.models.search import CANONICAL_LOCALE, CandidateEmbedding, WorkTaskStatus
from app.schema.resolution.machine import ResolutionCompleteItem
from app.shared.object_store import InMemoryObjectStore, MeteredObjectStore
from sqlalchemy import select
from sqlalchemy.orm import Session

from embedding_support import make_key
from features.resolution.repositories.support import (
    EMBEDDING_MODEL,
    assign,
    embed,
    make_candidate,
    make_document,
    make_jurisdiction,
    make_run,
    unit_vector,
)
from features.resolution.services.support import make_resolver, make_titled_candidate
from search_support import search_store

NOW: Final = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
"""The instant the fixed clocks of these tests return."""
BAND_COSINES: Final = (0.78, 0.75, 0.72, 0.70, 0.65, 0.60)
"""Six member cosines between the floor and accept of the test policy, in descending order."""


def stub_object_store(monkeypatch: pytest.MonkeyPatch) -> None:
    """Answer the discovery ``object_store`` provider with an in-memory store under the ledger meter, as the discovery tests do."""
    monkeypatch.setattr(
        discovery_dependencies,
        "get_object_store",
        lambda meter: MeteredObjectStore(InMemoryObjectStore(), meter),
    )


def fixed_clock(at: datetime = NOW) -> Callable[[], datetime]:
    """Return a clock that always answers ``at``."""
    return lambda: at


def make_queue(session: Session, at: datetime = NOW) -> ResolutionQueue:
    """Return a queue over the test resolver, reading the time from :func:`fixed_clock`, with an in-memory store."""
    return ResolutionQueue(session, make_resolver(), clock=fixed_clock(at), object_store=search_store())


def ambiguous_candidate(
    session: Session, title: str = "Heiratsurkunde"
) -> tuple[DiscoveryDocumentCandidate, list[Document]]:
    """Return a candidate titled ``title`` in the ambiguous band, and the six documents it lies between, best first."""
    jurisdiction = make_jurisdiction(session)
    run = make_run(session)
    documents: list[Document] = []
    for cosine in BAND_COSINES:
        document = make_document(session, jurisdiction)
        member = make_candidate(session, jurisdiction)
        embed(session, member, unit_vector(cosine))
        assign(session, member, document, run)
        documents.append(document)
    candidate = make_titled_candidate(session, jurisdiction, title)
    embed(session, candidate, unit_vector(1.0))
    return candidate, documents


def verdict_item(task: ResolutionTask, verdict: dict[str, str]) -> ResolutionCompleteItem:
    """Return the complete item that posts ``verdict`` for ``task``."""
    return ResolutionCompleteItem(task_id=task.id, verdict=verdict)


def task_for(session: Session, candidate_id: UUID) -> ResolutionTask:
    """Return the most recently created resolution task of ``candidate_id``."""
    stmt = (
        select(ResolutionTask)
        .where(ResolutionTask.candidate_id == candidate_id)
        .order_by(ResolutionTask.created_at.desc())
    )
    task = session.scalars(stmt).first()
    assert task is not None, f"candidate {candidate_id} has no resolution task"
    return task


def open_task_for(session: Session, candidate_id: UUID) -> ResolutionTask:
    """Return the one open (pending or claimed) resolution task of ``candidate_id``."""
    stmt = select(ResolutionTask).where(
        ResolutionTask.candidate_id == candidate_id,
        ResolutionTask.status.in_((WorkTaskStatus.PENDING, WorkTaskStatus.CLAIMED)),
    )
    task = session.scalars(stmt).one()
    return task


def open_task_count(session: Session, candidate_id: UUID) -> int:
    """Return how many open (pending or claimed) resolution tasks ``candidate_id`` has."""
    stmt = select(ResolutionTask).where(
        ResolutionTask.candidate_id == candidate_id,
        ResolutionTask.status.in_((WorkTaskStatus.PENDING, WorkTaskStatus.CLAIMED)),
    )
    return len(session.scalars(stmt).all())


def store_text_hash(session: Session, candidate_id: UUID, text_hash: str) -> None:
    """Set the text hash of the stored canonical-locale vector of ``candidate_id``, as a completed embedding does."""
    row = session.scalars(
        select(CandidateEmbedding).where(
            CandidateEmbedding.candidate_id == candidate_id,
            CandidateEmbedding.model == EMBEDDING_MODEL,
            CandidateEmbedding.locale == CANONICAL_LOCALE,
        )
    ).one()
    row.text_hash = text_hash
    session.flush()


def run_count(session: Session) -> int:
    """Return how many resolution runs exist, to show that a rejected verdict opened none."""
    return len(session.scalars(select(ResolutionRun)).all())


def new_key_id(session: Session) -> UUID:
    """Add a machine API key and return its id, the owner of a claim."""
    return make_key(session, "resolution-test").id
