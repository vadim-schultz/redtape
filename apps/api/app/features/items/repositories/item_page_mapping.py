"""Map the rows of the item page reads to the domain facts, with no statement in it (D3a)."""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence

from app.features.items.domain.item_facts import EntryFact, LinkTarget, Occurrence, ServiceFact, UseKey
from app.features.items.repositories.item_page_rows import ENTRY_KINDS, EntryRow, ServiceRow, UseRow
from app.schema.items.level import source_level_of


def service_fact_of(row: ServiceRow) -> ServiceFact:
    """Return the fact of a service row; the level rule is applied by the filter of the statement."""
    return ServiceFact(
        service_id=row.service_id,
        external_id=row.external_id,
        title=row.title or "",
        portal_url=row.portal_url,
        level=source_level_of(row.kind, row.code),
    )


def entry_facts_of(services: Mapping[uuid.UUID, ServiceFact], rows: Sequence[EntryRow]) -> list[EntryFact]:
    """Return one fact for each entry, with the targets of all of its rows, in the order of the rows."""
    occurrences: dict[tuple[uuid.UUID, int], Occurrence] = {}
    targets: dict[tuple[uuid.UUID, int], list[LinkTarget]] = {}
    for row in rows:
        key = (row.service_id, row.position)
        occurrences.setdefault(key, _entry_occurrence(services[row.service_id], row))
        targets.setdefault(key, []).extend(_link_targets(row))
    return [EntryFact(occurrence=occurrences[key], targets=tuple(targets[key])) for key in occurrences]


def use_pair_of(row: UseRow) -> tuple[UseKey, Occurrence]:
    """Return the group of a use row with the occurrence that it contributes."""
    key = UseKey(
        title=row.title,
        item_id=row.item_id,
        entry_kind=ENTRY_KINDS[row.entry_kind],
        service_title=row.plain_title,
    )
    service = service_fact_of(
        ServiceRow(
            service_id=row.service_id,
            external_id=row.external_id,
            title=row.service_title,
            portal_url=row.portal_url,
            kind=row.kind,
            code=row.code,
        )
    )
    occurrence = Occurrence(
        service=service, entry_kind=key.entry_kind, text=row.text, condition=row.condition, url=row.url
    )
    return key, occurrence


def _entry_occurrence(service: ServiceFact, row: EntryRow) -> Occurrence:
    """Return the occurrence of an entry row."""
    return Occurrence(
        service=service,
        entry_kind=ENTRY_KINDS[row.entry_kind],
        text=row.text,
        condition=row.condition,
        url=row.url,
    )


def _link_targets(row: EntryRow) -> list[LinkTarget]:
    """Return the link target of an entry row, or none when the row has no linked item."""
    if row.target_id is None or row.target_name is None:
        return []
    return [LinkTarget(item_id=row.target_id, name=row.target_name)]
