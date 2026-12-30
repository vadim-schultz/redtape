"""Catalogue scopes shared by the PVOG and GovData crawls: the federal level and the sixteen states."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

FEDERAL_ARS = "000000000000"
"""The ARS (Amtlicher Regionalschluessel) that names the federal level; rows without one are federal too."""


class Land(StrEnum):
    """One of the sixteen federal states, by its two-letter abbreviation."""

    SH = "SH"
    HH = "HH"
    NI = "NI"
    HB = "HB"
    NW = "NW"
    HE = "HE"
    RP = "RP"
    BW = "BW"
    BY = "BY"
    SL = "SL"
    BE = "BE"
    BB = "BB"
    MV = "MV"
    SN = "SN"
    ST = "ST"
    TH = "TH"


@dataclass(frozen=True, slots=True)
class StateScope:
    """One federal state: its two-digit code, and a representative ARS that a municipality crawl can name."""

    land: Land
    code: str
    ars: str


STATE_SCOPES: Mapping[Land, StateScope] = MappingProxyType(
    {
        Land.SH: StateScope(Land.SH, "01", "010020000000"),
        Land.HH: StateScope(Land.HH, "02", "020000000000"),
        Land.NI: StateScope(Land.NI, "03", "032410001001"),
        Land.HB: StateScope(Land.HB, "04", "040110000000"),
        Land.NW: StateScope(Land.NW, "05", "051110000000"),
        Land.HE: StateScope(Land.HE, "06", "064140000000"),
        Land.RP: StateScope(Land.RP, "07", "073150000000"),
        Land.BW: StateScope(Land.BW, "08", "081110000000"),
        Land.BY: StateScope(Land.BY, "09", "091620000000"),
        Land.SL: StateScope(Land.SL, "10", "100410100100"),
        Land.BE: StateScope(Land.BE, "11", "110000000000"),
        Land.BB: StateScope(Land.BB, "12", "120540000000"),
        Land.MV: StateScope(Land.MV, "13", "130040000000"),
        Land.SN: StateScope(Land.SN, "14", "146120000000"),
        Land.ST: StateScope(Land.ST, "15", "150030000000"),
        Land.TH: StateScope(Land.TH, "16", "160510000000"),
    }
)
"""The sixteen states in code order. This table is the only place that holds a representative ARS per state."""
