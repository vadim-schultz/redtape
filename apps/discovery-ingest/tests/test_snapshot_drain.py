"""Snapshot drain: claim pages, fetch them, run the pipeline, translate the blocks, settle each task.

The unchanged page costs nothing, a skipped page is marked, a pruned page is released without an attempt, and a
quota stop releases the tasks nobody settled (snapshot drain, chapter 11).
"""

from __future__ import annotations

import pytest
from discovery_ingest.operations.snapshot_drain import SnapshotDeps, SnapshotOptions, run_snapshot_drain
from discovery_ingest.schemas import DrainReport
from discovery_ingest.snapshot_translation import prepare_page
from discovery_ingest.translation.engine import TranslationEngine
from discovery_ingest.translation.errors import QuotaExceeded, RateLimited, TransientError
from discovery_ingest.translation.units import UsageUnit

from snapshot_fakes import (
    ENGINE,
    EXPECTED_KINDS,
    VANISH,
    ScriptedPageEngine,
    SnapshotApi,
    artifact_id,
    page_html,
    page_url,
    sha,
    short_page,
    snapshot_task,
    task_id,
)
from translate_fakes import API_KEY, ScriptedEngine


def _drain(api: SnapshotApi, engine: TranslationEngine, *, max_tasks: int = 5, max_batches: int = 10) -> DrainReport:
    deps = SnapshotDeps(api.client(), engine)
    return run_snapshot_drain(deps, SnapshotOptions(max_tasks=max_tasks, max_batches=max_batches).policy())


def _stored_hash(number: int) -> str:
    """The cleaned-text hash the page of task ``number`` has, as it would be stored once translated."""
    return prepare_page(page_html(), page_url(number)).source_hash


def test_drain_an_unchanged_page_completes_with_zero_characters_and_no_engine_call() -> None:
    """Drain · an unchanged page completes with zero characters and no engine call."""
    api = SnapshotApi([snapshot_task(0, stored=_stored_hash(0))], {0: page_html()})
    engine = ScriptedPageEngine()

    report = _drain(api, engine)

    [item] = api.posted()
    assert (item["task_id"], item["outcome"], item["source_hash"]) == (task_id(0), "unchanged", _stored_hash(0))
    assert engine.batches == []
    assert (report.characters_used, report.unchanged, report.completed) == (0, 1, 1)


def test_drain_a_changed_page_translates_each_block_into_the_target_locale_and_completes_with_blocks() -> None:
    """Drain · a changed page translates each block into the target locale and completes with blocks."""
    api = SnapshotApi([snapshot_task(0, "en")], {0: page_html()})
    engine = ScriptedPageEngine()

    report = _drain(api, engine)

    [batch] = engine.batches
    assert (batch.source_locale, batch.target_locale) == ("de", "en")
    [item] = api.posted()
    assert (item["outcome"], item["engine"], item["model"], item["truncated"]) == ("translated", ENGINE, None, False)
    assert (item["artifact_sha256"], item["source_hash"]) == (sha(0), _stored_hash(0))
    assert [block["kind"] for block in item["blocks"]] == EXPECTED_KINDS
    assert item["blocks"][0] == {"kind": "h1", "text": "[en] Reisepass beantragen"}
    assert item["blocks"][7] == {"kind": "row", "cells": ["[en] Art", "[en] Preis"]}
    assert item["blocks"][9] == {"kind": "p", "text": "[en] Mehr unter Infos (https://www.example.de/info)."}
    assert (report.completed, report.llm_calls, report.untranslated_blocks) == (1, 1, 0)


def test_drain_reports_the_billed_characters_not_the_characters_sent() -> None:
    """Drain · the report carries the figure the provider billed."""
    api = SnapshotApi([snapshot_task(0)], {0: page_html()})
    engine = ScriptedPageEngine(billed=0.9)

    report = _drain(api, engine)

    assert engine.billed_total < engine.sent_total
    assert report.characters_used == round(engine.billed_total)


