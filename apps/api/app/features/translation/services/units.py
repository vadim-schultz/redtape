"""Translation units: a candidate's German title and bundled description (S6b), and the unit of any task subject."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from functools import partial
from uuid import UUID

from sqlalchemy.orm import Session

from app.features.candidates.domain.card_builder import DESCRIPTION_MAX_LENGTH
from app.features.discovery.domain.excerpt_bundle import BundledMention
from app.features.discovery.services.excerpt_stored import (
    ExcerptBundleReader,
    bundled_excerpts,
    required_excerpts,
)
from app.features.documents.services.static_text import StaticTextReader
from app.features.translation.domain.subject import Subject, SubjectKey
from app.features.translation.domain.unit import TranslationUnit
from app.features.translation.repositories.document_source import DocumentSourceRepository
from app.features.translation.repositories.source import SourceRepository
from app.models.translation import SubjectKind, TranslationTask
from app.shared.object_store import ObjectStore


class CandidateUnits:
    """Build the translation unit of each candidate from its German title and the excerpt of its best mention."""

    def __init__(self, source: SourceRepository, object_store: ObjectStore | None) -> None:
        """Bind the units to the German sources of ``source`` and the bundles in ``object_store``."""
        self._source = source
        self._excerpts = ExcerptBundleReader(object_store)

    def units_for(self, candidate_ids: Sequence[UUID]) -> dict[UUID, TranslationUnit]:
        """Return the unit of every candidate that has a German title, for a write that hashes it; a store failure raises.

        The description is the excerpt of the best mention, cut as the card cuts it, and empty without a mention.
        """
        return self._units(candidate_ids, required_excerpts)

    def read_units(self, candidate_ids: Sequence[UUID]) -> dict[UUID, TranslationUnit]:
        """Return the unit of every candidate that has a German title, for a reader; a store failure gives an empty excerpt."""
        return self._units(candidate_ids, bundled_excerpts)

    def _units(
        self,
        candidate_ids: Sequence[UUID],
        excerpts_of: Callable[[ExcerptBundleReader, Sequence[BundledMention]], list[str]],
    ) -> dict[UUID, TranslationUnit]:
        """Return the units of ``candidate_ids``, each description read with ``excerpts_of``."""
        sources = self._source.unit_sources(candidate_ids)
        ids = list(sources)
        texts = excerpts_of(self._excerpts, [sources[candidate_id].mention for candidate_id in ids])
        return {
            candidate_id: TranslationUnit(sources[candidate_id].title, text[:DESCRIPTION_MAX_LENGTH])
            for candidate_id, text in zip(ids, texts, strict=True)
        }


def _units_by_row(
    reader: Callable[[Sequence[UUID]], dict[UUID, TranslationUnit]], subjects: Sequence[Subject]
) -> dict[SubjectKey, TranslationUnit]:
    """Return the units ``reader`` finds for the row ids of ``subjects``, keyed by the subject key, which is the row id."""
    units = reader([subject.row_id for subject in subjects])
    return {row_id: unit for row_id, unit in units.items()}


def _evidence_units(subjects: Sequence[Subject]) -> dict[SubjectKey, TranslationUnit]:
    """Return the unit of each evidence subject: its German text, keyed by the text's SHA-256."""
    return {subject.key: TranslationUnit.of_evidence(subject.text) for subject in subjects}


class SubjectUnits:
    """Read the translation unit of each subject that translation tasks name."""

    def __init__(self, session: Session, object_store: ObjectStore | None) -> None:
        """Bind the readers to ``session`` and the candidate bundles in ``object_store``."""
        self._candidates = CandidateUnits(SourceRepository(session), object_store)
        self._documents = DocumentSourceRepository(session, StaticTextReader(object_store))

    def units_of(self, tasks: Sequence[TranslationTask]) -> dict[SubjectKey, TranslationUnit]:
        """Return the unit of each subject of ``tasks``: candidates and documents from their rows, evidence from its text."""
        readers: dict[SubjectKind, Callable[[Sequence[Subject]], dict[SubjectKey, TranslationUnit]]] = {
            SubjectKind.CANDIDATE: partial(_units_by_row, self._candidates.units_for),
            SubjectKind.DOCUMENT: partial(_units_by_row, self._documents.document_units),
            SubjectKind.EVIDENCE: _evidence_units,
        }
        return {
            key: unit
            for kind, subjects in Subject.by_kind(tasks).items()
            for key, unit in readers[kind](subjects).items()
        }
