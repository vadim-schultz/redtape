"""Fakes for the resolution worker tests: a resolution machine API with a budget ledger, and a scripted verdict model."""

from __future__ import annotations

import json
import uuid
from collections import defaultdict
from collections.abc import Callable, Sequence
from typing import Any

import httpx
import pytest
from discovery_ingest.budget import BudgetGuard
from discovery_ingest.extract.llm.client import LlmResult
from discovery_ingest.extract.llm.meter import open_neuron_meter
from discovery_ingest.resolution.adjudicate import ModelAdjudicator
from discovery_ingest.resolution.machine import ResolutionMachine
from discovery_ingest.resolution.prompt import ResolveRequest
from discovery_ingest.worker.resolve_batch import ResolveContext
from pydantic import SecretStr

from ledger_fakes import FakeLedger

MODEL = "@cf/qwen/qwen3-30b-a3b-fp8"
API_BASE = "https://redtape.test"
API_KEY = "test-machine-key"
_REAL_HTTPX_CLIENT = httpx.Client
CLOUDFLARE_HOST = "api.cloudflare.com"
Handler = Callable[[httpx.Request], httpx.Response]


def task_uuid(number: int) -> uuid.UUID:
    """The id of the leased task ``number``."""
    return uuid.UUID(int=7000 + number)


def candidate_uuid(number: int) -> uuid.UUID:
    """The id of the candidate of task ``number``."""
    return uuid.UUID(int=8000 + number)


def document_id(number: int) -> uuid.UUID:
    """The id of the document ``number``, which a packet may offer."""
    return uuid.UUID(int=5000 + number)


def packet(number: int, documents: Sequence[int], title: str | None = None) -> dict[str, Any]:
    """A leased packet for task ``number`` whose closed set is the documents ``documents`` (by number)."""
    return {
        "task_id": str(task_uuid(number)),
        "candidate_id": str(candidate_uuid(number)),
        "title": title or f"Antrag {number}",
        "lease_expires_at": "2026-12-08T12:00:00Z",
        "documents": [
            {
                "document_id": str(document_id(d)),
                "title_i18n": {"de": f"Dokument {d}"},
                "raw_score": 0.7,
                "confidence": 0.6,
            }
            for d in documents
        ],
    }


def reply(number: int) -> str:
    """The JSON reply that names document ``number``."""
    return json.dumps({"document_id": str(document_id(number))})


class ResolveApi:
    """The resolution machine routes and the neuron ledger behind one mock transport; each request body is kept per route."""

    def __init__(self, packets: Sequence[dict[str, Any]], *, ledger: FakeLedger | None = None) -> None:
        self.queue = list(packets)
        self.ledger = ledger or FakeLedger(9000.0)
        self.rejections: dict[str, str] = {}
        self.bodies: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def handler(self, request: httpx.Request) -> httpx.Response:
        """Serve the resolution routes; the budget routes go to the :class:`FakeLedger`; an unknown route is a 404."""
        if "/budgets" in request.url.path:
            return self.ledger(request)
        route = request.url.path.rsplit("/", 1)[-1]
        body = json.loads(request.content) if request.content else {}
        self.bodies[route].append(body)
        answer = getattr(self, f"_{route}", None)
        if answer is None:
            return httpx.Response(404, json={"detail": f"no route {route}"})
        return answer(body)

    def machine(self) -> ResolutionMachine:
        """A resolution machine whose transport is this API."""
        return ResolutionMachine(API_BASE, SecretStr(API_KEY), transport=httpx.MockTransport(self.handler))

    def install(self, monkeypatch: pytest.MonkeyPatch, cloudflare: Handler | None = None) -> None:
        """Route every ``httpx.Client`` the code under test builds: Workers AI calls to ``cloudflare``, the rest here."""

        def route(request: httpx.Request) -> httpx.Response:
            if cloudflare is not None and request.url.host == CLOUDFLARE_HOST:
                return cloudflare(request)
            return self.handler(request)

        def factory(**kwargs: Any) -> httpx.Client:
            kwargs["transport"] = httpx.MockTransport(route)
            return _REAL_HTTPX_CLIENT(**kwargs)

        monkeypatch.setattr("discovery_ingest.client.http_client.httpx.Client", factory)

    def _claim(self, body: dict[str, Any]) -> httpx.Response:
        taken, self.queue = self.queue[: body["limit"]], self.queue[body["limit"] :]
        return httpx.Response(200, json={"items": taken})

    def _complete(self, body: dict[str, Any]) -> httpx.Response:
        return httpx.Response(200, json={"items": [self._result(item["task_id"]) for item in body["items"]]})

    def _result(self, task_id: str) -> dict[str, Any]:
        if task_id in self.rejections:
            return {"task_id": task_id, "outcome": "rejected", "reason": self.rejections[task_id]}
        return {"task_id": task_id, "outcome": "applied", "reason": None}

    def _summary(self, _body: dict[str, Any]) -> httpx.Response:
        count = len(self.queue)
        return httpx.Response(200, json={"pending": count, "claimed": 0, "completed": 0, "failed": 0, "ready": count})


class ScriptedModel:
    """Answers each request with the next scripted reply text, or raises the scripted error; the last one repeats."""

    def __init__(self, *replies: str | Exception, neurons: float | None = 1.0) -> None:
        self.replies = list(replies)
        self.neurons = neurons
        self.requests: list[ResolveRequest] = []

    def answer(self, request: ResolveRequest) -> LlmResult:
        """Record the request, then raise the scripted error or return the scripted text as the model's answer."""
        self.requests.append(request)
        reply_text = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply_text, Exception):
            raise reply_text
        return LlmResult(reply_text, 100, 20, MODEL, self.neurons)


def batch_context(
    api: ResolveApi, llm: ScriptedModel, *, max_tasks: int = 20, neuron_budget: float = 1000.0
) -> ResolveContext:
    """A batch context whose verdicts come from ``llm`` under a neuron run budget of ``neuron_budget``."""
    machine = api.machine()
    meter = open_neuron_meter(neuron_budget, BudgetGuard(machine.budget))
    assert meter is not None
    return ResolveContext(
        api=machine.resolution,
        adjudicator=ModelAdjudicator(llm=llm, meter=meter, model=MODEL),
        max_tasks=max_tasks,
    )
