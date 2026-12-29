"""translate drain · an azure-translator run reports the characters the service billed and calls no budget route; a
403001 stops it cleanly."""

from __future__ import annotations

import pytest
from discovery_ingest.operations.translate_drain import TranslateOptions, run_translate
from discovery_ingest.schemas import DrainReport
from discovery_ingest.translation.settings import TranslationSettings

from azure_transport import failure as azure_failure
from azure_transport import faithful_answer
from translate_fakes import Handler, TranslateApi, task, task_id

BILLED = 1000.0
"""What the service reports for the call, deliberately not the characters that were sent."""


@pytest.fixture(autouse=True)
def _azure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AZURE_TRANSLATOR_KEY", "azure-key-SECRET-0123456789")
    monkeypatch.setenv("AZURE_TRANSLATOR_REGION", "westeurope")
    monkeypatch.setattr("discovery_ingest.operations.translate_drain.TRANSLATE_MIN_INTERVAL_SECONDS", 0.0)


def _api() -> TranslateApi:
    return TranslateApi([task(number, "tr") for number in range(4)])


def _run(monkeypatch: pytest.MonkeyPatch, api: TranslateApi, azure: Handler, *, max_batches: int = 5) -> DrainReport:
    api.install(monkeypatch, azure=azure)
    settings = TranslationSettings.model_validate({"TRANSLATION_ENGINE": "azure-translator"})
    return run_translate(TranslateOptions(max_batches=max_batches), settings, api.client())


def test_an_azure_translator_run_reports_the_billed_characters(monkeypatch: pytest.MonkeyPatch) -> None:
    """Drain · an azure-translator run reports characters_used as billed, and no other unit."""
    api = _api()

    report = _run(monkeypatch, api, lambda request: faithful_answer(request, metered=BILLED))

    assert (report.stop_reason, report.succeeded, report.completed) == ("queue_empty", True, 4)
    assert report.characters_used == BILLED
    assert (report.neurons_used, report.tokens_used) == (0.0, 0)


def test_a_403001_releases_the_batch_and_fails_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Drain · a 403001 stops with llm_quota, releases the batch and leaves attempt_count unchanged."""
    api = _api()

    report = _run(
        monkeypatch,
        api,
        lambda _request: azure_failure(403, "403001", "the free quota is used up"),
        max_batches=1,
    )

    assert (report.stop_reason, report.succeeded, report.released, report.completed) == ("llm_quota", True, 4, 0)
    assert api.bodies["release"][0]["task_ids"] == [task_id(number) for number in range(4)]
    assert not api.bodies["fail"]
    assert report.characters_used == 0
