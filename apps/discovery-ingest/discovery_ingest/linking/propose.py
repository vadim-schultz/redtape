"""Propose private names: select, name, drop the registry names, group, and write one TSV that never overwrites (D2, step 11)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel

from discovery_ingest.items.models import EntryRead
from discovery_ingest.linking.key_file import refuse_existing
from discovery_ingest.linking.propose_group import group_by_name, write_tsv
from discovery_ingest.linking.propose_name import NamingPort, name_texts
from discovery_ingest.linking.propose_select import drop_existing, select_candidates, top_by_mentions


@dataclass(frozen=True, slots=True)
class ProposeRequest:
    """What one proposal writes and from what: the file, the texts to name, the approved version, and the registry names."""

    out: Path
    top: int
    approved: str | None
    existing_names: frozenset[str]


class ProposeReport(BaseModel):
    """The counts of one proposal: the candidates, the names the model gave, the names the registry holds, and the groups."""

    selected: int
    named: int
    dropped_existing: int
    groups: int


def propose_private(request: ProposeRequest, entries: Sequence[EntryRead], naming: NamingPort) -> ProposeReport:
    """Write the TSV of the grouped private names and return its counts; an existing file is refused before any call."""
    refuse_existing(request.out)
    selected = select_candidates(entries, request.approved)
    named = name_texts(top_by_mentions(selected, request.top), naming)
    kept, dropped = drop_existing(named, request.existing_names)
    groups = group_by_name(kept)
    write_tsv(request.out, groups)
    return ProposeReport(selected=len(selected), named=len(named), dropped_existing=dropped, groups=len(groups))
