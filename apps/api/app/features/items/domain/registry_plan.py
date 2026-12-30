"""Plan one registry ``PUT``: the items to create, the refused names and the key assignments (I2, N-24, N-26)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from app.features.items.domain.names import is_item_name, item_slug


@dataclass(frozen=True, slots=True)
class ItemSpec:
    """One item as the request names it, before the name rules."""

    name: str
    item_kind: str
    keys: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PlannedItem:
    """One distinct item of the request: its slug, the first spelling of its name and its kind."""

    slug: str
    name: str
    item_kind: str


@dataclass(frozen=True, slots=True)
class RegistryPlan:
    """What one ``PUT`` writes: the items, the key of each item, the keys with no item and the refusals."""

    items: tuple[PlannedItem, ...]
    assigned: dict[str, str] = field(default_factory=dict)
    unnamed: tuple[str, ...] = ()
    refused: tuple[str, ...] = ()
    in_request_conflicts: tuple[str, ...] = ()


def _unique(values: Iterable[str]) -> tuple[str, ...]:
    """Return ``values`` without repeats, in first-seen order."""
    return tuple(dict.fromkeys(values))


def _assign(plan: dict[str, str], conflicts: list[str], key: str, slug: str) -> None:
    """Give ``key`` to ``slug`` unless the request already gave it to another item; then it is a conflict."""
    held = plan.setdefault(key, slug)
    if held != slug:
        conflicts.append(key)


def plan_registry_put(specs: Sequence[ItemSpec], unnamed_keys: Sequence[str]) -> RegistryPlan:
    """Return the plan of one request: equal names are one item, and a refused name's keys have no item."""
    items: dict[str, PlannedItem] = {}
    assigned: dict[str, str] = {}
    conflicts: list[str] = []
    refused: list[str] = []
    unnamed: list[str] = list(unnamed_keys)
    for spec in specs:
        if not is_item_name(spec.name):
            refused.append(spec.name)
            unnamed.extend(spec.keys)
            continue
        slug = item_slug(spec.name)
        items.setdefault(slug, PlannedItem(slug=slug, name=spec.name, item_kind=spec.item_kind))
        for key in spec.keys:
            _assign(assigned, conflicts, key, slug)
    no_item = tuple(key for key in _unique(unnamed) if key not in assigned)
    return RegistryPlan(
        items=tuple(items.values()),
        assigned=assigned,
        unnamed=no_item,
        refused=tuple(refused),
        in_request_conflicts=_unique(conflicts),
    )
