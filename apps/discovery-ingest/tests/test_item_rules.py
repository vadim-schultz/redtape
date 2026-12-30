"""Item kinds of the service keys: the action code of a key decides its kind (D1, step 8)."""

from __future__ import annotations

import pytest
from discovery_ingest.items.rules import item_kind


def _key(code: str, serial: int = 1) -> str:
    """Return a 14-digit service key whose action code sits at positions 8 to 11."""
    return f"99096049{code}{serial:03d}"


@pytest.mark.parametrize(
    ("code", "kind"),
    [("001", "document"), ("016", "document"), ("014", "task"), ("261", "task")],
)
def test_item_kind_follows_the_action_code(code: str, kind: str) -> None:
    """Happy path: a document code gives a document item, a task code gives a task item."""
    assert item_kind(_key(code)) == kind


@pytest.mark.parametrize("code", ["002", "999", "000"])
def test_item_kind_is_none_for_an_action_code_in_neither_table(code: str) -> None:
    """Negative path: an action code in neither table gives no kind, so the key is never named."""
    assert item_kind(_key(code)) is None
