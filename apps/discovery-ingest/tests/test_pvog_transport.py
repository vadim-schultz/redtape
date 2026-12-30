"""PVOG transport · transient retries with backoff, the spacing of page requests and the interval setting."""

from __future__ import annotations

import httpx
import pytest
from discovery_ingest.pvog.client import PvogClient
from discovery_ingest.pvog.errors import PvogClientError
from discovery_ingest.pvog.transport import Pacing

BASE = "https://pvog.fitko.net/suchdienst/api"
FEDERAL_ARS = "000000000000"
BOOTSTRAP_URL = f"{BASE}/v7/servicedescriptions/{FEDERAL_ARS}?personalMatters=Geburt&facades=true&size=100"
SEARCH_PAGE_0_URL = f"{BASE}/v7/servicedescriptions/{FEDERAL_ARS}?personalMatters=LEAF&facades=false&size=100&page=0"
SEARCH_PAGE_1_URL = f"{BASE}/v7/servicedescriptions/{FEDERAL_ARS}?personalMatters=LEAF&facades=false&size=100&page=1"
FACADES = {"facades": {"personalMatters": [{"code": "LEAF", "label": "Leaf"}]}}
PAGE_0 = {"serviceDescriptions": {"content": [{"id": "ROW-1", "title": "One"}], "last": False}}
PAGE_1 = {"serviceDescriptions": {"content": [{"id": "ROW-2", "title": "Two"}], "last": True}}
PAGES = {BOOTSTRAP_URL: FACADES, SEARCH_PAGE_0_URL: PAGE_0, SEARCH_PAGE_1_URL: PAGE_1}


def _json_transport(
    fail_first: int = 0, fail_with: type[httpx.TransportError] = httpx.ConnectTimeout
) -> tuple[httpx.MockTransport, list[str]]:
    """Return a transport that raises ``fail_with`` for the first ``fail_first`` sends, and the sent URLs."""
    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(str(request.url))
        if len(sent) <= fail_first:
            raise fail_with("timed out", request=request)
        return httpx.Response(200, json=PAGES[str(request.url)])

    return httpx.MockTransport(handler), sent


def test_pvog_client_retries_a_connect_timeout_and_returns_the_rows() -> None:
    """PvogClient · happy: a connect timeout on the first send is retried, the walk returns the rows, and the backoff is 2 seconds."""
    waits: list[float] = []
    transport, sent = _json_transport(fail_first=1)
    client = PvogClient(BASE, http_client=httpx.Client(transport=transport), pacing=Pacing(0.0, waits.append))

    rows = [record.raw["id"] for _code, record in client.iter_records(ars=FEDERAL_ARS)]

    assert rows == ["ROW-1", "ROW-2"]
    assert waits == [2.0]
    assert sent[0] == sent[1] == BOOTSTRAP_URL


def test_pvog_client_gives_up_after_three_transport_errors() -> None:
    """PvogClient · negative: three transport errors in a row raise PvogClientError naming ReadTimeout, after waits of 2 and 4 seconds."""
    waits: list[float] = []
    transport, sent = _json_transport(fail_first=10, fail_with=httpx.ReadTimeout)
    client = PvogClient(BASE, http_client=httpx.Client(transport=transport), pacing=Pacing(0.0, waits.append))

    with pytest.raises(PvogClientError, match="ReadTimeout"):
        client.fetch_personal_matter_vocabulary(ars=FEDERAL_ARS)

    assert len(sent) == 3
    assert waits == [2.0, 4.0]


def test_pvog_client_waits_the_interval_between_page_requests() -> None:
    """PvogClient · happy: a walk of three requests waits the interval before the second and third, not before the first."""
    waits: list[float] = []
    transport, sent = _json_transport()
    client = PvogClient(BASE, http_client=httpx.Client(transport=transport), pacing=Pacing(1.0, waits.append))

    rows = list(client.iter_records(ars=FEDERAL_ARS))

    assert len(rows) == 2
    assert sent == [BOOTSTRAP_URL, SEARCH_PAGE_0_URL, SEARCH_PAGE_1_URL]
    assert waits == [1.0, 1.0]
