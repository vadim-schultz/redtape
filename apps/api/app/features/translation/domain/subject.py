"""What a translation task translates: a candidate's card unit or a document's stored summary, and its open-task key."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final, NamedTuple
from uuid import UUID

from sqlalchemy import TextClause

from app.features.search.domain.task_states import OPEN_TASK_PREDICATE
from app.models.translation import OPEN_DOCUMENT_TASK_PREDICATE, SubjectKind, TranslationTask

_SUBJECT_COLUMN: Final = {SubjectKind.CANDIDATE: "candidate_id", SubjectKind.DOCUMENT: "document_id"}
"""The task column that names each kind of subject."""
_OPEN_PREDICATE: Final = {
    SubjectKind.CANDIDATE: OPEN_TASK_PREDICATE,
    SubjectKind.DOCUMENT: OPEN_DOCUMENT_TASK_PREDICATE,
}
"""The predicate of each kind's partial unique index over open tasks."""


class OpenKey(NamedTuple):
    """The columns that name a subject's open task: the values an insert sets, the unique columns and the predicate."""

    values: dict[str, str | UUID]
    conflict: tuple[str, str]
    predicate: TextClause


@dataclass(frozen=True, slots=True)
class Subject:
    """The subject of a translation task: a candidate or a document, named by its kind and id."""

    kind: SubjectKind
    id: UUID

    @classmethod
    def of_candidate(cls, candidate_id: UUID) -> Subject:
        """Return the subject of a candidate's card unit."""
        return cls(SubjectKind.CANDIDATE, candidate_id)

    @classmethod
    def of_document(cls, document_id: UUID) -> Subject:
        """Return the subject of a document's stored summary."""
        return cls(SubjectKind.DOCUMENT, document_id)

    @classmethod
    def of_task(cls, task: TranslationTask) -> Subject:
        """Return the subject that ``task`` names; a task names exactly one, as the table's check requires."""
        if task.document_id is not None:
            return cls.of_document(task.document_id)
        assert task.candidate_id is not None
        return cls.of_candidate(task.candidate_id)

    @staticmethod
    def group(tasks: Iterable[TranslationTask]) -> dict[SubjectKind, list[UUID]]:
        """Return the subject ids of ``tasks``, grouped by kind; every kind is present, possibly with no ids."""
        groups: dict[SubjectKind, list[UUID]] = {kind: [] for kind in SubjectKind}
        for task in tasks:
            subject = Subject.of_task(task)
            groups[subject.kind].append(subject.id)
        return groups

    def open_key(self, locale: str) -> OpenKey:
        """Return the key of this subject's open task in ``locale``."""
        column = _SUBJECT_COLUMN[self.kind]
        values: dict[str, str | UUID] = {"subject_kind": self.kind.value, column: self.id, "locale": locale}
        return OpenKey(values, (column, "locale"), _OPEN_PREDICATE[self.kind])
