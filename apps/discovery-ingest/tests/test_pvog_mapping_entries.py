"""PVOG mapping of entries and paths: the batch row carries the entries and the complete paths of a record (D1, step 6)."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from discovery_ingest.pvog.mapping import PvogStash, map_pvog_record
from discovery_ingest.pvog.models import PvogRecord, PvogSourcePath
from discovery_ingest.pvog.targets import FederalTarget
from discovery_ingest.schemas import SourcePath

FIXTURES = Path(__file__).parent / "fixtures" / "pvog" / "details_modules.json"
MODULES: dict[str, dict[str, object]] = json.loads(FIXTURES.read_text(encoding="utf-8"))
JURISDICTION = uuid.UUID("11111111-1111-1111-1111-111111111101")
MAX_ENTRY_TEXT = 10_000
MAX_ENTRIES = 1_000


def _record(*details: dict[str, object]) -> PvogRecord:
    """Return one PVOG row with the given ``details`` modules."""
    return PvogRecord.model_validate({"id": "row-1", "title": "Geburt melden", "details": list(details)})


def _map(record: PvogRecord):  # type: ignore[no-untyped-def]
    """Map ``record`` for the federal scope."""
    return map_pvog_record(record, target=FederalTarget(JURISDICTION), stash=PvogStash("entries-v1"))


def test_map_pvog_record_sends_entries_and_complete_paths() -> None:
    """Happy path: the entries of the record are sent with their conditions, and only complete paths are sent."""
    record = _record(MODULES["eid"])
    record.attach_source_path(PvogSourcePath(root_code="1", parent_code="99115", leaf_code="99115005"))
    record.attach_source_path(PvogSourcePath(root_code="1", parent_code="99116"))

    item = _map(record)

    assert [(e.entry_kind, e.text) for e in item.entries or []][0] == (
        "requirement",
        "Personalausweis mit Online-Ausweisfunktion",
    )
    assert len(item.entries or []) == 3
    assert item.source_paths == [SourcePath(parent_code="99115", leaf_code="99115005")]


def test_map_pvog_record_cuts_an_oversized_entry_and_list() -> None:
    """Negative path: one text over 10,000 characters is cut to 10,000, and the list stops at 1,000 entries."""
    items = "".join(f"<li>Eintrag {number}</li>" for number in range(1_004))
    long_text = "<li>" + "y" * 10_005 + "</li>"
    record = _record(
        {"code": "08", "title": "Modul", "text": f"<ul>{long_text}{items}</ul>", "links": [], "filled": True}
    )

    entries = _map(record).entries or []

    assert len(entries) == MAX_ENTRIES
    assert len(entries[0].text) == MAX_ENTRY_TEXT


def test_map_pvog_record_without_entries_or_paths_sends_empty_lists() -> None:
    """Negative path: a record with no modules and no path sends two empty lists, which clear the stored values."""
    item = _map(_record())

    assert item.entries == []
    assert item.source_paths == []
