"""Neuron reservations on the budget ledger: no daily ceiling, and an explicit exhaust still refuses (N1)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from app.config import Settings
from app.features.discovery.domain.budget_resources import BudgetResource
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.budgets import BudgetService
from sqlalchemy.orm import Session

NOON = datetime(2026, 10, 26, 12, 0, tzinfo=UTC)
NEURONS = BudgetResource.NEURONS


def _service(session: Session) -> BudgetService:
    return BudgetService(DiscoveryRepository(session), Settings(_env_file=None))


def test_neuron_reservation_is_granted_above_the_old_daily_allotment(db_session: Session) -> None:
    """budget ledger · a 20,000-neuron reservation on an unused day is granted and recorded."""
    service = _service(db_session)

    reservation = service.reserve(NEURONS, Decimal(20_000), NOON)

    assert reservation.granted is True
    assert service.status(NEURONS, NOON).used == Decimal(20_000)


def test_neuron_reservation_is_refused_after_an_explicit_exhaust(db_session: Session) -> None:
    """budget ledger · after an explicit exhaust every neuron reservation is refused and usage stays unchanged."""
    service = _service(db_session)
    service.exhaust(NEURONS, NOON)

    reservation = service.reserve(NEURONS, Decimal(1), NOON)

    assert reservation.granted is False
    assert service.status(NEURONS, NOON).used == Decimal(0)
