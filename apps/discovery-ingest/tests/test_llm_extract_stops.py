"""llm_extract limits release the claimed tasks and stop the drain; only page problems fail a task (chapter E6, B)."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.extract.llm.errors import LlmAuthError, LlmQuotaExceeded, LlmRequestError
from discovery_ingest.extract.llm.prices import cost
from discovery_ingest.schemas import DrainReport
from discovery_ingest.worker.drain import run_worker_drain
from discovery_ingest.worker.policy import DrainPolicy
from discovery_ingest.worker.run import run_recorded_drain

from drain_deps_for import deps_for
from eval_fakes import long_page_html
from llm_worker_fakes import MODEL, SERVICE, LlmApi, ScriptedLlm, llm_task, resources
from render_fakes import robots_fetcher

POLICY = DrainPolicy(max_tasks=5, kinds=("llm_extract",))


def _tasks(count: int = 3) -> list[dict[str, object]]:
    return [llm_task(url=f"https://portal.example/service/{number}") for number in range(count)]


def _drain(monkeypatch: pytest.MonkeyPatch, api: LlmApi, llm: ScriptedLlm, *, recorded: bool = False) -> DrainReport:
    client: DiscoveryIngestClient = api.client(monkeypatch)
    if recorded:
        return run_recorded_drain(deps_for(client, robots_fetcher(), llm=resources(llm)), POLICY)
    return run_worker_drain(deps_for(client, robots_fetcher(), llm=resources(llm)), POLICY)


def _released(api: LlmApi) -> list[tuple[str, Any]]:
    return api.named("release")


def test_a_quota_error_releases_stops_with_llm_quota_and_the_run_still_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """llm_extract · Workers AI says the day is spent: 3 tasks released, the recorded run succeeds."""
    api, llm = LlmApi(_tasks()), ScriptedLlm(LlmQuotaExceeded("daily free allocation used up"))

    report = _drain(monkeypatch, api, llm, recorded=True)

    assert (report.stop_reason, report.released, report.succeeded, report.llm_calls) == ("llm_quota", 3, True, 1)
    assert report.neurons_used == 0.0
    assert api.finishes[0]["status"] == "succeeded" and api.finishes[0]["stop_reason"] == "llm_quota"


def test_a_507_from_the_mentions_route_releases_as_a_storage_problem_after_counting_the_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """llm_extract · the mentions route answers 507: the paid call is counted, then 3 tasks are released."""
    api, llm = LlmApi(_tasks()), ScriptedLlm(SERVICE)
    api.mention_status, api.mention_detail = 507, '{"detail":"database_soft_limit"}'

    report = _drain(monkeypatch, api, llm)

    assert (report.stop_reason, report.released, report.succeeded, report.failed) == ("storage_unavailable", 3, True, 0)
    assert report.neurons_used == pytest.approx(cost(MODEL, 1000, 200), abs=0.1)
    assert api.posts == ["mentions"]


def test_a_503_on_the_content_route_releases_as_a_storage_problem(monkeypatch: pytest.MonkeyPatch) -> None:
    """llm_extract · the content route answering 503 (object store unavailable) is a storage stop, not a failed page."""
    api, llm = LlmApi(_tasks()), ScriptedLlm(SERVICE)
    api.content_status = 503

    report = _drain(monkeypatch, api, llm)

    assert (report.stop_reason, report.released, report.failed) == ("storage_unavailable", 3, 0)
    assert llm.calls == 0


def test_an_auth_error_releases_and_fails_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """llm_extract · a rejected token is infrastructure: 3 tasks released, the run is failed."""
    api, llm = LlmApi(_tasks()), ScriptedLlm(LlmAuthError("Cloudflare answered 401"))

    report = _drain(monkeypatch, api, llm, recorded=True)

    assert (report.stop_reason, report.released, report.succeeded) == ("error", 3, False)
    assert report.neurons_used == 0.0
    assert api.finishes[0]["status"] == "failed" and "Workers AI" in str(api.finishes[0]["error_detail"])


def test_an_answered_call_counts_its_usage_and_a_failed_call_counts_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """llm_extract · success counts the priced tokens; a timeout counts no neurons and fails only that task."""
    ok = LlmApi(_tasks(1))
    assert _drain(monkeypatch, ok, ScriptedLlm(SERVICE)).neurons_used == pytest.approx(cost(MODEL, 1000, 200), abs=0.1)

    slow = LlmApi(_tasks(2))
    report = _drain(monkeypatch, slow, ScriptedLlm(LlmRequestError("timeout", retryable=True)))

    assert (report.failed, report.released, report.stop_reason) == (2, 0, "batch_limit")
    assert slow.named("fail")[0][1]["retryable"] is True
    assert (report.llm_calls, report.neurons_used) == (2, 0.0)


def test_an_unexpected_error_of_the_model_client_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    """llm_extract · a bug in the client is not a task failure: the error propagates."""
    api = LlmApi(_tasks(1))

    with pytest.raises(RuntimeError, match="boom"):
        _drain(monkeypatch, api, ScriptedLlm(RuntimeError("boom")))

    assert api.named("fail") == []


def test_the_drain_requires_llm_resources_for_the_llm_kind(monkeypatch: pytest.MonkeyPatch) -> None:
    """run_worker_drain · llm_extract without resources is a programming error, raised before anything is claimed."""
    api = LlmApi(_tasks())

    with pytest.raises(ValueError, match="LLM resources"):
        run_worker_drain(deps_for(api.client(monkeypatch), robots_fetcher()), POLICY)

    assert api.batches


def _open_policy() -> DrainPolicy:
    """A drain of the model kind that names no neuron allotment."""
    return DrainPolicy(max_tasks=14, kinds=("llm_extract",))


def _paths(api: LlmApi) -> list[str]:
    """Record the path of every request the fake API serves."""
    paths: list[str] = []
    serve = api.handler

    def recording(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return serve(request)

    api.handler = recording  # type: ignore[method-assign]
    return paths


def test_a_drain_passes_the_old_neuron_allotment_and_reports_neurons_used(monkeypatch: pytest.MonkeyPatch) -> None:
    """llm_extract · 14 long pages cost more than the old 9,500-neuron day; every page completes and is counted."""
    api = LlmApi(_tasks(14), html=long_page_html(25_000))
    paths = _paths(api)
    llm = ScriptedLlm(SERVICE, usage=(8_700, 2_500))

    report = run_worker_drain(deps_for(api.client(monkeypatch), robots_fetcher(), llm=resources(llm)), _open_policy())

    spent = 14 * cost(MODEL, 8_700, 2_500)
    assert spent > 9_500 and report.neurons_used == pytest.approx(spent, abs=0.1)
    assert (report.completed, report.released, report.llm_calls) == (14, 0, 14)
    assert not [path for path in paths if "/budgets" in path]


def test_a_quota_error_stops_with_llm_quota_releases_the_rest_and_calls_no_budget_route(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """llm_extract · Workers AI says the day is spent: 3 tasks go back, nothing is counted, no ledger is told."""
    api = LlmApi(_tasks())
    paths = _paths(api)
    llm = ScriptedLlm(LlmQuotaExceeded("daily free allocation used up"))

    report = run_worker_drain(deps_for(api.client(monkeypatch), robots_fetcher(), llm=resources(llm)), _open_policy())

    assert (report.stop_reason, report.released, report.succeeded, report.llm_calls) == ("llm_quota", 3, True, 1)
    assert report.neurons_used == 0.0 and api.named("fail") == []
    assert not [path for path in paths if "/budgets" in path]
