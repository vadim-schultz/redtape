"""Build one line of the item page from the occurrences that fall into it, with one evidence per level (D3a)."""

from __future__ import annotations

from app.features.items.domain.item_facts import LineGroup, Occurrence
from app.features.items.domain.source_link import public_source_url
from app.schema.items.level import SourceLevel, ordered_levels
from app.schema.items.page import ItemEvidence, ItemLine


def build_line(group: LineGroup) -> ItemLine:
    """Return the line of ``group`` with one evidence per level, from the lowest external id at that level."""
    levels = ordered_levels(occurrence.service.level for occurrence in group.occurrences)
    services = {occurrence.service.service_id for occurrence in group.occurrences}
    return ItemLine(
        title=group.title,
        item_id=group.item_id,
        entry_kind=group.entry_kind,
        levels=levels,
        evidence=[_evidence(_lowest_at(group.occurrences, level)) for level in levels],
        service_count=len(services),
    )


def _lowest_at(occurrences: list[Occurrence], level: SourceLevel) -> Occurrence:
    """Return the occurrence of the service with the lowest external id among those at ``level``."""
    at_level = [occurrence for occurrence in occurrences if occurrence.service.level == level]
    return min(at_level, key=lambda occurrence: occurrence.service.external_id)


def _evidence(occurrence: Occurrence) -> ItemEvidence:
    """Return the evidence that one occurrence gives a line."""
    return ItemEvidence(
        text=occurrence.text,
        condition=occurrence.condition,
        level=occurrence.service.level,
        service_title=occurrence.service.title,
        source_url=public_source_url(occurrence.service.portal_url),
        form_url=public_source_url(occurrence.url),
    )
