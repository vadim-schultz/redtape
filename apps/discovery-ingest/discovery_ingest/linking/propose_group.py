"""Group the named entries by name, and write the groups as the TSV that the owner approves (D2, step 11)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from discovery_ingest.items.models import EntryRead
from discovery_ingest.linking.propose_name import one_line

EXAMPLES = 3
"""Entry texts shown per name, the ones with the highest service count."""
HEADER = ("approved", "name", "mentions", "examples")
"""The columns of the TSV; the owner writes ``yes`` or ``no`` under ``approved``."""


@dataclass(frozen=True, slots=True)
class NameGroup:
    """One proposed name: its spelling, the mentions of its entries, and a few of their texts."""

    name: str
    mentions: int
    examples: tuple[str, ...]


def group_by_name(named: Sequence[tuple[EntryRead, str]]) -> list[NameGroup]:
    """Return one group per name, compared casefolded, sorted by mentions and then by name."""
    buckets: dict[str, list[tuple[EntryRead, str]]] = {}
    for entry, name in named:
        buckets.setdefault(name.casefold(), []).append((entry, name))
    groups = [_group(members) for members in buckets.values()]
    return sorted(groups, key=lambda group: (-group.mentions, group.name))


def write_tsv(out: Path, groups: Sequence[NameGroup]) -> None:
    """Create ``out`` with the header and one row per group, and an empty ``approved`` column; an existing file raises."""
    lines = ["\t".join(HEADER), *(_row(group) for group in groups)]
    with out.open("x", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def _group(members: list[tuple[EntryRead, str]]) -> NameGroup:
    """Return the group of entries that share one name; the spelling is that of the most mentioned entry."""
    ordered = sorted(members, key=lambda member: (-member[0].service_count, member[0].text))
    return NameGroup(
        name=ordered[0][1],
        mentions=sum(entry.service_count for entry, _ in members),
        examples=tuple(one_line(entry.text) for entry, _ in ordered[:EXAMPLES]),
    )


def _row(group: NameGroup) -> str:
    """Return one TSV row: an empty ``approved``, the name, its mentions, and its examples."""
    return "\t".join(["", one_line(group.name), str(group.mentions), " | ".join(group.examples)])
