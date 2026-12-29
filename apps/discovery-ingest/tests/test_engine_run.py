"""One run of an engine: the usage of every answered call is counted in the engine's unit, and only a refusal stops it."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from discovery_ingest.translation.engine_run import EngineRun
from discovery_ingest.translation.errors import QuotaExceeded, TransientError, TranslationEngineError, Unauthorised
from discovery_ingest.translation.units import UsageUnit
from discovery_ingest.worker.stop import StopDrain

from translate_fakes import ScriptedEngine
from translation_fakes import batch, unit

ONE_UNIT = batch(unit("a", "Antrag"))


@pytest.mark.parametrize(
    ("unit_name", "reported"),
    [("neurons", (40.0, 0, 0)), ("characters", (0.0, 40, 0)), ("subscription", (0.0, 0, 40))],
)
def test_concurrent_calls_add_up_under_the_engines_own_unit(
    unit_name: UsageUnit, reported: tuple[float, int, int]
) -> None:
    """engine run · happy: 20 concurrent calls of 2 each report 40 in the engine's unit and nothing in the others."""
    run = EngineRun(ScriptedEngine(unit=unit_name, neurons=2.0))

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _index: run.translate(ONE_UNIT), range(20)))

    assert (run.neurons, run.characters, run.tokens) == reported


@pytest.mark.parametrize(
    ("refusal", "reason"),
    [(QuotaExceeded("the allowance is used up"), "llm_quota"), (Unauthorised("bad key"), "error")],
)
def test_a_provider_refusal_stops_the_run_with_its_reason_and_counts_nothing(
    refusal: TranslationEngineError, reason: str
) -> None:
    """engine run · negative: a quota or credential refusal becomes the stop of the drain."""
    run = EngineRun(ScriptedEngine(refusal))

    with pytest.raises(StopDrain) as stop:
        run.translate(ONE_UNIT)

    assert stop.value.reason == reason and run.neurons == 0.0


def test_any_other_engine_failure_passes_through_to_the_caller() -> None:
    """engine run · negative: a transient failure fails only its batch, so the drain sees the engine's own error."""
    run = EngineRun(ScriptedEngine(TransientError("try again")))

    with pytest.raises(TransientError):
        run.translate(ONE_UNIT)
