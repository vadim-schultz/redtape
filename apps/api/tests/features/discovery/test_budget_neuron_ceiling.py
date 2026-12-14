"""Neuron reservations on the budget ledger: no daily ceiling, and an explicit exhaust still refuses (N1)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from app.config import Settings
from app.features.discovery.domain.budget_resources import BudgetResource
from app.features.discovery.domain.budget_status import BudgetStatus
from app.features.discovery.flow.domain.facts import StageReading, stage_facts
from app.features.discovery.flow.domain.queue_figures import QueueFigures
from app.features.discovery.flow.domain.thresholds import FlowThresholds
from app.features.discovery.flow.repositories.reads import NO_INTAKE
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


def test_the_settings_carry_no_daily_neuron_ceiling() -> None:
    """budget settings · the default leaves the daily neuron cap unset, so the ledger reads it as unlimited."""
    assert Settings(_env_file=None).budget_neurons_daily is None


def test_an_explicit_neuron_cap_from_the_environment_still_refuses_above_it(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """budget settings · an operator-set BUDGET_NEURONS_DAILY is enforced: the cap shows and a reservation above it is refused."""
    monkeypatch.setenv("BUDGET_NEURONS_DAILY", "8000")
    service = _service(db_session)

    refused = service.reserve(NEURONS, Decimal(8001), NOON)

    assert (service.status(NEURONS, NOON).cap, refused.granted) == (8000, False)


def test_budget_status_reports_an_unlimited_neuron_cap_and_records_the_usage(db_session: Session) -> None:
    """budget status · an unlimited neuron day has no cap and no remaining value, and its usage is still recorded."""
    service = _service(db_session)
    service.reserve(NEURONS, Decimal(20_000), NOON)

    status = service.status(NEURONS, NOON)

    assert (status.cap, status.remaining, status.used) == (None, None, Decimal(20_000))


def test_the_other_resources_keep_their_caps(db_session: Session) -> None:
    """budget status · lifting the neuron ceiling leaves every other resource capped."""
    service = _service(db_session)

    browser = service.status(BudgetResource.BROWSER_SECONDS, NOON)

    assert (browser.cap, browser.remaining) == (570, Decimal(570))


def _reading(allotment: BudgetStatus | None) -> StageReading:
    return StageReading(
        queue=QueueFigures(ready=1, completed_24h=0, failed_24h=0),
        intake=NO_INTAKE,
        last_run=None,
        last_run_age_hours=None,
        upstream_overdue=False,
        allotment=allotment,
    )


def _neurons(*, cap: int | None, exhausted: bool) -> BudgetStatus:
    return BudgetStatus(NEURONS, "2026-10-26", cap, Decimal(12_000), exhausted)


def test_an_unlimited_allotment_has_headroom_and_is_not_full() -> None:
    """flow facts · an unlimited neuron allotment that is not exhausted has headroom and is not full."""
    facts = stage_facts(_reading(_neurons(cap=None, exhausted=False)), FlowThresholds())

    assert (facts.has_headroom, facts.allotment_full) == (True, False)


def test_an_exhausted_unlimited_allotment_has_no_headroom_and_is_full() -> None:
    """flow facts · an explicit exhaust closes an unlimited allotment: no headroom, and it is full."""
    facts = stage_facts(_reading(_neurons(cap=None, exhausted=True)), FlowThresholds())

    assert (facts.has_headroom, facts.allotment_full) == (False, True)
