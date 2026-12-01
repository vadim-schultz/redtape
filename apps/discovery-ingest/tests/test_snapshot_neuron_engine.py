"""Page translations on a neuron-billed engine: the neuron ledger above the query floor, and no character share (discovery stabilisation C8)."""

from __future__ import annotations

import pytest
from discovery_ingest.operations.snapshot_drain import Pacing, meter_for_engine
from discovery_ingest.worker.floored_meter import FlooredMeter

from ledger_fakes import FakeLedger, guard_for
from translate_fakes import ScriptedEngine


def test_a_neuron_engine_meters_pages_on_the_neuron_ledger_above_the_query_floor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """snapshot meter · a neuron-billed engine gets the floored neuron meter, not the character share."""
    guard = guard_for(monkeypatch, FakeLedger(5000.0))

    meter = meter_for_engine(
        ScriptedEngine(unit="neurons"), guard, share=0.6, pacing=Pacing(), neuron_budget=800.0, reserve=1000.0
    )

    assert isinstance(meter, FlooredMeter)


def test_a_neuron_engine_spends_nothing_when_the_ledger_is_at_the_query_floor(monkeypatch: pytest.MonkeyPatch) -> None:
    """snapshot meter · with the neuron ledger at or below the query floor no page is claimed: the meter is None."""
    guard = guard_for(monkeypatch, FakeLedger(900.0))

    meter = meter_for_engine(
        ScriptedEngine(unit="neurons"), guard, share=0.6, pacing=Pacing(), neuron_budget=800.0, reserve=1000.0
    )

    assert meter is None


def test_a_neuron_engine_refuses_a_run_without_a_neuron_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    """snapshot meter · a neuron-billed run with no --neuron-budget raises before anything is claimed."""
    guard = guard_for(monkeypatch, FakeLedger(5000.0))

    with pytest.raises(ValueError, match="neuron_budget"):
        meter_for_engine(
            ScriptedEngine(unit="neurons"), guard, share=0.6, pacing=Pacing(), neuron_budget=None, reserve=1000.0
        )
