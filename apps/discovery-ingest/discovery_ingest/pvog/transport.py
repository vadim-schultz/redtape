"""PVOG transport: spaced GETs of JSON objects, with retries of transient transport errors."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx
from pydantic import JsonValue

from discovery_ingest.json_types import JsonObject
from discovery_ingest.pvog.errors import PvogClientError

ATTEMPTS = 3
"""Sends per request: the first send and two retries of a transport error."""
BACKOFF_SECONDS = 2.0
"""The wait before the first retry; each later retry waits twice as long as the one before."""
REQUEST_TIMEOUT_SECONDS = 60.0


@dataclass(frozen=True, slots=True)
class Pacing:
    """The pauses of one PVOG client.

    ``interval_seconds`` is the pause before every request but the client's first one. ``sleep`` takes the pause;
    ``None`` means :func:`time.sleep`, looked up at each call.
    """

    interval_seconds: float = 1.0
    sleep: Callable[[float], None] | None = None

    def wait(self, seconds: float) -> None:
        """Pause for ``seconds``."""
        (self.sleep or time.sleep)(seconds)


class PvogTransport:
    """GET JSON objects from PVOG for one client: space the requests and retry the transport errors."""

    def __init__(self, *, http_client: httpx.Client | None, pacing: Pacing) -> None:
        """Keep the optional HTTP client, the pacing, and the count of requests sent so far."""
        self._http_client = http_client
        self._pacing = pacing
        self._requests_sent = 0

    def get_json(self, url: str) -> JsonObject:
        """Return the JSON object at ``url``; raise :class:`PvogClientError` when the request or its body fails."""
        self._space_request()
        return _json_object(self._send_with_retries(url))

    def _space_request(self) -> None:
        """Pause before a request, except the client's first one."""
        if self._requests_sent > 0 and self._pacing.interval_seconds > 0:
            self._pacing.wait(self._pacing.interval_seconds)
        self._requests_sent += 1

    def _send_with_retries(self, url: str) -> httpx.Response:
        """Send ``url``, retrying a transport error after a doubling backoff, and fail after the last attempt."""
        attempt = 1
        while True:
            try:
                return self._get(url)
            except httpx.TransportError as err:
                if attempt >= ATTEMPTS:
                    raise PvogClientError(f"PVOG Suchdienst request failed: {type(err).__name__}: {err}") from err
                self._pacing.wait(BACKOFF_SECONDS * 2 ** (attempt - 1))
                attempt += 1

    def _get(self, url: str) -> httpx.Response:
        """Send one GET, through the injected client when there is one."""
        if self._http_client is not None:
            return self._http_client.get(url)
        with httpx.Client(trust_env=True, timeout=REQUEST_TIMEOUT_SECONDS) as client:
            return client.get(url)


def _json_object(response: httpx.Response) -> JsonObject:
    """Return the body of ``response`` as a JSON object, or raise :class:`PvogClientError` naming the failure."""
    try:
        response.raise_for_status()
        payload: JsonValue = response.json()
    except httpx.HTTPStatusError as err:
        raise PvogClientError(f"PVOG Suchdienst HTTP {err.response.status_code}") from err
    except ValueError as err:
        raise PvogClientError("PVOG Suchdienst returned invalid JSON") from err
    if not isinstance(payload, dict):
        raise PvogClientError("expected JSON object from PVOG Suchdienst")
    return payload
