"""PVOG payload entries: a crawled record yields its requirements and forms, by module and list order (D1, step 6)."""

from __future__ import annotations

import json
from pathlib import Path

from discovery_ingest.harvest.pvog import harvest_pvog_payload

FIXTURES = Path(__file__).parent / "fixtures" / "pvog" / "details_modules.json"
MODULES: dict[str, dict[str, object]] = json.loads(FIXTURES.read_text(encoding="utf-8"))
EID_CONDITION = "eID-Mittel zur Identifizierung"
VORSCHLAG_CONDITION = "Wenn Sie einen Vorschlag einreichen, wird folgende Unterlagen benötigt"


def _payload(*modules: dict[str, object]) -> dict[str, object]:
    """Return a record whose ``details`` hold ``modules``."""
    return {"details": list(modules)}


def _module(text: str, *, code: str = "08", filled: bool = True) -> dict[str, object]:
    """Return one xZufi module with HTML ``text``."""
    return {"code": code, "title": "Modul", "text": text, "links": [], "filled": filled}


def _summary(payload: dict[str, object]) -> list[tuple[str, str, str | None, str | None]]:
    """Return ``(kind, text, condition, url)`` for each entry of ``payload``."""
    return [(e.entry_kind, e.text, e.condition, e.url) for e in harvest_pvog_payload(payload)]


def test_harvest_returns_entries_with_kind_condition_and_url() -> None:
    """Happy path: list items keep their condition, paragraphs of a top list give it too, links give kind form and a URL."""
    long_item = "x" * 250
    payload = _payload(
        MODULES["eid"],
        MODULES["vorschlag"],
        MODULES["formulare"],
        _module(f"<ul><li>{long_item}</li></ul>"),
    )

    entries = _summary(payload)

    assert entries[:5] == [
        ("requirement", "Personalausweis mit Online-Ausweisfunktion", EID_CONDITION, None),
        ("requirement", "elektronischer Aufenthaltstitel", EID_CONDITION, None),
        (
            "requirement",
            "eID-Karte für Bürgerinnen und Bürger der Europäischen Union und des Europäischen Wirtschaftsraums",
            EID_CONDITION,
            None,
        ),
        ("requirement", "Vorschlagsformular zur Einreichung der Vorschläge", VORSCHLAG_CONDITION, None),
        (
            "requirement",
            "mit den zuständigen Fachverbänden abgestimmte Vorschläge mit deren schriftlichen Stellungnahmen",
            VORSCHLAG_CONDITION,
            None,
        ),
    ]
    assert entries[5:7] == [
        ("form", "Antrag auf Erlaubnis (PDF)", None, "https://forms.example.de/antrag.pdf"),
        ("form", "Anlage Sachkunde", None, "https://forms.example.de/sachkunde.pdf"),
    ]
    assert entries[7] == ("requirement", long_item, None, None)


def test_harvest_returns_nothing_for_placeholders_and_unfilled_modules() -> None:
    """Negative path: a stop-list phrase, an empty item, an unfilled module and an unknown module yield no entry."""
    payload = _payload(
        _module("<ul><li>Siehe unten</li><li>   </li></ul>"),
        _module("<p>keine</p>"),
        _module("<ul><li>Lieferengpassmeldung</li></ul>", filled=False),
        _module("<ul><li>Unbekanntes Modul</li></ul>", code="99"),
    )

    assert _summary(payload) == []
