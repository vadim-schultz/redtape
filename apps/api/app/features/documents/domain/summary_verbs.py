"""The finite verb forms of summary sentences, in lowercase (S1e).

The documents domain owns this list. The resolution list in ``fragment_words`` and the title rule stay as they are.
"""

from __future__ import annotations

from typing import Final

SUMMARY_FINITE_VERBS: Final = frozenset(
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
        # S1e additions: finite forms that complete summary sentences carry.
        "brauchen",
        "braucht",
        "brauchst",
        "brauche",
        "beträgt",
        "läuft",
        "endet",
        "steigt",
        "erhält",
        "benötigt",
        "prüft",
        "stellt",
        "zahlt",
        "bleibt",
        "reicht",
        "bringen",
    }
)
"""The finite verb forms of summary sentences, in lowercase. The documents domain owns this list; the resolution
list in ``fragment_words`` and the title rule stay as they are."""
