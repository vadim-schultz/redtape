"""Enqueue every embedded candidate for resolution once, and print the counts.

Run by hand for the backfill. It reads ``DATABASE_URL`` from the environment and prints counts only. Re-running queues
nothing that is already open or resolved at its current text hash.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from app.config import Settings, settings
from app.db import SessionLocal
from app.features.discovery.dependencies import (
    provide_discovery_budget_service,
    provide_discovery_repository,
    provide_metered_object_store,
)
from app.features.resolution.dependencies import build_policy
from app.features.resolution.router import provide_candidate_resolver
from app.features.resolution.services.queue import ResolutionQueue
from app.models.search import CANONICAL_LOCALE, CandidateEmbedding
from app.shared.object_store import ObjectStore
from sqlalchemy import func, select
from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class EnqueueCounts:
    """What one run did: the candidates it queued, and the candidates it skipped because nothing changed for them.

    ``skipped`` counts every embedded candidate that the run did not queue. That includes candidates with an open task
    at their current hash and candidates already resolved at that hash.
    """

    enqueued: int
    skipped: int


def run_enqueue_all(session: Session, source: Settings = settings) -> EnqueueCounts:
    """Queue every embedded candidate of ``source.embedding_model`` and return the counts of the run.

    The resolver and the queue get the same metered store as the routes. Without a store the resolver provider raises,
    and nothing is queued.
    """
    model = source.embedding_model
    store = provide_script_store(session)
    resolver = provide_candidate_resolver(build_policy(source), store)
    enqueued = ResolutionQueue(session, resolver, object_store=store).enqueue_all(model)
    return EnqueueCounts(enqueued=enqueued, skipped=embedded_count(session, model) - enqueued)


def provide_script_store(session: Session) -> ObjectStore | None:
    """Return the metered object store of the routes, built on the session's budget ledger."""
    return provide_metered_object_store(provide_discovery_budget_service(provide_discovery_repository(session)))


def embedded_count(session: Session, model: str) -> int:
    """Return how many candidates hold a canonical-locale vector of ``model``."""
    stmt = (
        select(func.count())
        .select_from(CandidateEmbedding)
        .where(CandidateEmbedding.model == model, CandidateEmbedding.locale == CANONICAL_LOCALE)
    )
    return int(session.scalar(stmt) or 0)


def format_counts(counts: EnqueueCounts) -> str:
    """Return the counts as the one line the operator reads."""
    return f"enqueued={counts.enqueued} skipped={counts.skipped}"


@contextmanager
def operator_session() -> Iterator[Session]:
    """Yield a session on the configured database, and commit it when the block ends without an error."""
    with SessionLocal() as session:
        yield session
        session.commit()


def main() -> int:
    """Enqueue the embedded candidates of the configured database, commit, and print the counts."""
    with operator_session() as session:
        print(format_counts(run_enqueue_all(session)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
