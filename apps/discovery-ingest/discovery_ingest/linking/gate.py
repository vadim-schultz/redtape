"""The gate of the linker (D2, the gate): the wrong links, the found links, and the size and check of the key (O-3)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

MIN_ENTRIES = 400
"""The smallest key that can pass; the gate counts links per entry of the key."""
MIN_CHECKED = 100
"""Rows the owner has checked (O-3); a pre-label is not a check."""
MAX_WRONG_PERCENT = 3
"""At most this many wrong links per 100 entries: 12 on 400 entries."""
MIN_FOUND_PERCENT = 80
"""At least this share of the required links is found."""


@dataclass(frozen=True, slots=True)
class GateFigures:
    """The counts of one eval run that the gate reads."""

    entries: int
    checked_by_owner: int
    wrong_links: int
    required_links: int
    found_links: int


def gate_passed(figures: GateFigures) -> bool:
    """Return whether every condition of the gate holds; integers only, so that a bound is exact."""
    return all(condition(figures) for condition in CONDITIONS)


def _enough_entries(figures: GateFigures) -> bool:
    return figures.entries >= MIN_ENTRIES


def _enough_checked(figures: GateFigures) -> bool:
    return figures.checked_by_owner >= MIN_CHECKED


def _few_wrong(figures: GateFigures) -> bool:
    return figures.wrong_links * 100 <= MAX_WRONG_PERCENT * figures.entries


def _enough_found(figures: GateFigures) -> bool:
    return figures.required_links > 0 and figures.found_links * 100 >= MIN_FOUND_PERCENT * figures.required_links


CONDITIONS: tuple[Callable[[GateFigures], bool], ...] = (_enough_entries, _enough_checked, _few_wrong, _enough_found)
"""Every condition of the gate; each one reads its figures and nothing else."""
