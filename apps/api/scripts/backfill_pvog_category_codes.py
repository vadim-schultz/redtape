"""Backfill the mapped PVOG leaves onto PVOG mentions: a dry run by default, and a write only with ``--apply``."""

from __future__ import annotations

import argparse
from collections.abc import Mapping
from dataclasses import dataclass

from app.shared.taxonomy.category_types import PvogLeafMapping
from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class BackfillReport:
    """Counts of one backfill run; it names no mention and carries no mention text."""

    applied: bool
    mentions_with_leaf: int
    planned_updates: int
    written_rows: int


def build_parser() -> argparse.ArgumentParser:
    """Return the operator parser; ``--apply`` is the only flag that enables writes."""
    raise NotImplementedError("build_parser is not implemented yet (loop 2 red)")


def run_backfill(session: Session, *, apply: bool, leaves: Mapping[str, PvogLeafMapping]) -> BackfillReport:
    """Plan the backfill over the stored mentions and write the planned rows only when ``apply`` is true."""
    raise NotImplementedError("run_backfill is not implemented yet (loop 2 red)")
