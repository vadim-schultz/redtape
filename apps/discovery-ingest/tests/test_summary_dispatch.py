"""summary dispatch: the batch claims summary tasks, summarises each one, and posts the guarded text or the blocked outcome."""

from __future__ import annotations

import json
import uuid
from collections.abc import Sequence
from typing import Any

import httpx
from discovery_ingest.budget import BudgetGuard
from discovery_ingest.extract.llm.errors import LlmRequestError
from discovery_ingest.extract.llm.meter import open_neuron_meter
from discovery_ingest.resolution.adjudicate import ModelAdjudicator
from discovery_ingest.resolution.machine import ResolutionMachine
from discovery_ingest.resolution.run import MeteredModel
from discovery_ingest.worker.resolve_batch import ResolveContext, run_resolve_batch
from discovery_ingest.worker.tally import Tally
from pydantic import SecretStr

from ledger_fakes import FakeLedger
from resolve_fakes import API_BASE, API_KEY, MODEL, ScriptedModel

TASK_ID = uuid.UUID(int=9001)
DOCUMENT_ID = uuid.UUID(int=5001)
INPUT_HASH = "ab" * 32
EXCERPTS = [
    "Der Antrag auf einen Reisepass kostet 45 Euro und wird beim Bürgeramt gestellt.",
    "Die Gebühr wird bei der Antragstellung in bar oder per Karte bezahlt.",
]
GROUNDED = "Der Antrag auf einen Reisepass kostet 45 Euro und wird beim Bürgeramt gestellt."
INVENTED = "Der Antrag auf einen Reisepass kostet 90 Euro und wird beim Bürgeramt gestellt."


def summary_task(task_id: uuid.UUID = TASK_ID) -> dict[str, Any]:
    """A leased summary task whose capped excerpts are :data:`EXCERPTS`."""
    return {
        "task_id": str(task_id),
        "document_id": str(DOCUMENT_ID),
        "input_hash": INPUT_HASH,
        "lease_expires_at": "2026-12-08T12:00:00Z",
        "excerpts": EXCERPTS,
    }


class SummaryApi:
    """The resolution routes behind one mock transport: summary claims and results, a verdict claim that leases nothing."""

    def __init__(self, tasks: Sequence[dict[str, Any]]) -> None:
        self.queue = list(tasks)
        self.ledger = FakeLedger(9000.0)
        self.bodies: dict[str, list[dict[str, Any]]] = {}

    def handler(self, request: httpx.Request) -> httpx.Response:
        """Serve the budget routes from the ledger and the resolution routes from this fake; keep each posted body."""
        if "/budgets" in request.url.path:
            return self.ledger(request)
        route = request.url.path.split("/resolution/", 1)[-1]
        body = json.loads(request.content) if request.content else {}
        self.bodies.setdefault(route, []).append(body)
        if route == "claim":
            return httpx.Response(200, json={"items": []})
        if route == "summary/claim":
            taken, self.queue = self.queue[: body["limit"]], self.queue[body["limit"] :]
            return httpx.Response(200, json={"items": taken})
        if route == "summary/complete":
            return httpx.Response(200, json={"items": [self._applied(item) for item in body["items"]]})
        return httpx.Response(404, json={"detail": f"no route {route}"})

    def machine(self) -> ResolutionMachine:
        """A resolution machine whose transport is this API."""
        return ResolutionMachine(API_BASE, SecretStr(API_KEY), transport=httpx.MockTransport(self.handler))

    @staticmethod
    def _applied(item: dict[str, Any]) -> dict[str, Any]:
        return {"task_id": item["task_id"], "outcome": "applied", "reason": None}


def _context(api: SummaryApi, llm: ScriptedModel, *, neuron_budget: float = 1000.0) -> ResolveContext:
    """A batch context whose summaries come from ``llm``, metered on the run budget as the resolve drain meters them."""
    machine = api.machine()
    meter = open_neuron_meter(neuron_budget, BudgetGuard(machine.budget))
    assert meter is not None
    return ResolveContext(
        api=machine.resolution,
        adjudicator=ModelAdjudicator(llm=llm, meter=meter, model=MODEL),
        max_tasks=20,
        summarizer=MeteredModel(llm=llm, meter=meter, model=MODEL),
    )


def test_batch_posts_a_guarded_summary_as_complete() -> None:
    """summary dispatch · a claimed summary task is summarised, and the guarded text is posted as complete; the call is metered."""
    api = SummaryApi([summary_task()])
    llm = ScriptedModel(json.dumps({"summary": GROUNDED}))

    tally = Tally()
    result = run_resolve_batch(_context(api, llm), tally)

    assert (result.size, result.stop) == (1, None)
    assert api.bodies["summary/claim"] == [{"limit": 20}]
    assert api.bodies["summary/complete"] == [
        {"items": [{"task_id": str(TASK_ID), "result": {"outcome": "summary", "text": GROUNDED}}]}
    ]
    assert (tally.completed, tally.failed) == (1, 0)
    assert api.ledger.writes_to("neurons") == ["reserve", "adjust"]


def test_batch_posts_a_blocked_outcome_as_failed_and_writes_no_summary() -> None:
    """summary dispatch · a summary the guard rejects is posted as blocked with a reason, counted failed, and no text is posted."""
    api = SummaryApi([summary_task()])
    llm = ScriptedModel(json.dumps({"summary": INVENTED}))

    tally = Tally()
    run_resolve_batch(_context(api, llm), tally)

    [body] = api.bodies["summary/complete"]
    [item] = body["items"]
    assert item["task_id"] == str(TASK_ID)
    assert item["result"]["outcome"] == "blocked"
    assert isinstance(item["result"]["reason"], str) and item["result"]["reason"]
    assert set(item["result"]) == {"outcome", "reason"}
    assert "90 Euro" not in json.dumps(body)
    assert (tally.completed, tally.failed) == (0, 1)


def test_spent_budget_stops_before_the_next_summary_claim() -> None:
    """summary dispatch · once the run's neurons are spent, the next batch stops before it claims another summary task."""
    api = SummaryApi([summary_task(), summary_task(uuid.UUID(int=9002))])
    ctx = _context(api, ScriptedModel(json.dumps({"summary": GROUNDED}), neurons=60.0), neuron_budget=50.0)
    tally = Tally()

    run_resolve_batch(ctx, tally)
    second = run_resolve_batch(ctx, tally)

    assert second.size == 0 and second.stop is not None and second.stop.reason == "llm_budget"
    assert len(api.bodies["summary/claim"]) == 1
    assert len(api.bodies["summary/complete"]) == 1


def test_failed_summary_call_posts_nothing_and_counts_failed() -> None:
    """summary dispatch · a summary call that fails posts no result, counts the task failed, and the batch goes on."""
    api = SummaryApi([summary_task()])
    llm = ScriptedModel(LlmRequestError("Cloudflare HTTP 503", retryable=True))

    tally = Tally()
    result = run_resolve_batch(_context(api, llm), tally)

    assert result.stop is None and result.size == 1
    assert api.bodies.get("summary/complete", []) == []
    assert (tally.completed, tally.failed) == (0, 1)
