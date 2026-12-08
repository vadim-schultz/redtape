"""Run the group pass once on the configured database, and print the counts.

Run by hand for the backfill. The pass links sibling documents whose centroids are close. It changes no membership and
merges no document. It reads ``DATABASE_URL`` from the environment and prints counts only, and a re-run keeps the groups
that still hold.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass

from app.config import Settings, settings
from app.features.resolution.dependencies import build_policy
from app.features.resolution.services.groups import GroupPass, GroupPassResult
from app.models.resolution import DocumentGroup
from app.models.search import CANONICAL_LOCALE, CandidateEmbedding
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from scripts.resolve_enqueue_all import operator_session


@dataclass(frozen=True, slots=True)
class GroupCounts:
    """What one pass did: the groups it created, the documents it linked and the groups it dissolved."""

    created: int
    linked: int
    dissolved: int


class NoVectorsError(ValueError):
    """The configured embedding model has no canonical vectors, so a pass would dissolve every group."""


def run_group_pass(session: Session, source: Settings = settings) -> GroupCounts:
    """Run the group pass once under the policy of ``source`` and return the counts of the run.

    It refuses, before any write, a model that has no canonical vectors: such a pass plans no group and would dissolve
    every group that exists.
    """
    if int(session.scalar(_vector_count_stmt(source.embedding_model)) or 0) == 0:
        raise NoVectorsError("refused: the configured embedding model has no canonical vectors; no group was changed")
    before = frozenset(session.scalars(select(DocumentGroup.code)).all())
    result = GroupPass(build_policy(source)).run(session)
    return group_counts(before, result)


def group_counts(before: frozenset[str], result: GroupPassResult) -> GroupCounts:
    """Return the counts of a pass that started from the group codes ``before`` and ended with ``result``."""
    planned = {plan.code for plan in result.groups}
    return GroupCounts(
        created=len(planned - before),
        linked=sum(len(plan.members) for plan in result.groups),
        dissolved=len(before - planned),
    )


def format_counts(counts: GroupCounts) -> str:
    """Return the counts as the one line the operator reads."""
    return f"created={counts.created} linked={counts.linked} dissolved={counts.dissolved}"


def _vector_count_stmt(model: str) -> Select[tuple[int]]:
    """Return the statement that counts the canonical-locale vectors of ``model``."""
    return select(func.count()).where(CandidateEmbedding.model == model, CandidateEmbedding.locale == CANONICAL_LOCALE)


def main() -> int:
    """Run the group pass on the configured database, commit, and print the counts; exit 1 when the pass refuses."""
    try:
        with operator_session() as session:
            print(format_counts(run_group_pass(session)))
    except NoVectorsError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
