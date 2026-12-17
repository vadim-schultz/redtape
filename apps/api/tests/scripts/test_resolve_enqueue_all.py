"""The enqueue operator script: one open resolution task per embedded candidate, and no duplicate on a second run."""

from __future__ import annotations

import pytest
from app.config import Settings, settings
from app.features.discovery import dependencies as discovery_dependencies
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.resolution import ResolutionTask
from app.shared.object_store import (
    InMemoryObjectStore,
    MeteredObjectStore,
    ObjectStore,
    ObjectStoreMeter,
    ObjectStoreUnavailableError,
)
from scripts.resolve_enqueue_all import EnqueueCounts, run_enqueue_all
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from features.resolution.controllers.support import open_task_count, stub_object_store
from features.resolution.repositories.support import EMBEDDING_MODEL, embed, make_jurisdiction, unit_vector
from features.resolution.services.support import make_titled_candidate


def _test_settings() -> Settings:
    """Return the application settings with the test embedding model, so the script reads the vectors the test wrote."""
    return settings.model_copy(update={"embedding_model": EMBEDDING_MODEL})


def _embedded_candidates(session: Session) -> list[DiscoveryDocumentCandidate]:
    """Insert two candidates with a vector of the test model and one candidate without, and return the embedded two."""
    jurisdiction = make_jurisdiction(session)
    embedded = [make_titled_candidate(session, jurisdiction, f"Antrag {n}") for n in range(2)]
    for candidate in embedded:
        embed(session, candidate, unit_vector(0.5))
    make_titled_candidate(session, jurisdiction, "Ohne Vektor")
    return embedded


def test_enqueue_all_script_creates_one_task_per_embedded_candidate(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Happy path: the script queues each embedded candidate once and leaves the candidate without a vector alone."""
    stub_object_store(monkeypatch)
    embedded = _embedded_candidates(db_session)

    counts = run_enqueue_all(db_session, _test_settings())

    assert counts == EnqueueCounts(enqueued=2, skipped=0)
    assert [open_task_count(db_session, candidate.id) for candidate in embedded] == [1, 1]


def test_enqueue_all_script_run_twice_creates_no_duplicates(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative path: a second run queues nothing, skips both candidates, and keeps one task each."""
    stub_object_store(monkeypatch)
    embedded = _embedded_candidates(db_session)
    run_enqueue_all(db_session, _test_settings())

    second = run_enqueue_all(db_session, _test_settings())

    assert second == EnqueueCounts(enqueued=0, skipped=2)
    task_rows = db_session.scalar(
        select(func.count())
        .select_from(ResolutionTask)
        .where(ResolutionTask.candidate_id.in_([candidate.id for candidate in embedded]))
    )
    assert task_rows == 2


def test_enqueue_all_runs_with_a_configured_store(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """Happy path: with a store configured, the script takes it from the discovery provider and queues each embedded candidate."""
    meters: list[ObjectStoreMeter] = []
    store = InMemoryObjectStore()

    def configured(meter: ObjectStoreMeter) -> ObjectStore:
        """Record the meter the script passes, and answer with a metered in-memory store."""
        meters.append(meter)
        return MeteredObjectStore(store, meter)

    monkeypatch.setattr(discovery_dependencies, "get_object_store", configured)
    embedded = _embedded_candidates(db_session)

    counts = run_enqueue_all(db_session, _test_settings())

    assert counts == EnqueueCounts(enqueued=2, skipped=0)
    assert len(meters) == 1
    assert [open_task_count(db_session, candidate.id) for candidate in embedded] == [1, 1]


def test_enqueue_all_without_a_store_raises_and_enqueues_nothing(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative path: with no store configured the script raises the unavailable error and queues no task."""
    monkeypatch.setattr(discovery_dependencies, "get_object_store", lambda meter: None)
    embedded = _embedded_candidates(db_session)

    with pytest.raises(ObjectStoreUnavailableError):
        run_enqueue_all(db_session, _test_settings())

    assert [open_task_count(db_session, candidate.id) for candidate in embedded] == [0, 0]