@pytest.mark.parametrize(("unit_name", "field"), [("neurons", "neurons_used"), ("subscription", "tokens_used")])
def test_drain_reports_the_usage_of_a_page_engine_under_its_own_unit(unit_name: UsageUnit, field: str) -> None:
    """Drain · a page engine billed in another unit translates, and the report counts that unit only."""
    api = SnapshotApi([snapshot_task(0)], {0: page_html()})

    report = _drain(api, ScriptedEngine(unit=unit_name, neurons=1000.0))

    used = {"neurons_used": report.neurons_used, "tokens_used": report.tokens_used}
    assert report.completed == 1 and used.pop(field) > 9_500 and set(used.values()) == {0}
    assert report.characters_used == 0


@pytest.mark.parametrize(("html", "reason"), [(short_page(), "too_short"), (page_html(lang="en"), "not_german")])
def test_drain_a_skipped_page_completes_with_its_skip_reason(html: str, reason: str) -> None:
    """Drain · a skipped page completes with its skip reason and no characters."""
    api = SnapshotApi([snapshot_task(0)], {0: html})
    engine = ScriptedPageEngine()

    report = _drain(api, engine)

    [item] = api.posted()
    assert (item["outcome"], item["skipped_reason"]) == ("skipped", reason)
    assert engine.batches == [] and (report.skipped, report.characters_used) == (1, 0)


def test_drain_a_stale_answer_is_tallied_and_neither_failed_nor_released() -> None:
    """Drain · a stale answer is tallied as stale; the server requeues the task, so the drain neither fails nor releases it."""
    api = SnapshotApi([snapshot_task(0)], {0: page_html()})
    api.outcomes[task_id(0)] = ("stale", None)

    report = _drain(api, ScriptedPageEngine())

    assert (report.completed, report.stale, report.failed, report.released) == (1, 1, 0, 0)
    assert api.bodies["fail"] == [] and api.bodies["release"] == []


def test_drain_claims_at_most_five_tasks_and_counts_every_skipped_one() -> None:
    """Drain · a batch claims five pages at most, and the drain goes on until the queue is empty."""
    api = SnapshotApi([snapshot_task(n) for n in range(7)], {n: short_page() for n in range(7)})

    report = _drain(api, ScriptedPageEngine())

    assert [body["limit"] for body in api.bodies["claim"]] == [5, 5, 5]
    assert (report.claimed, report.skipped, report.stop_reason) == (7, 7, "queue_empty")


def test_drain_a_404_for_a_pruned_snapshot_releases_the_task_with_snapshot_gone_and_no_attempt_used() -> None:
    """Drain · a 404 for a pruned snapshot releases the task with snapshot_gone and no attempt used."""
    api = SnapshotApi([snapshot_task(0)], {})
    engine = ScriptedPageEngine()

    report = _drain(api, engine, max_batches=1)

    assert api.fetched == [artifact_id(0)]
    assert api.bodies["release"] == [{"task_ids": [task_id(0)], "reason": "snapshot_gone"}]
    assert api.bodies["fail"] == [] and engine.batches == []
    assert (report.pruned, report.released, report.failed) == (1, 1, 0)


def test_drain_one_block_failing_validation_is_posted_as_untranslated_and_the_page_still_completes() -> None:
    """Drain · one block failing validation is posted with its German text and the page still completes."""
    german = f"{VANISH} Hinweis zum Antrag bei der Behörde."
    api = SnapshotApi([snapshot_task(0)], {0: page_html(extra=f"<p>{german}</p>")})

    report = _drain(api, ScriptedPageEngine())

    [item] = api.posted()
    assert item["outcome"] == "translated" and item["blocks"][0]["text"] == "[en] Reisepass beantragen"
    assert item["blocks"][-1] == {"kind": "p", "text": german, "untranslated": True}
    assert (report.completed, report.untranslated_blocks, report.failed) == (1, 1, 0)


