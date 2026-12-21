"""The total row limit of a static backfill: ``--limit N`` stops after N rows and ``--after`` resumes (S9b, D-26)."""

from __future__ import annotations

import uuid
from contextlib import nullcontext

import pytest
from app.models.discovery import CatalogueService
from app.shared.object_store import InMemoryObjectStore
from scripts.backfill_common import run_cli
from scripts.backfill_static_catalogue import RAW_SOURCE
from sqlalchemy import select
from sqlalchemy.orm import Session

from discovery_support import _catalogue


class OpenHeadroom:
    """Room for every write."""

    def ensure_room(self) -> None:
        """Never raise."""


def _rows(session: Session, count: int) -> list[CatalogueService]:
    """Add ``count`` catalogue rows with a source record and no pointer, sorted by id."""
    rows = [_catalogue(session, external_id=f"svc-{uuid.uuid4().hex[:8]}") for _ in range(count)]
    return sorted(rows, key=lambda row: row.id)


def _pointed(session: Session, rows: list[CatalogueService]) -> list[bool]:
    """Return, for each row in order, whether its raw payload pointer is set in the database now."""
    pointers = [
        session.scalar(select(CatalogueService.raw_payload_storage_key).where(CatalogueService.id == row.id))
        for row in rows
    ]
    return [pointer is not None for pointer in pointers]


def _run_limited(monkeypatch: pytest.MonkeyPatch, session: Session, argv: list[str], store: InMemoryObjectStore) -> int:
    """Run the raw-column backfill entry point over ``session`` and ``store``, with room for every write."""
    monkeypatch.setattr("scripts.backfill_common.SessionLocal", lambda: nullcontext(session))
    monkeypatch.setattr("scripts.backfill_common.ledger_object_store", lambda _session: store)
    monkeypatch.setattr("scripts.backfill_common.db_headroom", OpenHeadroom())
    return run_cli(argv, "test backfill", (RAW_SOURCE,))


@pytest.mark.parametrize("batch_args", [[], ["--batch-size", "1"]], ids=["one_batch", "one_row_batches"])
def test_limit_stops_after_n_rows_and_resumes_after_the_last_id(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    batch_args: list[str],
) -> None:
    """Happy path: ``--limit 2`` over five rows writes two pointers, prints ``stopped=limit`` and exits 2; ``--after`` finishes the rest."""
    rows = _rows(db_session, 5)
    store = InMemoryObjectStore()

    status = _run_limited(monkeypatch, db_session, ["--limit", "2", *batch_args], store)
    stopped = capsys.readouterr().out

    assert status == 2
    assert f"stopped=limit last_id={rows[1].id}" in stopped
    assert _pointed(db_session, rows) == [True, True, False, False, False]

    resumed = _run_limited(monkeypatch, db_session, ["--after", str(rows[1].id)], store)

    assert resumed == 0
    assert "stopped=finished" in capsys.readouterr().out
    assert _pointed(db_session, rows) == [True, True, True, True, True]


@pytest.mark.parametrize("value", ["0", "-1"])
def test_limit_rejects_zero_and_negative_values_before_any_write(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    value: str,
) -> None:
    """Negative path: a ``--limit`` below one exits 2 with a usage error, and no blob or pointer is written."""
    rows = _rows(db_session, 2)
    store = InMemoryObjectStore()

    with pytest.raises(SystemExit) as raised:
        _run_limited(monkeypatch, db_session, ["--limit", value], store)

    assert raised.value.code == 2
    assert f"argument --limit: must be at least 1, got {value}" in capsys.readouterr().err
    assert store.stored_keys() == []
    assert _pointed(db_session, rows) == [False, False]
