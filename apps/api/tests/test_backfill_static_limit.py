"""The total row limit of a static backfill: ``--limit N`` stops after N rows and ``--after`` resumes (S9b, D-26)."""

from __future__ import annotations

from contextlib import nullcontext

import pytest
from app.models.discovery import DiscoveryClaim
from app.shared.object_store import InMemoryObjectStore
from scripts.backfill_common import run_cli
from scripts.backfill_static_claims import SOURCE as CLAIM_SOURCE
from sqlalchemy.orm import Session

from backfill_claim_support import add_metadata_claims, claim_storage_key


def _pointed(session: Session, claims: list[DiscoveryClaim]) -> list[bool]:
    """Return, for each claim in order, whether its payload pointer is set in the database now."""
    return [claim_storage_key(session, claim.id) is not None for claim in claims]


def _run_limited(monkeypatch: pytest.MonkeyPatch, session: Session, argv: list[str], store: InMemoryObjectStore) -> int:
    """Run the claim backfill entry point over ``session`` and ``store``."""
    monkeypatch.setattr("scripts.backfill_common.SessionLocal", lambda: nullcontext(session))
    monkeypatch.setattr("scripts.backfill_common.get_object_store", lambda: store)
    return run_cli(argv, "test backfill", (CLAIM_SOURCE,))


@pytest.mark.parametrize("batch_args", [[], ["--batch-size", "1"]], ids=["one_batch", "one_row_batches"])
def test_limit_stops_after_n_rows_and_resumes_after_the_last_id(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    batch_args: list[str],
) -> None:
    """Happy path: ``--limit 2`` over five claims writes two pointers, prints ``stopped=limit`` and exits 2; ``--after`` finishes the rest."""
    claims = add_metadata_claims(db_session, 5)
    store = InMemoryObjectStore()

    status = _run_limited(monkeypatch, db_session, ["--limit", "2", *batch_args], store)
    stopped = capsys.readouterr().out

    assert status == 2
    assert f"stopped=limit last_id={claims[1].id}" in stopped
    assert _pointed(db_session, claims) == [True, True, False, False, False]

    resumed = _run_limited(monkeypatch, db_session, ["--after", str(claims[1].id)], store)

    assert resumed == 0
    assert "stopped=finished" in capsys.readouterr().out
    assert _pointed(db_session, claims) == [True, True, True, True, True]


@pytest.mark.parametrize("value", ["0", "-1"])
def test_limit_rejects_zero_and_negative_values_before_any_write(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    value: str,
) -> None:
    """Negative path: a ``--limit`` below one exits 2 with a usage error, and no blob or pointer is written."""
    claims = add_metadata_claims(db_session, 2)
    store = InMemoryObjectStore()

    with pytest.raises(SystemExit) as raised:
        _run_limited(monkeypatch, db_session, ["--limit", value], store)

    assert raised.value.code == 2
    assert f"argument --limit: must be at least 1, got {value}" in capsys.readouterr().err
    assert store.stored_keys() == []
    assert _pointed(db_session, claims) == [False, False]
