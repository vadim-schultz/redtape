"""The PVOG catalogue source: one scope is walked, its rows are mapped, and the scope is yielded as one batch."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol

from discovery_ingest.operations.catalogue import SourceBatch
from discovery_ingest.pvog.errors import PvogMappingError
from discovery_ingest.pvog.mapping import PvogStash, map_pvog_record
from discovery_ingest.pvog.meter import CrawlMeter
from discovery_ingest.pvog.models import PvogRecord
from discovery_ingest.pvog.targets import RowTarget
from discovery_ingest.schemas import CatalogueBatchItem


@dataclass(frozen=True, slots=True)
class PvogSourceSettings:
    """The bounds of one PVOG source: the page cap, where ``None`` means no cap, and the served mapping version."""

    max_pages: int | None
    mapping_version: str


class PvogRecordWalk(Protocol):
    """The PVOG Suchdienst row walk, yielding ``(personal_matter_code, record)``."""

    def iter_records(self, *, ars: str, meter: CrawlMeter) -> Iterator[tuple[str, PvogRecord]]:
        """Yield the rows of ``ars``, counting every page on ``meter``."""
        ...


class PvogSource:
    """The rows of one PVOG scope: the whole walk is mapped before one batch is yielded, so a late failure posts nothing."""

    name = "PVOG"

    def __init__(self, walk: PvogRecordWalk, target: RowTarget, settings: PvogSourceSettings) -> None:
        """Keep the row walk, the scope whose rows are kept, and the settings of the run; the meter starts empty."""
        self._walk = walk
        self._target = target
        self._settings = settings
        self.meter = CrawlMeter(settings.max_pages)

    def batches(self) -> Iterator[SourceBatch]:
        """Walk the scope's ARS, drop the rows the scope refuses, and yield the mapped rows as one batch.

        A dropped row is not a skip: only a row the scope keeps but cannot map is reported as skipped.
        """
        items: list[CatalogueBatchItem] = []
        skipped: list[str] = []
        for code, row in self._walk.iter_records(ars=self._target.ars, meter=self.meter):
            if not self._target.keeps(row):
                continue
            try:
                items.append(_map_row(row, code, self._target, self._settings.mapping_version))
            except PvogMappingError as err:
                skipped.append(str(err))
        yield SourceBatch(items=items, skipped=skipped)


def _map_row(row: PvogRecord, code: str, target: RowTarget, mapping_version: str) -> CatalogueBatchItem:
    """Map one kept row, stashing its Lebenslage code and its first path under the served mapping version."""
    return map_pvog_record(row, target=target, stash=PvogStash(mapping_version, code, row.source_path))
