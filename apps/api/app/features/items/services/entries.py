"""Entry writer of the catalogue upsert: replaces a row's entries when they change, and sets its paths (I9, I10)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from app.features.items.domain.entries import EntryDraft, entries_match, text_sha256
from app.features.items.repositories.entries import EntryRepository
from app.models.items import ServiceRequirement
from app.schema.discovery.machine import CatalogueEntryIn, SourcePathIn


def _draft(entry: CatalogueEntryIn) -> EntryDraft:
    """Return the draft of one request entry."""
    return EntryDraft(entry_kind=entry.entry_kind, text=entry.text, condition=entry.condition, url=entry.url)


class EntryService:
    """Write the entries and paths that a catalogue batch row sends, in the transaction of the row."""

    def __init__(self, repository: EntryRepository) -> None:
        """Bind the service to ``repository``."""
        self._repo = repository

    def store(
        self,
        catalogue_service_id: uuid.UUID,
        entries: Sequence[CatalogueEntryIn] | None,
        source_paths: Sequence[SourcePathIn] | None,
    ) -> None:
        """Store the entries and the paths; a ``None`` part is left as it is, and an unchanged list writes nothing."""
        self._repo.flush()
        if entries is not None:
            self._replace_entries(catalogue_service_id, [_draft(entry) for entry in entries])
        if source_paths is not None:
            self._repo.set_paths(catalogue_service_id, [path.model_dump() for path in source_paths])

    def _replace_entries(self, catalogue_service_id: uuid.UUID, drafts: list[EntryDraft]) -> None:
        """Replace the stored entries with ``drafts`` unless they already hold the same texts in the same order."""
        stored = [_draft_of_row(row) for row in self._repo.stored_entries(catalogue_service_id)]
        if entries_match(stored, drafts):
            return
        rows = [_row(catalogue_service_id, position, draft) for position, draft in enumerate(drafts)]
        self._repo.replace_entries(catalogue_service_id, rows)


def _draft_of_row(row: ServiceRequirement) -> EntryDraft:
    """Return the draft that a stored entry row holds."""
    return EntryDraft(entry_kind=row.entry_kind, text=row.text, condition=row.condition, url=row.url)


def _row(catalogue_service_id: uuid.UUID, position: int, draft: EntryDraft) -> ServiceRequirement:
    """Return the entry row of ``draft`` at ``position``, with the hash of its text."""
    return ServiceRequirement(
        catalogue_service_id=catalogue_service_id,
        position=position,
        entry_kind=draft.entry_kind,
        text=draft.text,
        text_sha256=text_sha256(draft.text),
        condition=draft.condition,
        url=draft.url,
    )
