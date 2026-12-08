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


@pytest.mark.parametrize("title", ["wenn Sie Ihren Reisepass verlieren", "falls Sie eine Vollmacht erteilen"])
def test_clause_with_a_document_noun_is_a_document_name(title: str) -> None:
    """Happy path: a clause opener does not hide a title whose clause names a document noun."""
    assert is_document_name(title) is True


@pytest.mark.parametrize("title", ["falls Sie Fragen haben, melden Sie sich", "wenn Sie umziehen, melden Sie sich um"])
def test_clause_opener_without_a_document_noun_is_a_fragment(title: str) -> None:
    """Negative path: a clause opener with no document noun is a fragment, so it is not a document name."""
    assert is_document_name(title) is False


@pytest.mark.parametrize(
    "title",
    [
        "Gewerbeanmeldung",
        "aktuelle Kopie der Gewerbeanmeldung",
        "des elektronischen Aufenthaltstitels",
        "eine Betriebserklärung über den Zweck der Verwendung",
        "zusätzlich 'Fragebogen zollrechtliche Bewilligungen'",
        "grober Finanzierungsplan",
        "monatliche Steueranmeldung",
        "Handelsregisterauszug",
    ],
)
def test_common_document_nouns_are_document_names(title: str) -> None:
    """Happy path: a title that names a common document type is a document name, with or without a lowercase lead."""
    assert is_document_name(title) is True


@pytest.mark.parametrize("title", ["die Adresse Ihres Wohneigentums"])
def test_a_clause_with_no_document_noun_stays_a_fragment(title: str) -> None:
    """Negative path: a lowercase clause that names no document noun stays a fragment."""
    assert is_document_name(title) is False
