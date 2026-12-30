"""Group the named titles of one batch into items: keys named alike share one item (D1, step 8)."""

from __future__ import annotations

import re

from discovery_ingest.items.answers import Names
from discovery_ingest.items.models import RegistryItemIn, RegistryKeyRead
from discovery_ingest.items.rules import ItemKind

_NOT_NAME = re.compile(r"[^a-zäöüß0-9]+")


def group_names(kind: ItemKind, names: Names, batch: list[RegistryKeyRead]) -> tuple[list[RegistryItemIn], list[str]]:
    """Give keys named alike one item, and return the items with the keys that no name fits."""
    groups: dict[str, tuple[str, list[str]]] = {}
    unnamed: list[str] = []
    for position, key in enumerate(batch, 1):
        name = names.get(position)
        if name is None:
            unnamed.append(key.key)
            continue
        _, keys = groups.setdefault(_comparable(name), (name, []))
        keys.append(key.key)
    return [RegistryItemIn(name=name, item_kind=kind, keys=keys) for name, keys in groups.values()], unnamed


def _comparable(name: str) -> str:
    """Return the form in which two names count as the same item: lower case, letters and digits only."""
    return _NOT_NAME.sub(" ", name.lower()).strip()
