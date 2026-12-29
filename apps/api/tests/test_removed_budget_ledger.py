"""The budget ledger is gone: no object write is counted and no budget route exists (N2 loop E)."""

from __future__ import annotations

import pytest
from app.config import settings
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from test_discovery_artifacts_api import StoreSlot, _task, _upload, slot  # noqa: F401
from test_discovery_machine_api import _issue_key

MACHINE_BUDGETS = "/api/v1/discovery/machine/budgets"
BUDGET_ROUTES: tuple[tuple[str, str, dict[str, float] | None], ...] = (
    ("GET", MACHINE_BUDGETS, None),
    ("POST", f"{MACHINE_BUDGETS}/browser_seconds/reserve", {"amount": 1}),
    ("POST", f"{MACHINE_BUDGETS}/browser_seconds/adjust", {"delta": 1}),
    ("POST", f"{MACHINE_BUDGETS}/browser_seconds/exhaust", None),
)


def test_an_upload_succeeds_with_a_zero_r2_operation_setting(
    client: TestClient[Litestar],
    slot: StoreSlot,  # noqa: F811
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Happy path (N2 loop E): with the former Class A cap at zero, an upload still answers 201."""
    key, task = _issue_key(db_session), _task(db_session)
    monkeypatch.setitem(settings.__dict__, "budget_r2_class_a_monthly", 0)

    response = _upload(client, key, task.id)

    assert response.status_code == 201


@pytest.mark.parametrize(("method", "url", "body"), BUDGET_ROUTES)
def test_every_budget_route_answers_404(
    client: TestClient[Litestar], db_session: Session, method: str, url: str, body: dict[str, float] | None
) -> None:
    """Negative path (N2 loop E): with the machine key, no budget route answers; each one is a 404."""
    headers = {"X-API-Key": _issue_key(db_session)}

    response = client.request(method, url, json=body, headers=headers)

    assert response.status_code == 404
