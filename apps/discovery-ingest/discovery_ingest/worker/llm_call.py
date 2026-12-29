"""The model call of llm_extract: call, count the usage, parse, with one repair attempt for unusable output."""

from __future__ import annotations

from discovery_ingest.extract.clean import CleanPage
from discovery_ingest.extract.llm.errors import (
    LlmAuthError,
    LlmError,
    LlmInvalidOutput,
    LlmQuotaExceeded,
    LlmRequestError,
)
from discovery_ingest.extract.llm.prices import actual_neurons
from discovery_ingest.extract.llm.prompt import build_messages
from discovery_ingest.extract.llm.schema import PageExtraction, build_json_schema
from discovery_ingest.usage import UsageCounter
from discovery_ingest.worker.browser_steps import Job, Settled
from discovery_ingest.worker.llm_answer import REPAIR_HINT, Invalid, Messages, parse_answer
from discovery_ingest.worker.llm_runtime import LlmResources
from discovery_ingest.worker.settle import fail_permanently, fail_with
from discovery_ingest.worker.stop import StopDrain


class ModelCaller:
    """Ask the model about a cleaned page and count every call; every provider limit becomes a :class:`StopDrain`."""

    def __init__(self, resources: LlmResources, usage: UsageCounter) -> None:
        """Keep the model resources and the counter every call adds to."""
        self._resources = resources
        self._usage = usage
        self._schema = build_json_schema(resources.taxonomy)

    def extract(self, job: Job, cleaned: CleanPage) -> PageExtraction:
        """Return the model's extraction; settle the task as failed after a second unusable answer."""
        messages = build_messages(cleaned, self._resources.taxonomy)
        first = self._attempt(job, messages)
        if not isinstance(first, Invalid):
            return first
        second = self._attempt(job, [*messages, REPAIR_HINT])
        if not isinstance(second, Invalid):
            return second
        error = f"model {self._resources.model} returned unusable output twice: {second.reason}"
        raise Settled(fail_permanently(job.client, job.task.id, error))

    def _attempt(self, job: Job, messages: Messages) -> PageExtraction | Invalid:
        self._usage.count_call()
        try:
            result = self._resources.client.extract(messages, self._schema, max_tokens=self._resources.max_tokens)
        except LlmError as err:
            return self._refused(job, err)
        self._usage.count_neurons(actual_neurons(result))
        return parse_answer(result)

    def _refused(self, job: Job, err: LlmError) -> Invalid:
        """Map a failed call: unusable output may be repaired, a limit stops the drain, a request error fails the task."""
        match err:
            case LlmInvalidOutput():
                return Invalid(str(err))
            case LlmQuotaExceeded():
                raise StopDrain("llm_quota", str(err)) from err
            case LlmAuthError():
                raise StopDrain("error", f"Cloudflare rejected the Workers AI credentials: {err}") from err
            case LlmRequestError():
                raise Settled(fail_with(job.client, job.task.id, str(err), retryable=err.retryable)) from err
            case _:
                raise err
