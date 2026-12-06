"""The newest HTML snapshot of a procedure page, as a value that other features hold."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class LatestSnapshot:
    """The newest HTML snapshot of a catalogue row: the artifact a page translation is made from."""

    artifact_id: UUID
    sha256: str
    source_url: str
