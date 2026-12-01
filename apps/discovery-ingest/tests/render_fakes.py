"""Fakes for the render worker tests: a scripted machine API, a scripted browser and a robots-only fetcher."""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from discovery_ingest.browser.errors import BrowserError
from discovery_ingest.browser.port import RenderedPage, ScreenshotImage
from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.worker.fetcher import PoliteUrlFetcher
from pydantic import SecretStr

from run_stub import run_response

API_BASE = "https://redtape.test"
CATALOGUE_ID = uuid.UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")
STALE_INPUT_KEY = "rr:2026-W47"
"""The week key the stale listing names; a refresh fetch is enqueued under it."""
_REAL_HTTPX_CLIENT = httpx.Client


def task_json(
    task_id: uuid.UUID, url: str = "https://portal.example/service/1", kind: str = "render_page"
) -> dict[str, object]:
    """Return a claimed task as the claim route serves it."""
    return {
        "id": str(task_id),
        "catalogue_service_id": str(CATALOGUE_ID),
        "kind": kind,
        "target_url": url,
        "status": "claimed",
        "priority": 100,
        "lease_expires_at": datetime.now(UTC).isoformat(),
    }


def artifact_json() -> dict[str, object]:
    """Return the metadata the upload route answers with."""
    now = datetime.now(UTC).isoformat()
    return {
        "id": str(uuid.uuid4()),
        "catalogue_service_id": str(CATALOGUE_ID),
        "discovery_task_id": None,
        "kind": "html_snapshot",
        "storage_key": "k",
        "sha256": "abc",
        "content_type": "text/html",
        "byte_size": 5,
        "source_url": "https://portal.example/service/1",
        "final_url": None,
        "fetched_at": now,
        "created_at": now,
    }


