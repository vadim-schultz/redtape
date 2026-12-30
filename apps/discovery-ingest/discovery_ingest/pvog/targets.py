"""Row targets of a PVOG crawl: the rows a scope keeps, the external id of each and the jurisdiction it is filed under."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from discovery_ingest.catalogue_scope import FEDERAL_ARS, StateScope
from discovery_ingest.pvog.errors import PvogMappingError
from discovery_ingest.pvog.models import PvogRecord


class RowTarget(Protocol):
    """One scope of a PVOG crawl: the ARS it walks, the rows it keeps and the external id of each kept row."""

    @property
    def label(self) -> str:
        """Return the label the scope is known by."""
        ...

    @property
    def jurisdiction_id(self) -> UUID:
        """Return the jurisdiction the scope's rows are filed under."""
        ...

    @property
    def ars(self) -> str:
        """Return the ARS that the scope's walk names."""
        ...

    def keeps(self, record: PvogRecord) -> bool:
        """Return whether the scope keeps ``record``."""
        ...

    def external_id(self, record: PvogRecord) -> str:
        """Return the external id of ``record`` in this scope, or raise :class:`PvogMappingError`."""
        ...


@dataclass(frozen=True, slots=True)
class FederalTarget:
    """The federal scope: every row, filed under the country jurisdiction with the ids of the earlier crawls."""

    jurisdiction_id: UUID
    label: str = "DE"
    ars: str = FEDERAL_ARS

    def keeps(self, record: PvogRecord) -> bool:
        """Keep every row of the federal walk."""
        return True

    def external_id(self, record: PvogRecord) -> str:
        """Return ``pvog:leika:{key}`` for a row with a LeiKa key, otherwise ``pvog:lb:{id}``."""
        if record.leika_key is not None:
            return f"pvog:leika:{record.leika_key}"
        if record.lb_id:
            return f"pvog:lb:{record.lb_id}"
        raise PvogMappingError("row has no external id (leikakeys or id)")


@dataclass(frozen=True, slots=True)
class StateTarget:
    """One state: the rows whose ``arsFederalstate`` is exactly its code, with ids that a shared LeiKa key cannot merge."""

    jurisdiction_id: UUID
    state: StateScope

    @property
    def label(self) -> str:
        """Return the two-letter abbreviation of the state."""
        return self.state.land.value

    @property
    def ars(self) -> str:
        """Return the representative ARS that the state walk names."""
        return self.state.ars

    def keeps(self, record: PvogRecord) -> bool:
        """Keep a row only when its ``arsFederalstate`` is exactly this state's code."""
        return record.federal_states == [self.state.code]

    def external_id(self, record: PvogRecord) -> str:
        """Return ``pvog:{code}:lb:{id}``; a row without a record id has no state id and is refused."""
        if not record.lb_id:
            raise PvogMappingError("state row has no external id (id)")
        return f"pvog:{self.state.code}:lb:{record.lb_id}"
