"""Normalise candidate titles into name keys that group wordings of one document."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NameKey:
    """A normalised name. Titles that share a key name the same document."""

    value: str


@dataclass(frozen=True, slots=True)
class UnresolvableName:
    """A title with no usable text after normalisation, so it has no key."""

    title: str


NameResult = NameKey | UnresolvableName


def name_key(title: str) -> NameResult:
    """Return the name key of ``title``, or an unresolvable result when no text is left."""
    raise NotImplementedError
