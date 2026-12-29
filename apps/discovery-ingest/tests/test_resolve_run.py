"""resolve run: with RESOLVE_LLM_MODEL unset every packet gets abstain; a model without credentials stops before any claim."""

from __future__ import annotations

import httpx
import pytest
from discovery_ingest.llm_settings import LlmSettings
from discovery_ingest.resolution.run import ResolveEnv, ResolveOptions, run_resolve
from discovery_ingest.schemas import DrainReport
from discovery_ingest.worker.llm_setup import EXIT_MISSING_SETTINGS, LlmSetupError

from llm_transport import failure, settings, success
from resolve_fakes import MODEL, ResolveApi, packet, reply


def test_unset_model_posts_abstain_for_every_packet() -> None:
    """resolve run · with no model set, each leased packet is posted as abstain, and no budget or model call happens."""
    api = ResolveApi([packet(0, [0, 1]), packet(1, [0])])

    env = ResolveEnv(machine=api.machine(), llm=settings(), model=None)

    report = run_resolve(ResolveOptions(max_tasks=20, max_batches=1), env)

    verdicts = [item["verdict"] for body in api.bodies["complete"] for item in body["items"]]
    assert verdicts == [{"verdict": "abstain"}, {"verdict": "abstain"}]
    assert api.ledger.calls == []
    assert (report.claimed, report.completed, report.stop_reason) == (2, 2, "batch_limit")


def test_model_without_credentials_stops_before_any_claim() -> None:
    """resolve run · a model with no Workers AI credentials refuses the drain before it leases a packet."""
    api = ResolveApi([packet(0, [0, 1])])
    without_credentials = LlmSettings.model_validate({})

    with pytest.raises(LlmSetupError, match="CLOUDFLARE_AI_API_TOKEN") as refused:
        run_resolve(ResolveOptions(), ResolveEnv(machine=api.machine(), llm=without_credentials, model=MODEL))

    assert refused.value.exit_code == EXIT_MISSING_SETTINGS
    assert api.bodies["claim"] == []


def _cloudflare(monkeypatch: pytest.MonkeyPatch, api: ResolveApi, answer: httpx.Response) -> list[str]:
    """Serve ``answer`` for every Workers AI call and record the path of every machine API request."""
    paths: list[str] = []
    serve = api.handler

    def recording(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return serve(request)

    api.handler = recording  # type: ignore[method-assign]
    api.install(monkeypatch, lambda _request: answer)
    monkeypatch.setattr("time.sleep", lambda _seconds: None)
    return paths


def _drain_with_model(api: ResolveApi, model: str = MODEL) -> DrainReport:
    env = ResolveEnv(machine=api.machine(), llm=settings(), model=model)
    return run_resolve(ResolveOptions(max_tasks=2, max_batches=1), env)


def test_a_drain_passes_the_old_neuron_allotment_and_reports_neurons_used(monkeypatch: pytest.MonkeyPatch) -> None:
    """resolve run · two verdicts of 4,000 neurons are past the old 1,000-neuron run; both post and are counted."""
    api = ResolveApi([packet(0, [0, 1]), packet(1, [0, 1])])
    paths = _cloudflare(monkeypatch, api, success(reply(1), {"neurons": 4000.0}))

    report = _drain_with_model(api)

    assert (report.completed, report.llm_calls, report.neurons_used) == (2, 2, 8000.0)
    assert not [path for path in paths if "/budgets" in path]


def test_a_quota_error_stops_with_llm_quota_releases_the_rest_and_calls_no_budget_route(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """resolve run · Workers AI says the day is spent: no verdict is posted and no ledger is told."""
    api = ResolveApi([packet(0, [0, 1]), packet(1, [0, 1])])
    paths = _cloudflare(monkeypatch, api, failure(429, 4006, "you have used up your daily free allocation"))

    report = _drain_with_model(api)

    assert (report.stop_reason, report.completed, report.neurons_used) == ("llm_quota", 0, 0.0)
    assert api.bodies["complete"] == []
    assert not [path for path in paths if "/budgets" in path]


def test_a_model_without_a_neuron_price_drains(monkeypatch: pytest.MonkeyPatch) -> None:
    """resolve run · a model with no price row runs; tokens without reported neurons count 0."""
    api = ResolveApi([packet(0, [0, 1])])
    usage = {"prompt_tokens": 100, "completion_tokens": 20}
    _cloudflare(monkeypatch, api, success(reply(1), usage))

    report = _drain_with_model(api, "@cf/acme/mystery")

    assert (report.completed, report.neurons_used) == (1, 0.0)
