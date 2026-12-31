"""The German texts of an item page: one derivation that the refresh queues and the page reads (D4a, step 3)."""

from __future__ import annotations

from collections.abc import Iterable

from app.schema.items.page import ItemLine, ItemPage


def line_texts(line: ItemLine) -> set[str]:
    """Return the German texts of one line: each evidence text, condition and service title, and a plain entry's title.

    A linked line's title is the name of a registry item. That name is the item's own unit, so it is not a text here.
    """
    texts = {
        text
        for evidence in line.evidence
        for text in (evidence.text, evidence.condition, evidence.service_title)
        if text
    }
    if line.item_id is None:
        texts.add(line.title)
    return texts


def lines_texts(lines: Iterable[ItemLine]) -> set[str]:
    """Return the German texts of every line in ``lines``, each once."""
    return {text for line in lines for text in line_texts(line)}


def page_texts(page: ItemPage, uses: Iterable[ItemLine]) -> list[str]:
    """Return every distinct German text of ``page`` in sorted order: its needs, its services and the lines of ``uses``.

    ``uses`` must hold every used-for line of the item, not only the window that ``page`` holds, so that the texts of
    each window are translated.
    """
    texts = lines_texts([*page.needs, *uses])
    texts.update(service.title for service in page.services)
    return sorted(texts)
