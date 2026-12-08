"""Normalise candidate titles into name keys that group wordings of one document."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

_Rule = Callable[[str], str]

_PROCEDURAL_PREFIXES: Final[tuple[str, ...]] = (
    "beantragung von",
    "beantragung",
    "antrag auf",
    "antrag zur",
    "antrag zum",
    "antrag für",
)


@dataclass(frozen=True, slots=True)
class NameKey:
    """A normalised name. Titles that share a key name the same document."""

    value: str


@dataclass(frozen=True, slots=True)
class UnresolvableName:
    """A title with no usable text after normalisation, so it has no key."""

    title: str


NameResult = NameKey | UnresolvableName


def _fold_case(text: str) -> str:
    """Return ``text`` in NFKC form, case-folded."""
    return unicodedata.normalize("NFKC", text).casefold()


def _punctuation_to_space(text: str) -> str:
    """Replace each character that is neither a word character nor whitespace with a space."""
    return re.sub(r"[^\w\s]", " ", text)


def _collapse_spaces(text: str) -> str:
    """Join the words of ``text`` with single spaces."""
    return " ".join(text.split())


def _opens_with_words(text: str, prefix: str) -> bool:
    """Return whether ``text`` equals ``prefix`` or starts with ``prefix`` followed by a space."""
    return text == prefix or text.startswith(f"{prefix} ")


def _procedural_prefix(text: str) -> str | None:
    """Return the procedural prefix that opens ``text`` as whole words, or ``None``."""
    return next((prefix for prefix in _PROCEDURAL_PREFIXES if _opens_with_words(text, prefix)), None)


def _drop_procedural_prefix(text: str) -> str:
    """Return ``text`` without its leading procedural prefix."""
    prefix = _procedural_prefix(text)
    if prefix is None:
        return text
    return text[len(prefix) :].strip()


_RULES: Final[tuple[_Rule, ...]] = (
    _fold_case,
    _punctuation_to_space,
    _collapse_spaces,
    _drop_procedural_prefix,
)


def _normalise(title: str) -> str:
    """Apply the ordered normalisation rules to ``title``."""
    text = title
    for rule in _RULES:
        text = rule(text)
    return text


def name_key(title: str) -> NameResult:
    """Return the name key of ``title``, or an unresolvable result when no text is left."""
    text = _normalise(title)
    if not text:
        return UnresolvableName(title=title)
    return NameKey(value=text)
