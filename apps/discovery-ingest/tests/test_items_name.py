"""``items name``: the naming run reads the undecided keys, names them with the model and puts the items (D1, step 8)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

import httpx
import pytest
from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.extract.llm.errors import LlmInvalidOutput, LlmQuotaExceeded
from discovery_ingest.items.models import NamingReport, RegistryKeyRead
from discovery_ingest.items.naming import RunStopped, name_items
from pydantic import SecretStr

ITEMS_PATH = "/api/v1/discovery/machine/items"


def _key(code: str, serial: int) -> str:
    """Return a 14-digit service key whose action code sits at positions 8 to 11."""
    return f"99096049{code}{serial:03d}"


class FakeRegistry:
    """The machine items routes: one page of keys, and a PUT that echoes its counts."""

    def __init__(self, keys: Sequence[RegistryKeyRead], put_statuses: Sequence[int] = ()) -> None:
        self._keys = list(keys)
        self._put_statuses = list(put_statuses)
        self.puts: list[dict[str, Any]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        """Serve the keys page and record each PUT body."""
        if request.method == "GET" and request.url.path == f"{ITEMS_PATH}/keys":
            page = {"items": [key.model_dump() for key in self._keys], "next_cursor": None}
            return httpx.Response(200, json=page)
        if request.method == "PUT" and request.url.path == ITEMS_PATH:
            body = json.loads(request.content.decode())
            self.puts.append(body)
            status = self._put_statuses.pop(0) if self._put_statuses else 200
            if status != 200:
                return httpx.Response(status, text="refused")
            return httpx.Response(200, json=_put_answer(body))
        return httpx.Response(404, text=f"unexpected {request.method} {request.url.path}")


def _put_answer(body: dict[str, Any]) -> dict[str, Any]:
    """Return the ``PUT`` answer for ``body``: every item created, every key counted, no refusal."""
    return {
        "created": len(body["items"]),
        "existing": 0,
        "keys_assigned": sum(len(item["keys"]) for item in body["items"]),
        "keys_unnamed": len(body["unnamed_keys"]),
        "refused": [],
        "conflicts": [],
    }


class FakeModel:
    """A naming model that answers in order; an exception in the list is raised instead of answered."""

    def __init__(self, answers: Sequence[str | Exception]) -> None:
        self._answers = list(answers)
        self.calls = 0

    def answer(self, system: str, user: str) -> str:
        """Return the next scripted answer, or fail the test when the run asks for more than planned."""
        self.calls += 1
        if not self._answers:
            raise AssertionError("the naming model was called more often than the test planned")
        answer = self._answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def _client(registry: FakeRegistry) -> DiscoveryIngestClient:
    return DiscoveryIngestClient(
        "https://redtape.test", SecretStr("machine-key"), transport=httpx.MockTransport(registry.handler)
    )


def _title(key: str, title: str) -> RegistryKeyRead:
    return RegistryKeyRead(key=key, title=title)


def _run(registry: FakeRegistry, model: FakeModel, **options: Any) -> NamingReport:
    with _client(registry) as client:
        return name_items(client.items, model, **options)


def test_items_name_sends_items_and_unnamed_keys() -> None:
    """Happy path: same-named keys form one item, a null name goes to unnamed keys, and each kind has its own batch."""
    registry = FakeRegistry(
        [
            _title(_key("001", 1), "Personalausweis beantragen"),
            _title(_key("005", 2), "Personalausweis, Ausweis ausstellen"),
            _title(_key("001", 3), "Ein Dienst ohne Dokument"),
            _title(_key("014", 4), "Geburt anzeigen"),
            _title(_key("002", 5), "Dienst ohne Art"),
        ]
    )
    model = FakeModel(
        [
            json.dumps({"1": "Personalausweis", "2": "Personalausweis", "3": None}),
            json.dumps({"1": "Geburt melden"}),
        ]
    )

    report = _run(registry, model)

    assert [put["items"] for put in registry.puts] == [
        [{"name": "Personalausweis", "item_kind": "document", "keys": [_key("001", 1), _key("005", 2)]}],
        [{"name": "Geburt melden", "item_kind": "task", "keys": [_key("014", 4)]}],
    ]
    assert [put["unnamed_keys"] for put in registry.puts] == [[_key("001", 3)], []]
    assert report == NamingReport(
        keys_seen=5, keys_without_kind=1, keys_unnamed=1, names_refused=0, conflicts=0, items_sent=2, batches_failed=0
    )


def test_names_are_sent_in_batches_of_forty_per_kind() -> None:
    """Happy path: 41 document keys take two model calls, of 40 and 1 titles."""
    registry = FakeRegistry([_title(_key("001", serial), f"Dienst {serial}") for serial in range(1, 42)])
    model = FakeModel([json.dumps({str(n): None for n in range(1, 41)}), json.dumps({"1": None})])

    report = _run(registry, model)

    assert (model.calls, report.keys_unnamed, len(registry.puts)) == (2, 41, 2)


def test_items_name_sends_nothing_for_a_key_without_a_kind() -> None:
    """Negative path: keys whose action code names no kind get no model call, no item, and no unnamed key."""
    registry = FakeRegistry([_title(_key("002", 1), "Dienst eins"), _title(_key("777", 2), "Dienst zwei")])
    model = FakeModel([])

    report = _run(registry, model)

    assert (model.calls, registry.puts) == (0, [])
    assert (report.keys_seen, report.keys_without_kind, report.items_sent) == (2, 2, 0)


def test_a_refused_put_is_counted_and_the_run_goes_on() -> None:
    """Happy path: a server error on one batch's PUT counts that batch as failed, and the next batch still goes in."""
    registry = FakeRegistry(
        [_title(_key("001", 1), "Personalausweis beantragen"), _title(_key("014", 2), "Geburt anzeigen")],
        put_statuses=[500],
    )
    model = FakeModel([json.dumps({"1": "Personalausweis"}), json.dumps({"1": "Geburt melden"})])

    report = _run(registry, model)

    assert (report.batches_failed, report.items_sent, len(registry.puts)) == (1, 1, 2)