class FakeApi:
    """A machine API that serves batches of tasks and records every call as ``(name, task_id, body)``."""

    def __init__(self, batches: list[list[dict[str, object]]], *, ledger_remaining: float | None = 480.0) -> None:
        self.batches = batches
        self.ledger_remaining = ledger_remaining
        self.ledger_exhausted = False
        self.upload_status = 201
        self.upload_detail = ""
        self.upload_script: list[int] = []
        self.missing_screenshots: list[dict[str, object]] = [missing_row()]
        self.missing_status = 200
        self.gap_queries: list[dict[str, str]] = []
        self.stale_rows: list[dict[str, object]] = []
        self.stale_status = 200
        self.stale_queries: list[dict[str, str]] = []
        self.storage_enabled = True
        self.status_http = 200
        self.enqueue_status = 200
        self.pages: dict[str, httpx.Response] = {}
        self.cloudflare: Callable[[httpx.Request], httpx.Response] | None = None
        self.finishes: list[dict[str, object]] = []
        self.calls: list[tuple[str, str, Any]] = []
        self.uploads: list[httpx.Request] = []
        self.stored: list[dict[str, object]] = []
        self.enqueued: set[tuple[str, str, str | None]] = set()
        self.fetch_answer: dict[str, object] | None = {"render_due": True, "render_input_key": None}

    def named(self, name: str) -> list[tuple[str, Any]]:
        """Return ``(task_id, body)`` of every recorded call of kind ``name``."""
        return [(task, body) for call, task, body in self.calls if call == name]

    def handler(self, request: httpx.Request) -> httpx.Response:
        """Answer one request: the machine API, Cloudflare, or a target page."""
        if request.url.host == "api.cloudflare.com" and self.cloudflare is not None:
            return self.cloudflare(request)
        if request.url.host != "redtape.test":
            return self.pages.get(str(request.url), httpx.Response(404))
        if (stub := run_response(request, self.finishes)) is not None:
            return stub
        path = request.url.path
        if (match := re.search(r"/tasks/([0-9a-f-]{36})/(\w+)$", path)) is not None:
            return self._task_route(request, match.group(1), match.group(2))
        if "/budgets" in path:
            return self._budget_route(request)
        if path.endswith("/tasks/claim"):
            return httpx.Response(200, json={"items": self.batches.pop(0) if self.batches else []})
        if path.endswith("/artifacts/status"):
            status = {"storage_enabled": self.storage_enabled, "bytes_used": 0, "bytes_cap": 100}
            return httpx.Response(self.status_http, json=status)
        if path.endswith("/machine/tasks") and request.method == "POST":
            return self._enqueue(request)
        if path.endswith("/artifacts/missing-screenshot"):
            return self._missing_route(request)
        if path.endswith("/catalogue/stale-fetches"):
            return self._stale_route(request)
        return httpx.Response(500, text="no stub")

    def _missing_route(self, request: httpx.Request) -> httpx.Response:
        params = dict(request.url.params)
        self.gap_queries.append(params)
        if self.missing_status >= 400:
            return httpx.Response(self.missing_status, text="refused")
        catalogue = params.get("catalogue_service_id")
        rows = [row for row in self.missing_screenshots if catalogue in (None, row["catalogue_service_id"])]
        start = int(params.get("offset", "0"))
        return httpx.Response(200, json={"items": rows[start : start + int(params.get("limit", "50"))]})

    def _stale_route(self, request: httpx.Request) -> httpx.Response:
        params = dict(request.url.params)
        self.stale_queries.append(params)
        if self.stale_status >= 400:
            return httpx.Response(self.stale_status, text="refused")
        rows = self.stale_rows[: int(params.get("limit", "10"))]
        return httpx.Response(200, json={"input_key": STALE_INPUT_KEY, "items": rows})

    def _enqueue(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(("enqueue", "", json.loads(request.content)))
        if self.enqueue_status >= 400:
            return httpx.Response(self.enqueue_status, text="enqueue refused")
        body = self.calls[-1][2]
        key = (body["kind"], body["target_url"], body.get("input_key"))
        created = key not in self.enqueued
        self.enqueued.add(key)
        return httpx.Response(self.enqueue_status, json={"id": str(uuid.uuid4()), "created": created})

    def _task_route(self, request: httpx.Request, task_id: str, action: str) -> httpx.Response:
        body = json.loads(request.content) if request.content and action != "artifacts" else None
        self.calls.append((action, task_id, body))
        if action == "artifacts":
            self.uploads.append(request)
            status = self.upload_script.pop(0) if self.upload_script else self.upload_status
            if status >= 400:
                return httpx.Response(status, text=self.upload_detail)
            self.stored.append(artifact_json())
            return httpx.Response(status, json=self.stored[-1])
        if action == "fetches":
            answer = {"id": task_id, "discovery_task_id": task_id, "task_status": "claimed"}
            return httpx.Response(201, json={**answer, **(self.fetch_answer or {})})
        return httpx.Response(200, json={"id": task_id, "status": "x", "last_error": "x"})

    def _budget_route(self, request: httpx.Request) -> httpx.Response:
        if self.ledger_remaining is None:
            return httpx.Response(503, text="ledger down")
        path = request.url.path
        body = json.loads(request.content) if request.content else {}
        self.calls.append((path.rsplit("/", 1)[-1] if "/budgets/" in path else "budgets", "", body))
        if path.endswith("/budgets"):
            return httpx.Response(200, json={"items": [self._row()]})
        if path.endswith("/reserve"):
            return self._reserve(float(body["amount"]))
        if path.endswith("/adjust"):
            self.ledger_remaining -= float(body["delta"])
        if path.endswith("/exhaust"):
            self.ledger_exhausted = True
        return httpx.Response(200, json=self._row())

    def _reserve(self, amount: float) -> httpx.Response:
        assert self.ledger_remaining is not None
        if self.ledger_exhausted or self.ledger_remaining < amount:
            return httpx.Response(409, json={"granted": False, "remaining": self.ledger_remaining})
        self.ledger_remaining -= amount
        return httpx.Response(200, json={"granted": True, "remaining": self.ledger_remaining})

    def _row(self) -> dict[str, object]:
        remaining = self.ledger_remaining or 0.0
        return {
            "resource": "browser_seconds",
            "period": "2026-10-27",
            "cap": 480,
            "used": 480 - remaining,
            "remaining": remaining,
            "exhausted": self.ledger_exhausted,
        }

    def client(self, monkeypatch: pytest.MonkeyPatch) -> DiscoveryIngestClient:
        """Return a machine client whose every HTTP call lands in :meth:`handler`."""

        def factory(**kwargs: Any) -> httpx.Client:
            kwargs["transport"] = httpx.MockTransport(self.handler)
            return _REAL_HTTPX_CLIENT(**kwargs)

        monkeypatch.setattr("discovery_ingest.client.http_client.httpx.Client", factory)
        return DiscoveryIngestClient(API_BASE, SecretStr("test-machine-key"))


def missing_row(
    url: str = "https://portal.example/service/1", catalogue: uuid.UUID = CATALOGUE_ID
) -> dict[str, object]:
    """Return a rendered page's newest snapshot as the missing-screenshot route answers it."""
    row = artifact_json()
    row.update(catalogue_service_id=str(catalogue), source_url=url)
    return row


def robots_fetcher(robots: str | None = None, *, robots_status: int = 404) -> PoliteUrlFetcher:
    """Return a fetcher whose only reachable URL is ``robots.txt`` (``robots_status`` unless ``robots`` has rules)."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=robots) if robots is not None else httpx.Response(robots_status)
        return httpx.Response(500, text="the render worker must not fetch pages itself")

    http = _REAL_HTTPX_CLIENT(transport=httpx.MockTransport(handler))
    return PoliteUrlFetcher(min_interval_per_host_s=0, http_client=http)


class FakeBrowser:
    """A scripted browser: each ``render`` and ``screenshot`` returns the next outcome or raises the next error."""

    def __init__(
        self, *outcomes: RenderedPage | BrowserError, shots: Sequence[ScreenshotImage | BrowserError] = ()
    ) -> None:
        self.outcomes = list(outcomes)
        self.shots = list(shots)
        self.calls: list[str] = []
        self.shot_calls: list[str] = []
        self.shot_consent: list[bool] = []

    def render(self, url: str) -> RenderedPage:
        """Return or raise the next scripted outcome."""
        self.calls.append(url)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BrowserError):
            raise outcome
        return outcome

    def screenshot(self, url: str, *, consent_click: bool = True) -> ScreenshotImage:
        """Return or raise the next scripted fused outcome, recording the url and the consent flag."""
        self.shot_calls.append(url)
        self.shot_consent.append(consent_click)
        outcome = self.shots.pop(0)
        if isinstance(outcome, BrowserError):
            raise outcome
        return outcome


def page(html: str = "<html><body>rendered</body></html>", *, ms: int = 2000, status: int | None = 200) -> RenderedPage:
    """Return a rendered page costing ``ms`` browser milliseconds."""
    return RenderedPage(html, ms, status, "https://portal.example/final")


def stale_row(url: str = "https://portal.example/service/1", catalogue: uuid.UUID = CATALOGUE_ID) -> dict[str, object]:
    """Return a stale catalogue page as the stale-fetch listing answers it."""
    return {"catalogue_service_id": str(catalogue), "target_url": url, "last_fetched_at": "2026-10-01T00:00:00+00:00"}