def test_drain_only_the_block_that_kept_its_german_text_is_marked_untranslated() -> None:
    """Drain · the good blocks of a page are not marked untranslated; only the block that kept its German text is."""
    german = f"{VANISH} Hinweis zum Antrag bei der Behörde."
    api = SnapshotApi([snapshot_task(0)], {0: page_html(extra=f"<p>{german}</p>")})

    _drain(api, ScriptedPageEngine())

    [item] = api.posted()
    flags = [block.get("untranslated", False) for block in item["blocks"]]
    assert flags == [False] * len(EXPECTED_KINDS) + [True]


def test_drain_a_structural_mismatch_fails_the_task_with_its_reason_in_last_error() -> None:
    """Drain · a structural mismatch fails the task permanently with its reason in last_error."""
    api = SnapshotApi([snapshot_task(0)], {0: page_html()})

    report = _drain(api, ScriptedPageEngine(short=True))

    [failure] = api.bodies["fail"]
    assert (failure["task_id"], failure["retryable"]) == (task_id(0), False)
    assert failure["error"] == "the translation has 9 blocks, the source has 10"
    assert (report.failed, report.invalid, report.completed) == (1, 1, 0)


def test_a_403001_quota_stop_releases_open_tasks_and_calls_no_budget_route() -> None:
    """Drain · a 403001 stops with llm_quota, releases the batch's open tasks and asks no ledger route."""
    api = SnapshotApi([snapshot_task(n) for n in range(3)], {n: page_html() for n in range(3)})
    engine = ScriptedPageEngine(None, QuotaExceeded("403001: the free quota is used up"))

    report = _drain(api, engine)

    assert (report.stop_reason, report.succeeded, report.completed) == ("llm_quota", True, 1)
    assert api.bodies["release"][0]["task_ids"] == [task_id(1), task_id(2)]
    assert api.bodies["fail"] == []
    assert not any("/budgets" in path for path in api.paths)


def test_drain_a_transient_engine_error_fails_only_that_page_and_it_may_be_retried() -> None:
    """Drain · a transient engine error fails only its own page, retryably; the other pages still complete."""
    api = SnapshotApi([snapshot_task(0), snapshot_task(1)], {0: page_html(), 1: page_html()})

    report = _drain(api, ScriptedPageEngine(TransientError("429001: throttled"), None))

    [failure] = api.bodies["fail"]
    assert (failure["task_id"], failure["retryable"]) == (task_id(0), True)
    assert (report.failed, report.completed, report.stop_reason) == (1, 1, "queue_empty")


def test_drain_the_api_key_never_appears_in_logs_or_the_report(capsys: pytest.CaptureFixture[str]) -> None:
    """Drain · the API key never appears in logs or the report."""
    api = SnapshotApi([snapshot_task(0), snapshot_task(1)], {0: page_html(), 1: page_html()})

    report = _drain(api, ScriptedPageEngine(TransientError("the call failed"), None))

    captured = capsys.readouterr()
    assert API_KEY not in captured.out + captured.err
    assert API_KEY not in report.model_dump_json()


def test_drain_a_rate_limited_page_releases_the_batch_without_an_attempt_and_stops_the_drain() -> None:
    """Drain · a 429 releases every open task without an attempt, stops with rate_limited, and no second claim follows."""
    api = SnapshotApi([snapshot_task(n) for n in range(3)], {n: page_html() for n in range(3)})

    report = _drain(api, ScriptedPageEngine(RateLimited("429000: slow down", retry_after=5.0)))

    claims = [path for path in api.paths if path.endswith("/claim")]
    assert (report.stop_reason, report.succeeded, report.released, report.failed) == ("rate_limited", True, 3, 0)
    assert api.bodies["fail"] == [] and api.bodies["release"][0]["task_ids"] == [task_id(n) for n in range(3)]
    assert len(claims) == 1
