"""Run the group pass once on the configured database, and print the counts.

Run by hand for the backfill. The pass links sibling documents whose centroids are close. It changes no membership and
merges no document. It reads ``DATABASE_URL`` from the environment and prints counts only, and a re-run keeps the groups
that still hold.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings, settings
from app.features.resolution.dependencies import build_policy
from app.features.resolution.services.groups import GroupPass, GroupPassResult
from app.models.resolution import DocumentGroup
from sqlalchemy import select
from sqlalchemy.orm import Session

from scripts.resolve_enqueue_all import operator_session


@dataclass(frozen=True, slots=True)
class GroupCounts:
    """What one pass did: the groups it created, the documents it linked and the groups it dissolved."""

    created: int
    linked: int
    dissolved: int


def run_group_pass(session: Session, source: Settings = settings) -> GroupCounts:
    """Run the group pass once under the policy of ``source`` and return the counts of the run."""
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


def main() -> int:
    """Run the group pass on the configured database, commit, and print the counts."""
    with operator_session() as session:
        print(format_counts(run_group_pass(session)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