def test_an_auth_refusal_of_a_put_stops_the_run() -> None:
    """Negative path: a 403 on a PUT means the machine key is refused, so the run stops at once with its report."""
    registry = FakeRegistry(
        [_title(_key("001", 1), "Personalausweis beantragen"), _title(_key("014", 2), "Geburt anzeigen")],
        put_statuses=[403],
    )
    model = FakeModel([json.dumps({"1": "Personalausweis"}), json.dumps({"1": "Geburt melden"})])

    with pytest.raises(RunStopped) as stopped:
        _run(registry, model)

    assert (model.calls, len(registry.puts), stopped.value.report.batches_failed) == (1, 1, 0)


def test_items_name_skips_an_unreadable_batch_and_stops_on_quota() -> None:
    """Negative path: an unreadable answer is retried once and then skipped; a quota error stops the run."""
    registry = FakeRegistry(
        [
            _title(_key("001", 1), "Dienst eins"),
            _title(_key("014", 2), "Dienst zwei"),
        ]
    )
    model = FakeModel(["not json", "still not json", LlmQuotaExceeded("daily allocation used up")])

    with pytest.raises(RunStopped) as stopped:
        _run(registry, model)

    assert model.calls == 3
    assert registry.puts == []
    assert stopped.value.report.batches_failed == 1
    assert stopped.value.report.keys_seen == 2


def test_an_unreadable_answer_is_retried_once_and_then_read() -> None:
    """Happy path: one unreadable answer is retried, and the second answer names the keys."""
    registry = FakeRegistry([_title(_key("001", 1), "Personalausweis beantragen")])
    model = FakeModel([LlmInvalidOutput("no JSON"), json.dumps({"1": "Personalausweis"})])

    report = _run(registry, model)

    assert (model.calls, report.batches_failed, report.items_sent) == (2, 0, 1)
