"""Read the plan's facts from the machine API: the queue summaries and the sweep candidates."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.operations.pipeline.plan import PlanFacts
from discovery_ingest.schemas import DiscoveryTaskKind

TASK_GROUPS: Mapping[str, tuple[DiscoveryTaskKind, ...]] = {
    "seed": ("fetch_url", "enrich_metadata", "harvest_payload"),
    "render": ("render_page",),
    "llm": ("llm_extract",),
    "capture": ("capture_screenshot",),
}
"""The stages that read a task queue, and the kinds each one claims."""
SWEEP_PAGE_LIMIT = 50
"""Most pages without a screenshot the plan counts; the sweeper takes at most this many on one run."""


@dataclass(frozen=True, slots=True)
class PlanContext:
    """The settings the reader needs: the embedding model, the tail locales and the LLM model."""

    embedding_model: str
    tail_locales: tuple[str, ...]
    llm_model: str


def read_plan_facts(client: DiscoveryIngestClient, context: PlanContext) -> PlanFacts:
    """Read every summary once, and return the facts the planner works from."""
    return PlanFacts(
        ready={**_task_ready(client), **_queue_ready(client, context)},
        unconfigured=_unconfigured(context),
    )


def _unconfigured(context: PlanContext) -> frozenset[str]:
    """Return the stages that cannot run here: the LLM stage without a model, the tail without tail locales."""
    names: set[str] = set()
    if not context.llm_model:
        names.add("llm")
    if not context.tail_locales:
        names.add("card_tail")
    return frozenset(names)


def _task_ready(client: DiscoveryIngestClient) -> dict[str, int]:
    """Return the ready work of each task-queue stage; capture also counts the pages a sweep would shoot."""
    ready = {stage: client.tasks.summary(kinds=kinds).pending_ready for stage, kinds in TASK_GROUPS.items()}
    ready["capture"] += _uncaptured_pages(client)
    return ready


def _uncaptured_pages(client: DiscoveryIngestClient) -> int:
    """Return how many rendered pages have no screenshot, up to the sweep's page limit."""
    page = client.artifacts.missing_screenshot(limit=SWEEP_PAGE_LIMIT)
    return min(len(page.items), SWEEP_PAGE_LIMIT)


def _queue_ready(client: DiscoveryIngestClient, context: PlanContext) -> dict[str, int]:
    """Return the ready work of the embedding, card and page queues; the tail counts the tail locales only."""
    cards = client.translations.summary()
    tail = sum(row.pending_ready for row in cards.locales if row.locale in context.tail_locales)
    return {
        "embed": client.embeddings.summary(context.embedding_model).pending_ready,
        "card_translation": cards.pending_ready,
        "card_tail": tail,
        "page_translation": client.snapshots.summary().pending_ready,
    }
