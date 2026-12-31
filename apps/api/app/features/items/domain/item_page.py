"""Group the needs and the uses of an item into lines, and order the services of its page (D3a)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Sequence

from app.features.items.domain.item_facts import EntryFact, LineGroup, Occurrence, ServiceFact, UseKey
from app.features.items.domain.item_lines import build_line
from app.features.items.domain.source_link import public_source_url
from app.schema.items.level import COUNTRY_LEVEL
from app.schema.items.page import ItemLine, ItemService


def service_order(service: ServiceFact) -> tuple[bool, str, str]:
    """Return the order of a service on the page: the federal row first, then the states by code, then by external id."""
    return (service.level != COUNTRY_LEVEL, service.level, service.external_id)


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
    groups: dict[tuple[str, str], LineGroup] = {}
    for fact in facts:
        for key, title, item_id in _need_keys(home_id, fact):
            group = groups.setdefault(key, LineGroup(title, item_id, fact.occurrence.entry_kind))
            group.occurrences.append(fact.occurrence)
    linked = [group for group in groups.values() if group.item_id is not None]
    plain = [group for group in groups.values() if group.item_id is None]
    return [build_line(group) for group in _by_title(linked) + _by_title(plain)]


def use_lines(keys: Sequence[UseKey], occurrences: Iterable[tuple[UseKey, Occurrence]]) -> list[ItemLine]:
    """Return one line for each key, in the order of ``keys``, with the evidence of its occurrences."""
    gathered: dict[UseKey, list[Occurrence]] = {key: [] for key in keys}
    for key, occurrence in occurrences:
        if key in gathered:
            gathered[key].append(occurrence)
    return [build_line(LineGroup(key.title, key.item_id, key.entry_kind, gathered[key])) for key in keys]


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


def _by_title(groups: Iterable[LineGroup]) -> list[LineGroup]:
    """Return the groups sorted by title, then by item id."""
    return sorted(groups, key=lambda group: (group.title, str(group.item_id or "")))
