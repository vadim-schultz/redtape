"""The verdict model as the resolution worker uses it: one Workers AI call at temperature 0, answered as JSON."""

from __future__ import annotations

from typing import Final, Protocol

import httpx

from discovery_ingest.extract.llm.classify import error_for
from discovery_ingest.extract.llm.client import LlmResult
from discovery_ingest.extract.llm.endpoints import endpoint_url
from discovery_ingest.extract.llm.envelope import read_result
from discovery_ingest.extract.llm.errors import LlmRequestError
from discovery_ingest.extract.llm.payloads import Body, run_body
from discovery_ingest.extract.llm.schema_prep import prepare_schema
from discovery_ingest.extract.llm.start_pacer import StartPacer
from discovery_ingest.llm_settings import LlmSettings
from discovery_ingest.resolution.prompt import ResolveRequest

PACING_SECONDS: Final = 0.2
"""The least spacing between the starts of two verdict calls of one drain."""


class VerdictModel(Protocol):
    """Answer one closed-set request; every failure raises an :class:`~discovery_ingest.extract.llm.errors.LlmError`."""

    def answer(self, request: ResolveRequest) -> LlmResult:
        """Return the model's answer to ``request``."""
        ...


class ResolveModelClient:
    """Call one Workers AI model for a verdict; the only resolution module that knows the token and the endpoint."""

    def __init__(
        self,
        settings: LlmSettings,
        *,
        model: str,
        http: httpx.Client | None = None,
        pacer: StartPacer | None = None,
    ) -> None:
        """Wire the credentials (missing ones raise :class:`ValueError`), the model, the timeout, the HTTP client and the pacer."""
        self._account_id, self._token = settings.ai_credentials()
        self._model = model
        self._timeout = settings.llm_request_timeout_seconds
        self._http = http or httpx.Client(trust_env=True)
        self._pacer = pacer or StartPacer(PACING_SECONDS)

    def answer(self, request: ResolveRequest) -> LlmResult:
        """Return the model's answer to ``request``, or raise the :class:`LlmError` that the response stands for."""
        response = self._post(_body(request))
        if response.status_code >= 400:
            raise error_for(response, self._scrub)
        return read_result(response, self._model)

    def _post(self, body: Body) -> httpx.Response:
        with self._pacer:
            try:
                return self._http.post(
                    endpoint_url(self._account_id, "run", self._model),
                    json=body,
                    headers={"Authorization": f"Bearer {self._token}"},
                    timeout=self._timeout,
                )
            except httpx.HTTPError as err:
                raise LlmRequestError(self._scrub(f"{type(err).__name__}: {err}"), retryable=True) from err

    def _scrub(self, text: str) -> str:
        return text.replace(self._token, "<redacted>").replace(self._account_id, "<redacted>")


def _body(request: ResolveRequest) -> Body:
    """Return the Workers AI body of ``request``: the shared run body with the verdict's temperature."""
    run = run_body(request.messages, prepare_schema(request.json_schema), request.max_tokens)
    return {**run, "temperature": request.temperature}
