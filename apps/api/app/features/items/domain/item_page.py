"""Pure grouping of the item page: the needs of an item and the uses of one, each as lines with their evidence (D3a)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Final

from app.features.items.domain.source_link import public_source_url
from app.schema.items.level import COUNTRY_LEVEL, SourceLevel, ordered_levels
from app.schema.items.page import EntryKind, ItemEvidence, ItemLine, ItemService


@dataclass(frozen=True, slots=True)
class ServiceFact:
    """One catalogue service of an item: its id, its external id, its German title, its portal and its level."""

    service_id: uuid.UUID
    external_id: str
    title: str
    portal_url: str | None
    level: SourceLevel


@dataclass(frozen=True, slots=True)
class Occurrence:
    """One entry text as one service states it, with the fields that a line's evidence reads."""

    service: ServiceFact
    entry_kind: EntryKind
    text: str
    condition: str | None
    url: str | None


@dataclass(frozen=True, slots=True)
class LinkTarget:
    """One item that an entry text links to, with its id and its German name."""

    item_id: uuid.UUID
    name: str


@dataclass(frozen=True, slots=True)
class EntryFact:
    """One entry of a service with the items that its text links to."""

    occurrence: Occurrence
    targets: tuple[LinkTarget, ...]


@dataclass(frozen=True, slots=True)
class UseKey:
    """The group of a used-for line: the using item, or the title of a service that has no item."""

    title: str
    item_id: uuid.UUID | None
    entry_kind: EntryKind
    service_title: str | None


@dataclass
class _Group:
    """The title, the item and the occurrences that one need line gathers."""

    title: str
    item_id: uuid.UUID | None
    entry_kind: EntryKind
    occurrences: list[Occurrence] = field(default_factory=list)


_DE_FIRST: Final = COUNTRY_LEVEL


def service_order(service: ServiceFact) -> tuple[bool, str, str]:
    """Return the order of a service on the page: the federal row first, then the states by code, then by external id."""
    return (service.level != _DE_FIRST, service.level, service.external_id)


def service_items(services: Sequence[ServiceFact]) -> list[ItemService]:
    """Return the services of an item, in page order, each with its public source link."""
    ordered = sorted(services, key=service_order)
    return [
        ItemService(title=service.title, level=service.level, source_url=public_source_url(service.portal_url))
        for service in ordered
    ]


def need_lines(home_id: uuid.UUID, facts: Iterable[EntryFact]) -> list[ItemLine]:
    """Return the needs of the item ``home_id``: linked lines first, then plain lines, each sorted by title.

    A link to the item itself does not count, so an entry with no other link is a plain line.
    """
    groups: dict[tuple[str, str], _Group] = {}
    for fact in facts:
        for key, group_title, item_id in _need_keys(home_id, fact):
            group = groups.setdefault(key, _Group(group_title, item_id, fact.occurrence.entry_kind))
            group.occurrences.append(fact.occurrence)
    linked = [group for group in groups.values() if group.item_id is not None]
    plain = [group for group in groups.values() if group.item_id is None]
    return [_line(group) for group in _by_title(linked) + _by_title(plain)]


def use_lines(keys: Sequence[UseKey], occurrences: Iterable[tuple[UseKey, Occurrence]]) -> list[ItemLine]:
    """Return one line for each key, in the order of ``keys``, with the evidence of its occurrences."""
    gathered: dict[UseKey, list[Occurrence]] = {key: [] for key in keys}
    for key, occurrence in occurrences:
        if key in gathered:
            gathered[key].append(occurrence)
    return [_use_line(key, gathered[key]) for key in keys]


def _need_keys(home_id: uuid.UUID, fact: EntryFact) -> list[tuple[tuple[str, str], str, uuid.UUID | None]]:
    """Return ``(group key, title, item id)`` for each group that ``fact`` falls into."""
    kind = fact.occurrence.entry_kind
    targets = [target for target in fact.targets if target.item_id != home_id]
    if not targets:
        text = fact.occurrence.text
        return [((kind, _normalised(text)), text, None)]
    return [((kind, str(target.item_id)), target.name, target.item_id) for target in targets]


def _normalised(text: str) -> str:
    """Return ``text`` with its spaces collapsed and its case folded, the form in which two entries count as one."""
    return " ".join(text.split()).casefold()


def _by_title(groups: Iterable[_Group]) -> list[_Group]:
    """Return the groups sorted by title, then by item id."""
    return sorted(groups, key=lambda group: (group.title, str(group.item_id or "")))


def _line(group: _Group) -> ItemLine:
    """Return the line of a need group."""
    return _build_line(group.title, group.item_id, group.entry_kind, group.occurrences)


def _use_line(key: UseKey, occurrences: list[Occurrence]) -> ItemLine:
    """Return the line of a used-for group."""
    return _build_line(key.title, key.item_id, key.entry_kind, occurrences)


def _build_line(
    title: str, item_id: uuid.UUID | None, entry_kind: EntryKind, occurrences: list[Occurrence]
) -> ItemLine:
    """Return a line with one evidence per level, taken from the service with the lowest external id at that level."""
    levels = ordered_levels(occurrence.service.level for occurrence in occurrences)
    evidence = [_evidence(_lowest_at(occurrences, level)) for level in levels]
    services = {occurrence.service.service_id for occurrence in occurrences}
    return ItemLine(
        title=title,
        item_id=item_id,
        entry_kind=entry_kind,
        levels=levels,
        evidence=evidence,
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
