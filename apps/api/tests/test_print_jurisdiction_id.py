"""Tests for ``scripts.print_jurisdiction_id``."""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
import scripts.print_jurisdiction_id as print_script
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from scripts.print_jurisdiction_id import main
from sqlalchemy.orm import Session

STATE_CODES = [f"{number:02d}" for number in range(1, 17)]


@contextmanager
def _keep_open(session: Session) -> Iterator[Session]:
    """Stand in for ``SessionLocal()`` without closing the fixture session."""

    yield session


@pytest.fixture(autouse=True)
def _use_test_session(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(print_script, "SessionLocal", lambda: _keep_open(db_session))


def _add_region(db_session: Session, code: str) -> uuid.UUID:
    region_id = uuid.uuid4()
    db_session.add(
        Jurisdiction(
            id=region_id,
            kind=JurisdictionKind.REGION,
            geographic_parent_id=None,
            code=code,
            administrative_roles=["REGION"],
            name_i18n={"de": f"Land {code}", "en": f"State {code}"},
        )
    )
    db_session.flush()
    return region_id


def test_print_jurisdiction_id_prints_the_region_id_for_a_state_code(
    db_session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    """Script prints the id of the REGION row whose code is the state code."""
    region_id = _add_region(db_session, "09")

    main(["09"])

    assert capsys.readouterr().out.strip() == str(region_id)


def test_print_jurisdiction_id_prints_a_json_map_for_all(
    db_session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    """The argument ``all`` prints a JSON object from state code to id, for the sixteen states."""
    expected = {code: str(_add_region(db_session, code)) for code in STATE_CODES}

    main(["all"])

    assert json.loads(capsys.readouterr().out) == expected


def test_print_jurisdiction_id_exits_1_when_no_region_has_the_code(capsys: pytest.CaptureFixture[str]) -> None:
    """A state code with no REGION row fails with exit 1, names the code, and prints no id."""
    with pytest.raises(SystemExit) as exc_info:
        main(["09"])

    captured = capsys.readouterr()
    assert exc_info.value.code == 1
    assert captured.out == ""
    assert "09" in captured.err


def test_print_jurisdiction_id_all_exits_1_and_names_the_missing_codes(
    db_session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    """``all`` with a missing state fails with exit 1, names that code, and prints no map."""
    for code in STATE_CODES:
        if code != "10":
            _add_region(db_session, code)

    with pytest.raises(SystemExit) as exc_info:
        main(["all"])

    captured = capsys.readouterr()
    assert exc_info.value.code == 1
    assert captured.out == ""
    assert "10" in captured.err


def test_print_jurisdiction_id_rejects_a_district_code(db_session: Session, capsys: pytest.CaptureFixture[str]) -> None:
    """A five-digit district code is a usage error: exit 2, and no id is printed."""
    _add_region(db_session, "09")

    with pytest.raises(SystemExit) as exc_info:
        main(["09162"])

    captured = capsys.readouterr()
    assert exc_info.value.code == 2
    assert captured.out == ""
