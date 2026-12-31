"""Score one key row against the verdict of the pipeline, with the counting rules of the gate (D2, step 8)."""

from __future__ import annotations

from dataclasses import dataclass

from discovery_ingest.linking.decide import Verdict
from discovery_ingest.linking.key_file import KeyRow


@dataclass(frozen=True, slots=True)
class RowScore:
    """The gate counts of one row: wrong links, found links, required links, and whether the reply was invalid."""

    wrong: int
    found: int
    required: int
    invalid: bool
    linked: tuple[str, ...]


def score_row(row: KeyRow, verdict: Verdict) -> RowScore:
    """Return the counts of ``verdict`` against the labels of ``row``; an invalid reply links nothing."""
    required = set(row.required or [])
    linked = {candidate.name for candidate in verdict.links}
    return RowScore(
        wrong=len(linked - (required | set(row.acceptable))),
        found=len(linked & required),
        required=len(required),
        invalid=verdict.outcome == "invalid",
        linked=tuple(sorted(linked)),
    )
