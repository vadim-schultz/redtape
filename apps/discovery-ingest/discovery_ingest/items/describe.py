"""The description run: read the due items, describe each from its excerpts, guard the text and post it (D3a, step 4)."""

from __future__ import annotations

from typing import Final, Protocol

from discovery_ingest.client.errors import DiscoveryMachineApiError
from discovery_ingest.client.items_api import ItemsAPI
from discovery_ingest.extract.llm.errors import LlmAuthError, LlmInvalidOutput, LlmQuotaExceeded, LlmRequestError
from discovery_ingest.items.describe_prompt import describe_prompts, parse_description
from discovery_ingest.items.models import DescribeReport, DescriptionDueRead, DescriptionPut
from discovery_ingest.resolution.summary_guard import guard_summary

PAGE_SIZE: Final = 50
"""Due items per ``GET /items/descriptions/due`` page."""
_AUTH_STATUSES: Final = frozenset({401, 403})
"""Statuses that refuse the machine key itself; the run stops on them, as on a quota error."""


class DescribeModel(Protocol):
    """A chat model that answers one system prompt and one user prompt with text."""

    def answer(self, system: str, user: str) -> str:
        """Return the answer text."""
        ...


class DescribeStopped(Exception):
    """The run stopped on a quota or an auth error; ``report`` holds what the run did before it stopped."""

    def __init__(self, report: DescribeReport, reason: str) -> None:
        """Keep the report and the reason."""
        super().__init__(reason)
        self.report = report
        self.reason = reason


class Describer:
    """Describe the due items of the registry, one item at a time, with one model and one model name."""

    def __init__(self, api: ItemsAPI, model: DescribeModel, *, model_name: str) -> None:
        """Bind the run to the API, the model and the name that the API stores with each description."""
        self._api = api
        self._model = model
        self._model_name = model_name

    def run(self) -> DescribeReport:
        """Describe every due item and return the counts; raise :class:`DescribeStopped` on quota or auth."""
        report = DescribeReport()
        try:
            self._each_page(report)
        except (LlmQuotaExceeded, LlmAuthError, DiscoveryMachineApiError) as err:
            raise DescribeStopped(report, str(err)) from err
        return report

    def _each_page(self, report: DescribeReport) -> None:
        """Fetch the pages in order and describe each due item of every page."""
        cursor: str | None = None
        while True:
            page = self._api.due_descriptions(cursor=cursor, limit=PAGE_SIZE)
            for due in page.items:
                self._describe(due, report)
            if page.next_cursor is None:
                return
            if page.next_cursor == cursor:
                raise DescribeStopped(report, "the due list did not advance past its cursor")
            cursor = page.next_cursor

    def _describe(self, due: DescriptionDueRead, report: DescribeReport) -> None:
        """Ask the model for ``due``, guard the answer and post it; a model error fails this item only."""
        try:
            reply = self._model.answer(*describe_prompts(due.name, due.excerpts))
        except (LlmInvalidOutput, LlmRequestError):
            report.bump("failed")
            return
        text = _guarded(reply, due)
        if text is None:
            report.bump("rejected")
            return
        self._post(due, text, report)

    def _post(self, due: DescriptionDueRead, text: str, report: DescribeReport) -> None:
        """Put the guarded text of ``due`` and count the API's answer; a failed put fails this item only."""
        body = DescriptionPut(description=text, input_hash=due.input_hash, model=self._model_name)
        try:
            response = self._api.put_description(due.document_id, body)
        except DiscoveryMachineApiError as err:
            _put_failed(err, report)
            return
        report.bump(response.status)


def _put_failed(err: DiscoveryMachineApiError, report: DescribeReport) -> None:
    """Count a failed put as one failed item; an auth error refuses the machine key, so it is raised to stop the run."""
    if err.status_code in _AUTH_STATUSES:
        raise err
    report.bump("failed")


def _guarded(reply: str, due: DescriptionDueRead) -> str | None:
    """Return the description in ``reply`` when it passes the guard against the name and the excerpts, else ``None``."""
    description = parse_description(reply)
    if description is None:
        return None
    return guard_summary(description, [due.name, *due.excerpts])
