"""Harvest the entries of the xZufi modules stored in a PVOG catalogue payload.

Rules:

* only filled modules named in ``MODULE_SELECTORS`` count: module ``08`` holds requirements, module ``14`` forms;
* a text module yields its leaf list items, each with the condition that governs it, or the line-separated paragraphs
  when it has no list item;
* a form module yields one entry per link: the link title, with the link URI as ``url``;
* an entry whose text is blank or a placeholder is dropped; an identical fragment repeats only once in a module.
"""

from __future__ import annotations

from typing import NamedTuple

from discovery_ingest.harvest.modules import MODULE_SELECTORS, Module, selected_modules
from discovery_ingest.harvest.noise import is_placeholder
from discovery_ingest.schemas import EntryKind


class HarvestedEntry(NamedTuple):
    """One requirement or form of a crawled PVOG record, before the batch limits apply."""

    entry_kind: EntryKind
    text: str
    condition: str | None = None
    url: str | None = None


def _module_entries(module: Module) -> list[HarvestedEntry]:
    selector = MODULE_SELECTORS[module.code]
    fragments = dict.fromkeys(item for item in selector.strategy(module) if not is_placeholder(item.text))
    return [HarvestedEntry(selector.kind, item.text, item.condition, item.url) for item in fragments]


def harvest_pvog_payload(raw_payload: dict[str, object]) -> list[HarvestedEntry]:
    """Return the entries of the filled modules in ``raw_payload.details``, in module and list order."""
    return [entry for module in selected_modules(raw_payload) for entry in _module_entries(module)]
