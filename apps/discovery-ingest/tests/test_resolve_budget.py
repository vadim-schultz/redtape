"""resolve budget: the neuron run budget is checked before each claim; a provider refusal refunds or stops the drain."""

from __future__ import annotations

from discovery_ingest.extract.llm.errors import LlmQuotaExceeded, LlmRequestError
from discovery_ingest.worker.resolve_batch import run_resolve_batch
from discovery_ingest.worker.tally import Tally

from resolve_fakes import ResolveApi, ScriptedModel, batch_context, packet, reply, task_uuid


def test_budget_remaining_allows_the_next_claim() -> None:
    """resolve budget · with neurons left in the run budget, the next batch claims and completes again."""
    api = ResolveApi([packet(0, [0, 1]), packet(1, [0, 1])])
    ctx = batch_context(api, ScriptedModel(reply(1), reply(1), neurons=1.0), max_tasks=1)
    tally = Tally()

    first = run_resolve_batch(ctx, tally)
    second = run_resolve_batch(ctx, tally)

    assert (first.size, second.size, second.stop) == (1, 1, None)
    assert len(api.bodies["claim"]) == 2
    assert tally.completed == 2


def test_exhausted_neuron_budget_stops_before_the_next_claim() -> None:
    """resolve budget · once the run's neurons are spent, the next batch stops before it claims anything."""
    api = ResolveApi([packet(0, [0, 1]), packet(1, [0, 1])])
    ctx = batch_context(api, ScriptedModel(reply(1), reply(1), neurons=5.0), max_tasks=1, neuron_budget=2.0)
    tally = Tally()

    run_resolve_batch(ctx, tally)
    second = run_resolve_batch(ctx, tally)

    assert second.size == 0 and second.stop is not None and second.stop.reason == "llm_budget"
    assert len(api.bodies["claim"]) == 1
    assert tally.completed == 1


def test_quota_refusal_exhausts_the_day_and_stops_the_drain() -> None:
    """resolve budget · a provider quota error refunds the call, exhausts the day's neurons, posts nothing and stops."""
    api = ResolveApi([packet(0, [0, 1]), packet(1, [0, 1])])
    ctx = batch_context(api, ScriptedModel(LlmQuotaExceeded("daily neurons used up")))

    result = run_resolve_batch(ctx, Tally())

    assert result.stop is not None and result.stop.reason == "llm_quota"
    assert api.bodies["complete"] == []
    assert api.ledger.writes_to("neurons") == ["reserve", "adjust", "exhaust"]


def test_retryable_request_error_refunds_and_leaves_its_packet_unposted() -> None:
    """resolve budget · a failed request is refunded and its packet gets no verdict; the batch goes on with the next one."""
    api = ResolveApi([packet(0, [0, 1]), packet(1, [0, 1])])
    ctx = batch_context(api, ScriptedModel(LlmRequestError("Cloudflare HTTP 503", retryable=True), reply(1)))
    tally = Tally()

    result = run_resolve_batch(ctx, tally)

    assert result.stop is None and result.size == 2
    assert [item["task_id"] for item in api.bodies["complete"][0]["items"]] == [str(task_uuid(1))]
    assert (tally.completed, tally.failed) == (1, 1)
    assert api.bodies["fail"] == [] and api.bodies["release"] == []
    assert api.ledger.writes_to("neurons") == ["reserve", "adjust", "reserve", "adjust"]
