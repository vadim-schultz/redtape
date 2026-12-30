"""Item name rules of the API: one normal form per name, a slug per normal form, and the refused names (D1, step 3)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from app.features.items.domain.names import GENERAL_WORDS, is_item_name, item_slug, normalise_name

_CASES = json.loads((Path(__file__).parent / "fixtures" / "item_name_cases.json").read_text(encoding="utf-8"))
EQUAL_GROUPS: list[list[str]] = _CASES["equal"]
DISTINCT_GROUPS: list[list[str]] = _CASES["distinct"]
REFUSED_NAMES: list[str] = [*_CASES["general"], *_CASES["letterless"]]
SLUG_SHAPE = re.compile(r"^item-[a-z0-9-]{1,150}-[0-9a-f]{8}$")
GENERAL_WORDS_OF_I2 = frozenset(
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


@pytest.mark.parametrize("group", EQUAL_GROUPS)
def test_equal_names_share_one_slug(group: list[str]) -> None:
    """Happy path: spellings with one normal form share one slug, and the slug has the shape of a registry slug."""
    assert len({normalise_name(name) for name in group}) == 1
    slugs = {item_slug(name) for name in group}
    assert len(slugs) == 1
    assert SLUG_SHAPE.match(next(iter(slugs)))


@pytest.mark.parametrize("group", DISTINCT_GROUPS)
def test_distinct_names_get_distinct_slugs(group: list[str]) -> None:
    """Happy path: names whose normal forms differ never share a slug, even when their folded forms are alike."""
    assert len({item_slug(name) for name in group}) == len(group)


@pytest.mark.parametrize("name", REFUSED_NAMES)
def test_general_and_letterless_names_are_refused(name: str) -> None:
    """Negative path: each general word of I2 and each letterless name is refused as an item name."""
    assert not is_item_name(name)


def test_the_word_list_is_the_fourteen_general_words_of_i2() -> None:
    """The API holds the general words of I2 once, in one frozenset of fourteen words."""
    assert isinstance(GENERAL_WORDS, frozenset)
    assert GENERAL_WORDS == GENERAL_WORDS_OF_I2


def test_a_specific_name_is_accepted() -> None:
    """Happy path: a specific task or document name is an item name."""
    assert is_item_name("Wohnsitz anmelden")
    assert is_item_name("Personalausweis")
