"""The usage counter of one run: it adds up neurons and calls across threads and refuses nothing."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from discovery_ingest.usage import UsageCounter


def test_concurrent_counts_all_add_up() -> None:
    """usage · happy: 200 calls of 2.5 neurons from 20 threads are all counted."""
    usage = UsageCounter()

    def one_call(_index: int) -> None:
        usage.count_call()
        usage.count_neurons(2.5)

    with ThreadPoolExecutor(max_workers=20) as pool:
        list(pool.map(one_call, range(200)))

    assert (usage.llm_calls, usage.neurons) == (200, 500.0)


def test_a_cost_nobody_reported_adds_nothing() -> None:
    """usage · negative: an unpriced, unreported call adds no neurons."""
    usage = UsageCounter()

    usage.count_neurons(None)

    assert usage.neurons == 0.0
