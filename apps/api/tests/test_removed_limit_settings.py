"""No operator document, example or blueprint names a removed limit, and a leftover variable is ignored (N2 loop G)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from app.config import Settings

REPO_ROOT = Path(__file__).resolve().parents[3]
REMOVED_LIMITS = (
    "BUDGET_R2_",
    "BUDGET_BROWSER_",
    "BUDGET_NEURONS_",
    "BUDGET_AZURE_",
    "BUDGET_ACTIONS_",
    "ACTIONS_CI_RESERVE_MINUTES",
    "DB_SOFT_LIMIT_BYTES",
    "OBJECT_STORE_MAX_BYTES",
    "QUERY_EMBED_NEURONS",
    "/budgets",
    "database_soft_limit",
    "allotment",
)
REMOVED_STRING_KEY = re.compile(r"discovery_admin\.artifacts\.(budget_\w+|stored_of_cap|stored_nearly_full)")


def _operator_documents() -> list[Path]:
    """Return the operator documents, the API example and the Render blueprint."""
    docs = sorted((REPO_ROOT / "docs/operations").glob("*.md"))
    return [*docs, REPO_ROOT / "apps/api/.env.example", REPO_ROOT / "render.yaml"]


def test_no_operator_document_or_example_names_a_removed_limit() -> None:
    """Happy path (N2 loop G): no operator document, example or blueprint names a removed limit."""
    hits = [
        (path.name, term)
        for path in _operator_documents()
        for term in REMOVED_LIMITS
        if term in path.read_text(encoding="utf-8")
    ]

    assert hits == []


def test_the_checklist_names_no_removed_string_key() -> None:
    """Negative path (N2 loop G): the operator checklist lists no German key of a removed budget or cap string."""
    text = (REPO_ROOT / "docs/operations/crawlers-operator-checklist.md").read_text(encoding="utf-8")

    assert REMOVED_STRING_KEY.findall(text) == []


def test_a_leftover_cap_variable_is_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    """Guard (N2 loop G): a leftover ``DB_SOFT_LIMIT_BYTES`` in the environment loads, and no setting carries it."""
    monkeypatch.setenv("DB_SOFT_LIMIT_BYTES", "475000000")

    loaded = Settings()

    assert not any("soft_limit" in name for name in Settings.model_fields)
    assert not hasattr(loaded, "db_soft_limit_bytes")
