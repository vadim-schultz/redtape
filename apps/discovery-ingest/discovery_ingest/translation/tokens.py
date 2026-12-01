"""Extract the tokens a translation must keep: placeholders, numbers, dates, URLs, legal citations and markup."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from itertools import count

PLACEHOLDER = re.compile(r"\{[^{}\s]*\}|%\([A-Za-z_]+\)s|%[sd]")
PROTECTED = re.compile(r"⟦(\d+)⟧")
"""The opaque token a placeholder is replaced by before a machine call: ``⟦n⟧``, numbered in the order of the text."""
NUMBER = re.compile(r"\d+")
DATE = re.compile(r"(?<!\d)\d{1,2}\.\d{1,2}\.(?:\d{4}|\d{2})(?!\d)")
URL = re.compile(r"(?:https?://|www\.)[^\s<>\"']+")
CITATION = re.compile(r"(?:§§?|Art\.)\s*\d+[a-z]?")
MARKUP = re.compile(r"<[^>]+>|\*\*|__|`|\[[^\]]*\]\([^)]*\)")
TRAILING_PUNCTUATION = ".,;:!?)]}"
SPELLED_NUMBERS: dict[str, tuple[str, ...]] = {
    "1": ("one", "bir", "один", "одна", "одне", "jeden", "jedna", "unu", "una", "un"),
    "2": ("two", "iki", "два", "две", "дві", "dwa", "dwie", "două", "doi", "doua"),
    "3": ("three", "üç", "три", "trzy", "trei"),
    "4": ("four", "dört", "четыре", "чотири", "cztery", "patru"),
    "5": ("five", "beş", "пять", "п'ять", "pięć", "cinci"),
    "6": ("six", "altı", "шесть", "шість", "sześć", "șase"),
    "7": ("seven", "yedi", "семь", "сім", "siedem", "șapte"),
    "8": ("eight", "sekiz", "восемь", "вісім", "osiem", "opt"),
    "9": ("nine", "dokuz", "девять", "дев'ять", "dziewięć", "nouă"),
    "10": ("ten", "on", "десять", "dziesięć", "zece"),
    "11": ("eleven", "on bir", "одиннадцать", "одинадцять", "jedenaście", "unsprezece"),
    "12": ("twelve", "on iki", "двенадцать", "дванадцять", "dwanaście", "doisprezece"),
}
"""The cardinal numbers 1 to 12 in the six target languages: a number the model spells out is the same number."""


def placeholders(text: str) -> Counter[str]:
    """Return the placeholders of ``text`` (``{name}``, ``%s``) with their counts."""
    return Counter(PLACEHOLDER.findall(text))


def protect(text: str) -> tuple[str, tuple[str, ...]]:
    """Replace each placeholder of ``text`` by a token ``⟦n⟧``; return that text and the placeholders in token order."""
    numbers_of_tokens = count()
    protected = PLACEHOLDER.sub(lambda _match: f"⟦{next(numbers_of_tokens)}⟧", text)
    return protected, tuple(PLACEHOLDER.findall(text))


def restore(text: str, placeholders: Sequence[str]) -> str:
    """Put each placeholder back where its token is; a token with no placeholder behind it stays in the text."""
    return PROTECTED.sub(lambda match: _placeholder_at(match, placeholders), text)


def _placeholder_at(match: re.Match[str], placeholders: Sequence[str]) -> str:
    index = int(match.group(1))
    return placeholders[index] if index < len(placeholders) else match.group(0)


def numbers(text: str) -> Counter[str]:
    """Return the digit runs of ``text`` without leading zeros, so ``1.000``, ``1,000`` and ``01`` compare by value."""
    return Counter(run.lstrip("0") or "0" for run in NUMBER.findall(text))


def spelled_numbers(text: str) -> Counter[str]:
    """Return the values of the numbers 1 to 12 that ``text`` spells out as words, whole words and case-free."""
    found: Counter[str] = Counter()
    for value, words in SPELLED_NUMBERS.items():
        for word in words:
            found[value] += len(re.findall(rf"(?<!\w){re.escape(word)}(?!\w)", text, re.IGNORECASE))
    return found


def dates(text: str) -> Counter[str]:
    """Return the numeric dates (``01.03.2025``) of ``text``."""
    return Counter(DATE.findall(text))


def urls(text: str) -> Counter[str]:
    """Return the URLs of ``text`` without the punctuation that ends a sentence."""
    return Counter(match.rstrip(TRAILING_PUNCTUATION) for match in URL.findall(text))


def citations(text: str) -> Counter[str]:
    """Return the legal citations (``§ 35``, ``Art. 5``) of ``text`` with the whitespace removed."""
    return Counter(re.sub(r"\s+", "", match) for match in CITATION.findall(text))


def markup(text: str) -> Counter[str]:
    """Return the markup tokens of ``text``: tags, bold, code and links."""
    return Counter(MARKUP.findall(text))
