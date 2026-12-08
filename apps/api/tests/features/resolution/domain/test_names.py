"""Name keys: procedural wordings share a key, sibling document types do not, empty titles are reported."""

from __future__ import annotations

import pytest
from app.features.resolution.domain.names import NameKey, UnresolvableName, name_key


def test_procedural_prefix_variants_share_a_name_key() -> None:
    """'Antrag auf Reisepass' and 'Reisepass' give the same name key."""
    procedural = name_key("Antrag auf Reisepass")
    bare = name_key("Reisepass")

    assert isinstance(procedural, NameKey)
    assert isinstance(bare, NameKey)
    assert procedural.value == bare.value == "reisepass"


@pytest.mark.parametrize(
    ("left", "right"),
    [("Kinderreisepass", "Reisepass"), ("Geburtsurkunde", "Heiratsurkunde")],
    ids=["kinderreisepass-vs-reisepass", "geburtsurkunde-vs-heiratsurkunde"],
)
def test_sibling_types_keep_distinct_keys(left: str, right: str) -> None:
    """Sibling document types get different name keys."""
    left_key = name_key(left)
    right_key = name_key(right)

    assert isinstance(left_key, NameKey)
    assert isinstance(right_key, NameKey)
    assert left_key != right_key


@pytest.mark.parametrize(
    "title", ["", "   ", "--- ()", "Antrag auf"], ids=["empty", "blank", "punctuation", "prefix-only"]
)
def test_unresolvable_title_is_reported(title: str) -> None:
    """A title with no usable text returns UnresolvableName, not a key."""
    result = name_key(title)

    assert isinstance(result, UnresolvableName)
    assert result.title == title
