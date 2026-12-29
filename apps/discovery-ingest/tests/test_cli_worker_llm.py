"""worker drain with llm_extract: the safety checks before claiming and the report fields (chapter E6, C)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from discovery_ingest.budget import BudgetGuard
from discovery_ingest.cli import main
from discovery_ingest.extract.llm.prices import cost
from discovery_ingest.schemas import WORKER_DEFAULT_TASK_KINDS
from discovery_ingest.worker.handler_table import handler_table
from discovery_ingest.worker.llm_drain import open_llm_drain
from discovery_ingest.worker.llm_extract import LlmExtractHandler, no_after_extract
from discovery_ingest.worker.policy import DrainPolicy

from cli_adapters import drain_options
from drain_deps_for import deps_for
from llm_transport import ACCOUNT_ID, TOKEN, failure, success
from llm_worker_fakes import MODEL, SERVICE, LlmApi, ScriptedLlm, llm_task, resources

DRAIN = ["worker", "drain", "--kinds", "llm_extract", "--neuron-budget", "800"]
USAGE = {"prompt_tokens": 1000, "completion_tokens": 200}


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DISCOVERY_API_URL", "https://redtape.test")
    monkeypatch.setenv("DISCOVERY_API_KEY", "test-machine-key")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", ACCOUNT_ID)
    monkeypatch.setenv("CLOUDFLARE_AI_API_TOKEN", TOKEN)
    monkeypatch.setenv("LLM_MODEL", MODEL)
    monkeypatch.setattr("time.sleep", lambda _seconds: None)


def _api(monkeypatch: pytest.MonkeyPatch, tasks: int = 1) -> LlmApi:
    api = LlmApi([llm_task(url=f"https://portal.example/service/{number}") for number in range(tasks)])
    api.client(monkeypatch)
    api.cloudflare = lambda request: success(SERVICE, USAGE)
    return api


def _nothing_was_claimed(api: LlmApi) -> bool:
    task_calls = {"complete", "fail", "release"}
    return bool(api.batches) and not task_calls & {name for name, _task, _body in api.calls}


def test_default_kinds_exclude_llm_extract_and_the_dispatch_table_contains_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """kinds · a plain drain never claims llm_extract; a drain of the kind has a handler for it."""
    api = LlmApi([])
    guard = BudgetGuard(api.client(monkeypatch).budget)
    policy = DrainPolicy(kinds=("llm_extract",), neuron_budget=800)
    drain = open_llm_drain(policy, guard, resources(ScriptedLlm(SERVICE)), no_after_extract)
    assert drain is not None

    table = handler_table(deps_for(None, None), (None, None, lambda task, artifact: None), drain)

    assert "llm_extract" not in WORKER_DEFAULT_TASK_KINDS
    assert isinstance(table["llm_extract"], LlmExtractHandler)
    assert "llm_extract" not in handler_table(deps_for(None, None), (None, None, lambda task, artifact: None), None)


def test_llm_drains_claim_small_batches_by_default_and_plain_drains_keep_fifty() -> None:
    """worker drain · --max-tasks defaults to 5 for llm_extract and 50 otherwise; an explicit value wins."""
    assert drain_options(DRAIN).policy().max_tasks == 5
    assert drain_options(["worker", "drain"]).policy().max_tasks == 50
    assert drain_options([*DRAIN, "--max-tasks", "2"]).policy().max_tasks == 2


def test_a_drain_without_the_ai_token_or_the_model_or_a_known_price_fails_before_claiming(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """worker drain · each missing setting exits 2 naming the variable (never a value) and claims nothing."""
    api = _api(monkeypatch)
    monkeypatch.delenv("CLOUDFLARE_AI_API_TOKEN")
    assert main(DRAIN) == 2
    token_err = capsys.readouterr().err
    monkeypatch.setenv("CLOUDFLARE_AI_API_TOKEN", TOKEN)
    monkeypatch.setenv("LLM_MODEL", "")
    assert main(DRAIN) == 2
    model_err = capsys.readouterr().err
    monkeypatch.setenv("LLM_MODEL", "@cf/acme/mystery-model")
    assert main(DRAIN) == 2
    price_err = capsys.readouterr().err

    assert "CLOUDFLARE_AI_API_TOKEN" in token_err and ACCOUNT_ID not in token_err
    assert "LLM_MODEL" in model_err and "mystery-model" in price_err
    assert _nothing_was_claimed(api)


def test_a_drain_without_a_neuron_budget_fails_before_claiming(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """worker drain · llm_extract with no --neuron-budget exits 2 and claims nothing."""
    api = _api(monkeypatch)

    assert main(["worker", "drain", "--kinds", "llm_extract"]) == 2

    assert "neuron_budget" in capsys.readouterr().err and _nothing_was_claimed(api)


@pytest.mark.parametrize("problem", ["ledger", "storage_off", "storage_error", "taxonomy"])
def test_a_drain_with_an_unreadable_ledger_taxonomy_or_missing_storage_fails_before_claiming(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], problem: str
) -> None:
    """worker drain · no readable ledger, no storage or no taxonomy exits 1 with a clear message, nothing claimed."""
    api = _api(monkeypatch)
    match problem:
        case "ledger":
            api.ledger_remaining = None
        case "storage_off":
            api.storage_enabled = False
        case "storage_error":
            api.status_http = 500
        case _:
            api.taxonomy_status = 404

    code = main(DRAIN)

    word = {"ledger": "ledger", "storage_off": "storage", "storage_error": "storage", "taxonomy": "taxonomy"}[problem]
    assert code == 1 and word in capsys.readouterr().err and _nothing_was_claimed(api)


def test_the_drain_report_includes_neurons_calls_released_and_the_llm_stop_reasons(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """worker drain · a page shows neurons_used and llm_calls; a spent day shows released and stop llm_quota."""
    api = _api(monkeypatch)
    assert main(DRAIN) == 0
    done = json.loads(capsys.readouterr().out)
    assert (done["completed"], done["llm_calls"], done["released"], done["stop_reason"]) == (1, 1, 0, "batch_limit")
    assert done["neurons_used"] == pytest.approx(cost(MODEL, 1000, 200), abs=0.1)
    assert api.edge_posts and api.finishes[0]["status"] == "succeeded"

    limited = _api(monkeypatch, tasks=3)
    limited.cloudflare = lambda request: failure(429, 4006, "you have used up your daily free allocation")
    assert main(DRAIN) == 0
    stopped = json.loads(capsys.readouterr().out)
    assert (stopped["stop_reason"], stopped["released"], stopped["succeeded"]) == ("llm_quota", 3, True)
    assert limited.ledger_exhausted and limited.finishes[0]["stop_reason"] == "llm_quota"


def test_a_rejected_ai_token_fails_the_run_and_the_command(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """worker drain · a 401 from Workers AI releases the batch, records a failed run, exits 1 and never prints the token."""
    api = _api(monkeypatch, tasks=2)
    api.cloudflare = lambda request: failure(401, 10000, "Authentication error")

    code = main(DRAIN)

    report = json.loads(capsys.readouterr().out)
    assert code == 1 and (report["succeeded"], report["stop_reason"], report["released"]) == (False, "error", 2)
    assert api.finishes[0]["status"] == "failed" and TOKEN not in json.dumps(report) + str(api.finishes)


def test_the_drain_neuron_budget_help_says_the_last_call_may_pass_the_budget(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """worker drain --help · the run stops once the budget is reached and the last call may pass it by its own cost."""
    assert main(["worker", "drain", "--help"]) == 0

    help_text = " ".join(capsys.readouterr().out.split())
    assert "stops once the budget is reached" in help_text and "may pass it by its own cost" in help_text
    assert "would pass" not in help_text


def _record_llm_http_clients(monkeypatch: pytest.MonkeyPatch) -> list[httpx.Client]:
    """Wrap the current (already mock-transported) httpx.Client factory to record every instance it builds."""
    created: list[httpx.Client] = []
    inner_factory = httpx.Client

    def recording_factory(**kwargs: object) -> httpx.Client:
        client = inner_factory(**kwargs)
        created.append(client)
        return client

    monkeypatch.setattr("discovery_ingest.operations.models.httpx.Client", recording_factory)
    return created


def test_a_drain_closes_the_llm_http_client_on_success_and_on_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """worker drain · every httpx.Client prepare_llm creates is closed, on the happy path and on a rejected token."""
    _api(monkeypatch)
    created = _record_llm_http_clients(monkeypatch)
    assert main(DRAIN) == 0
    assert created and all(client.is_closed for client in created)

    api2 = _api(monkeypatch, tasks=2)
    created = _record_llm_http_clients(monkeypatch)
    api2.cloudflare = lambda request: failure(401, 10000, "Authentication error")
    assert main(DRAIN) == 1
    assert created and all(client.is_closed for client in created)


def test_a_drain_closes_the_browser_client_when_llm_setup_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    """worker drain · a browser client opened before llm setup refuses is still closed."""
    api = _api(monkeypatch)
    api.storage_enabled = True
    monkeypatch.setenv("CLOUDFLARE_BROWSER_API_TOKEN", ACCOUNT_ID + "-browser-tok")
    monkeypatch.delenv("CLOUDFLARE_AI_API_TOKEN")

    created: list[object] = []
    from discovery_ingest.browser.client import CloudflareBrowserClient

    real_init = CloudflareBrowserClient.__init__

    def recording_init(self: CloudflareBrowserClient, *args: object, **kwargs: object) -> None:
        real_init(self, *args, **kwargs)
        created.append(self)

    monkeypatch.setattr(CloudflareBrowserClient, "__init__", recording_init)

    code = main(["worker", "drain", "--kinds", "render_page,llm_extract", "--neuron-budget", "800"])

    assert code == 2
    assert created and created[0]._http.is_closed  # type: ignore[attr-defined]


def test_a_model_without_a_neuron_price_drains(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """worker drain · a model with no price row runs; its call is counted and its unreported neurons count 0."""
    api = _api(monkeypatch)
    monkeypatch.setenv("LLM_MODEL", "@cf/acme/mystery-model")

    assert main(["worker", "drain", "--kinds", "llm_extract"]) == 0

    done = json.loads(capsys.readouterr().out)
    assert (done["completed"], done["llm_calls"], done["neurons_used"]) == (1, 1, 0.0)
    assert not [name for name, _task, _body in api.calls if name in {"budgets", "reserve", "adjust", "exhaust"}]
