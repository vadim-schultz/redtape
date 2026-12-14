"""Settle a task whose posted item a check refused: fail it, or complete it and hand a re-translation back to the queue."""

from __future__ import annotations

from collections.abc import Callable

from app.features.discovery.domain.task_retry import FailureKind
from app.features.search.domain.clock import Clock
from app.features.search.services.task_settle import complete_task, fail_task
from app.features.translation.domain.checks import Refusal, Settlement
from app.models.translation import TranslationTask
from app.schema.translation.machine import TranslationItemResult


def _no_requeue() -> None:
    """Hand nothing back: an evidence text is never re-translated by a refusal, its key does not change."""


def settle_refusal(
    task: TranslationTask,
    refusal: Refusal,
    clock: Clock,
    requeue: Callable[[], None] = _no_requeue,
) -> TranslationItemResult:
    """Settle ``task`` as ``refusal`` says and return the item result; ``requeue`` runs only for a requeue settlement."""
    if refusal.settlement is Settlement.FAIL:
        fail_task(task, refusal.reason, FailureKind.PERMANENT, clock())
    else:
        complete_task(task)
        if refusal.settlement is Settlement.REQUEUE:
            requeue()
    return TranslationItemResult(task_id=task.id, outcome=refusal.outcome, reason=refusal.reason)
