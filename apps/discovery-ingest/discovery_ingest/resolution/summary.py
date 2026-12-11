"""Ask the verdict model for a summary of a document's excerpts; keep the summary only when the guard passes."""

from __future__ import annotations

from collections.abc import Sequence

from discovery_ingest.resolution.adapter import VerdictModel


def synthesise_summary(llm: VerdictModel, excerpts: Sequence[str]) -> str | None:
    """Return the guarded summary of ``excerpts``, or ``None`` when the answer is unreadable or breaks the guard."""
    raise NotImplementedError("summary synthesis is not written yet")
