"""Map one PVOG Suchdienst row to a catalogue batch item, keeping its PVOG facts beside the payload."""

from __future__ import annotations

from dataclasses import dataclass

from discovery_ingest.harvest.pvog import harvest_pvog_payload
from discovery_ingest.pvog.errors import PvogMappingError
from discovery_ingest.pvog.models import PvogRecord, PvogSourcePath
from discovery_ingest.pvog.targets import RowTarget
from discovery_ingest.schemas import CatalogueBatchItem, CatalogueEntry, SourcePath

MAX_ENTRY_TEXT = 10_000
"""The longest entry text the batch accepts; a longer text is cut, so one record cannot refuse its batch."""
MAX_ENTRIES = 1_000
"""The most entries one row sends; the rest are cut for the same reason."""


@dataclass(frozen=True, slots=True)
class PvogStash:
    """The PVOG facts a catalogue row keeps beside its payload, and the served mapping version that stamps the path."""

    mapping_version: str
    personal_matter_code: str | None = None
    personal_matter_path: PvogSourcePath | None = None


def map_pvog_record(record: PvogRecord, *, target: RowTarget, stash: PvogStash) -> CatalogueBatchItem:
    """Map one PVOG row for ``target``, keeping the PVOG facts of ``stash`` in its raw payload.

    Later harvest maps only complete PVOG evidence through the served crosswalk, so the path is stored beside the
    Lebenslage code it was captured with, and stamped with the mapping version the crosswalk was served under.
    """
    external_id = target.external_id(record)
    title = record.title
    if title is None:
        raise PvogMappingError("row has no title (title, name, or leistungsname)")
    raw_payload: dict[str, object] = dict(record.raw)
    raw_payload.update(_stashed(record, stash))
    return CatalogueBatchItem(
        source="pvog",
        external_id=external_id,
        jurisdiction_id=target.jurisdiction_id,
        title_i18n={"de": title},
        description_i18n={"de": record.description} if record.description else None,
        portal_url=record.portal_url,
        raw_payload=raw_payload,
        entries=_entries(record),
        source_paths=_source_paths(record),
    )


def _entries(record: PvogRecord) -> list[CatalogueEntry]:
    """Return the entries of ``record`` within the batch limits; a record with none sends an empty list."""
    harvested = harvest_pvog_payload(dict(record.raw))[:MAX_ENTRIES]
    return [
        CatalogueEntry(
            entry_kind=entry.entry_kind,
            text=entry.text[:MAX_ENTRY_TEXT],
            condition=entry.condition,
            url=entry.url,
        )
        for entry in harvested
    ]


def _source_paths(record: PvogRecord) -> list[SourcePath]:
    """Return the complete life-situation paths of ``record``: each has a parent code and a leaf code."""
    return [
        SourcePath(parent_code=path.parent_code, leaf_code=path.leaf_code)
        for path in record.source_paths
        if path.parent_code and path.leaf_code
    ]


def _stashed(record: PvogRecord, stash: PvogStash) -> dict[str, object]:
    """Return the reserved keys of a row's stored payload: the Lebenslage code and, when complete, its path and version."""
    stashed: dict[str, object] = {}
    if stash.personal_matter_code is not None:
        stashed["_personal_matter_code"] = stash.personal_matter_code
    source_path = stash.personal_matter_path or record.source_path
    if source_path is None:
        return stashed
    if stash.personal_matter_code is not None and source_path.leaf_code not in {None, stash.personal_matter_code}:
        raise PvogMappingError("personal matter code does not match its PVOG source path")
    stashed["_pvog_source_path"] = source_path.as_raw()
    stashed["_pvog_category_mapping_version"] = stash.mapping_version
    return stashed
