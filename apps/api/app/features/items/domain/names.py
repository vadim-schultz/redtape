"""Name rules of the item registry (I2): one normal form per name, one slug per normal form, and the refused names."""

from __future__ import annotations

import hashlib
import re
import unicodedata

from app.shared.slugs import slugify

GENERAL_WORDS: frozenset[str] = frozenset(
    {
        "formular",
        "erlaubnis",
        "anerkennung",
        "bescheinigung",
        "genehmigung",
        "zulassung",
        "nachweis",
        "bescheid",
        "auskunft",
        "anzeige",
        "urkunde",
        "zeugnis",
        "antrag",
        "unterlagen",
    }
)
"""The general words of I2: a name equal to one of them alone is refused."""

_NOT_NAME_CHARACTER = re.compile(r"[^a-zäöüß0-9]+")
_SLUG_SOURCE_LENGTH = 150
_HASH_LENGTH = 8


def normalise_name(name: str) -> str:
    """Return the normal form of ``name``: lower case, with each run of other characters as one space."""
    return _NOT_NAME_CHARACTER.sub(" ", name.lower()).strip()


def _has_letter(normal: str) -> bool:
    """Return whether ``normal`` holds a letter once folded to ASCII, so that its slug is never empty."""
    folded = unicodedata.normalize("NFKD", normal).encode("ascii", "ignore").decode("ascii")
    return re.search(r"[a-z]", folded) is not None


def is_item_name(name: str) -> bool:
    """Return whether ``name`` may name an item: it has a letter and it is not a general word of I2 alone."""
    normal = normalise_name(name)
    return _has_letter(normal) and normal not in GENERAL_WORDS


def item_slug(name: str) -> str:
    """Return the slug of the item ``name`` names: the slug of its normal form and the first 8 hex digits of its SHA-1."""
    normal = normalise_name(name)
    digest = hashlib.sha1(normal.encode("utf-8")).hexdigest()[:_HASH_LENGTH]
    return f"item-{slugify(normal)[:_SLUG_SOURCE_LENGTH]}-{digest}"
