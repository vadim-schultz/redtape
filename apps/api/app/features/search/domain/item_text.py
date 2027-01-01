"""The search text of one registry item: a pure recipe with no database access (recipe ``v1``, items of D4b)."""

from __future__ import annotations

from collections.abc import Iterable

from app.features.search.domain.errors import UnsupportedSearchLocaleError
from app.features.search.domain.text import TS_CONFIG_BY_LOCALE, BuiltText, assemble, normalise
from app.models.search import CANONICAL_LOCALE


def distinct_titles(titles: Iterable[str]) -> list[str]:
    """Return the non-blank ``titles``, normalised, each once and in the order first seen."""
    return list(dict.fromkeys(title for raw in titles if (title := normalise(raw))))


def build_item_german(name: str, description: str, titles: Iterable[str]) -> BuiltText | None:
    """Return the German search text of an item: its name, its description, then its distinct service titles.

    The description is the German text behind the item's pointer, and ``""`` when it has none.
    """
    return assemble(CANONICAL_LOCALE, (normalise(name), normalise(description), *distinct_titles(titles)))


def build_item_translated(locale: str, name: str, titles: Iterable[str]) -> BuiltText | None:
    """Return the search text of an item in ``locale``: its translated name, then its translated service titles.

    An item without a translated name has no text in ``locale`` (``None``). ``locale`` must be a translated locale: a
    supported one other than the canonical German, whose text :func:`build_item_german` makes.
    """
    if locale not in TS_CONFIG_BY_LOCALE or locale == CANONICAL_LOCALE:
        raise UnsupportedSearchLocaleError(locale)
    heading = normalise(name)
    return assemble(locale, (heading, *distinct_titles(titles))) if heading else None
