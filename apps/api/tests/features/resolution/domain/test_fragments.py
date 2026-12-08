"""Fragments: a clause that names no document type is not a document name, and a document title stays one."""

from __future__ import annotations

import pytest
from app.features.resolution.domain.fragments import is_document_name


@pytest.mark.parametrize("title", ["Reisepass", "Antrag auf Reisepass", "Kopie Ihres Personalausweises"])
def test_document_title_is_a_document_name(title: str) -> None:
    """Happy path: a title that names a document type is a document name."""
    assert is_document_name(title) is True


@pytest.mark.parametrize("title", ["auf Anforderung weitere Unterlagen", "die Adresse Ihres Wohneigentums"])
def test_clause_is_not_a_document_name(title: str) -> None:
    """Negative path: a clause that names no document type is not a document name."""
    assert is_document_name(title) is False


def test_title_with_a_pronoun_but_a_document_noun_is_a_document_name() -> None:
    """Partner: a pronoun alone is no fragment signal, so a title with a document noun stays a document name."""
    assert is_document_name("Ihr Zeugnis über die Ärztliche Prüfung") is True
