"""The Workers AI HTTP transport shared by the model families: token, pacer, timeout and error mapping."""

from __future__ import annotations

import httpx

from discovery_ingest.browser.throttle import Throttle
from discovery_ingest.extract.llm.classify import error_for
from discovery_ingest.extract.llm.endpoints import Endpoint, endpoint_url
from discovery_ingest.extract.llm.errors import LlmRequestError
from discovery_ingest.extract.llm.payloads import Body
from discovery_ingest.extract.llm.start_pacer import StartPacer
from discovery_ingest.llm_settings import LlmSettings

DEFAULT_MIN_INTERVAL_SECONDS = 1.0


class CloudflareTransport:
    """POST one JSON body to a Workers AI endpoint under the pacer; a 4xx or 5xx answer becomes its :class:`LlmError`."""

    def __init__(
        self,
        settings: LlmSettings,
        *,
        http: httpx.Client | None = None,
        throttle: Throttle | StartPacer | None = None,
    ) -> None:
        """Wire the credentials (missing ones raise :class:`ValueError`), the timeout, the HTTP client and the pacer."""
        self._account_id, self._token = settings.ai_credentials()
        self._timeout = settings.llm_request_timeout_seconds
        self._http = http or httpx.Client(trust_env=True)
        self._throttle = throttle or StartPacer(DEFAULT_MIN_INTERVAL_SECONDS)

    def post(self, endpoint: Endpoint, body: Body, *, model: str = "") -> httpx.Response:
        """Return the 2xx response to ``body`` on ``endpoint`` (``model`` fills the run path), or raise its error."""
        response = self._send(endpoint_url(self._account_id, endpoint, model), body)
        if response.status_code >= 400:
            raise error_for(response, self.scrub)
        return response

    def scrub(self, text: str) -> str:
        """Return ``text`` with the bearer token and the account id replaced by placeholders."""
        return text.replace(self._token, "<redacted>").replace(self._account_id, "<redacted>")

    def _send(self, url: str, body: Body) -> httpx.Response:
        with self._throttle:
            try:
                return self._http.post(
                    url,
                    json=body,
                    headers={"Authorization": f"Bearer {self._token}"},
                    timeout=self._timeout,
                )
            except httpx.HTTPError as err:
                raise LlmRequestError(self.scrub(f"{type(err).__name__}: {err}"), retryable=True) from err
