"""Fragment words: the German word lists that the fragment rules read. The lists are data, the rules are in fragments."""

from __future__ import annotations

from typing import Final

CLAUSE_OPENERS: Final = frozenset(
    {"wenn", "falls", "sofern", "sobald", "soweit", "weil", "obwohl", "sollte", "sollten"}
)
"""Conditional and causal words that open a clause, in lowercase."""

FINITE_VERBS: Final = frozenset(
    {
        "ist",
        "sind",
        "bin",
        "bist",
        "seid",
        "war",
        "waren",
        "wäre",
        "wären",
        "wird",
        "werden",
        "wurde",
        "wurden",
        "hat",
        "haben",
        "habe",
        "hatte",
        "hatten",
        "kann",
        "können",
        "muss",
        "müssen",
        "soll",
        "sollen",
        "sollte",
        "sollten",
        "darf",
        "dürfen",
        "gilt",
        "gelten",
        "gibt",
        "liegt",
        "liegen",
        "lag",
    }
)
"""Finite forms of auxiliaries, modals and common verbs that a clause carries, in lowercase."""

DOCUMENT_NOUN_STEMS: Final = (
    "reisepass",
    "reisepäss",
    "ausweis",
    "führerschein",
    "zeugni",
    "bescheinigung",
    "bescheid",
    "urkund",
    "antrag",
    "anträg",
    "nachweis",
    "attest",
    "vollmacht",
    "lebenslauf",
    "gewerbeanmeldung",
    "steueranmeldung",
    "aufenthaltstitel",
    "fragebogen",
    "finanzierungsplan",
    "betriebserklärung",
    "handelsregisterauszug",
)
"""Stems of nouns that name a document type. A word that contains one of them is a document noun."""
