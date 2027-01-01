"""Select the private candidates: decided entries of the approved version with no link, the top by mentions, and no registry name (D2, step 11)."""

from __future__ import annotations

from collections.abc import Sequence

from discovery_ingest.items.models import EntryRead


def select_candidates(entries: Sequence[EntryRead], approved: str | None) -> list[EntryRead]:
    """Return the entries decided by the approved version with no link; nothing is approved when ``approved`` is ``None``."""
    if approved is None:
        return []
    return [entry for entry in entries if _is_private_candidate(entry, approved)]


def top_by_mentions(entries: Sequence[EntryRead], top: int) -> list[EntryRead]:
    """Return the ``top`` entries with the highest service count, ties broken by text."""
    return sorted(entries, key=lambda entry: (-entry.service_count, entry.text))[:top]


def drop_existing(
    named: Sequence[tuple[EntryRead, str]], existing: frozenset[str]
) -> tuple[list[tuple[EntryRead, str]], int]:
    """Return the named entries whose name the registry does not hold, and how many were dropped; names compare casefolded."""
    held = {name.casefold() for name in existing}
    kept = [(entry, name) for entry, name in named if name.casefold() not in held]
    return kept, len(named) - len(kept)


def _is_private_candidate(entry: EntryRead, approved: str) -> bool:
    """Return whether the entry was decided by ``approved`` with no link, so the linker found nothing for it."""
    decision = entry.decision
    return (
        decision is not None
        and decision.outcome == "decided"
        and decision.linker_version == approved
        and decision.link_count == 0
    )
