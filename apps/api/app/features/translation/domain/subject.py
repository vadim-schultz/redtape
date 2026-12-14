"""What a translation task translates: a candidate's card unit, a document's summary or an evidence text, and its open-task key."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Final, NamedTuple, TypeAlias
from uuid import UUID

from sqlalchemy import TextClause

from app.features.search.domain.task_states import OPEN_TASK_PREDICATE
from app.features.translation.domain.source_hash import evidence_key
from app.models.translation import (
    OPEN_DOCUMENT_TASK_PREDICATE,
    OPEN_EVIDENCE_TASK_PREDICATE,
    SubjectKind,
    TranslationTask,
)

SubjectKey: TypeAlias = UUID | str
"""A subject's key: the row id of a candidate or a document, or the SHA-256 hex digest of an evidence text."""
_SUBJECT_COLUMN: Final = {
    SubjectKind.CANDIDATE: "candidate_id",
    SubjectKind.DOCUMENT: "document_id",
    SubjectKind.EVIDENCE: "evidence_sha256",
}
"""The task column that names each kind of subject."""
_OPEN_PREDICATE: Final = {
    SubjectKind.CANDIDATE: OPEN_TASK_PREDICATE,
    SubjectKind.DOCUMENT: OPEN_DOCUMENT_TASK_PREDICATE,
    SubjectKind.EVIDENCE: OPEN_EVIDENCE_TASK_PREDICATE,
}
"""The predicate of each kind's partial unique index over open tasks."""
_ROW_KINDS: Final = (SubjectKind.CANDIDATE, SubjectKind.DOCUMENT)
"""The kinds whose subject is a row, so the key is a row id."""


class OpenKey(NamedTuple):
    """The columns that name a subject's open task: the values an insert sets, the unique columns and the predicate."""

    values: dict[str, str | UUID]
    conflict: tuple[str, str]
    predicate: TextClause


@dataclass(frozen=True, slots=True)
class Subject:
    """The subject of a translation task, named by its kind and key.

    ``text`` is the German evidence text; a candidate or document subject has none.
    """

    kind: SubjectKind
    key: SubjectKey
    text: str = ""

    @classmethod
    def of_candidate(cls, candidate_id: UUID) -> Subject:
        """Return the subject of a candidate's card unit."""
        return cls(SubjectKind.CANDIDATE, candidate_id)

    @classmethod
    def of_document(cls, document_id: UUID) -> Subject:
        """Return the subject of a document's stored summary."""
        return cls(SubjectKind.DOCUMENT, document_id)

    @classmethod
    def of_evidence(cls, text: str) -> Subject:
        """Return the subject of a German evidence text, keyed by the SHA-256 of the text."""
        return cls(SubjectKind.EVIDENCE, evidence_key(text), text)

    @classmethod
    def of_task(cls, task: TranslationTask) -> Subject:
        """Return the subject that ``task`` names, by the task's kind; the table's check keeps the kind and its key in step."""
        return _FROM_TASK[task.subject_kind](task)

    @property
    def row_id(self) -> UUID:
        """Return the row id of a candidate or document; raise :exc:`TypeError` for an evidence text, which has none."""
        if not isinstance(self.key, UUID):
            raise TypeError(f"a {self.kind.value} subject has no row id")
        return self.key

    @staticmethod
    def group(tasks: Iterable[TranslationTask]) -> dict[SubjectKind, list[UUID]]:
        """Return the row ids of the candidate and document subjects of ``tasks``, by kind; an evidence text has no row."""
        groups: dict[SubjectKind, list[UUID]] = {kind: [] for kind in _ROW_KINDS}
        for task in tasks:
            subject = Subject.of_task(task)
            if subject.kind in _ROW_KINDS:
                groups[subject.kind].append(subject.row_id)
        return groups

    def open_key(self, locale: str) -> OpenKey:
        """Return the key of this subject's open task in ``locale``."""
        column = _SUBJECT_COLUMN[self.kind]
        values: dict[str, str | UUID] = {"subject_kind": self.kind.value, column: self.key, "locale": locale}
        if self.kind is SubjectKind.EVIDENCE:
            values["evidence_text"] = self.text
        return OpenKey(values, (column, "locale"), _OPEN_PREDICATE[self.kind])


def _candidate_of(task: TranslationTask) -> Subject:
    """Return the subject of a candidate task, which names a candidate."""
    assert task.candidate_id is not None
    return Subject.of_candidate(task.candidate_id)


def _document_of(task: TranslationTask) -> Subject:
    """Return the subject of a document task, which names a document."""
    assert task.document_id is not None
    return Subject.of_document(task.document_id)


def _evidence_of(task: TranslationTask) -> Subject:
    """Return the subject of an evidence task, keyed by the hash and carrying the German text it stores."""
    assert task.evidence_sha256 is not None and task.evidence_text is not None
    return Subject(SubjectKind.EVIDENCE, task.evidence_sha256, task.evidence_text)


_FROM_TASK: Final[Mapping[SubjectKind, Callable[[TranslationTask], Subject]]] = {
    SubjectKind.CANDIDATE: _candidate_of,
    SubjectKind.DOCUMENT: _document_of,
    SubjectKind.EVIDENCE: _evidence_of,
}
"""The subject each kind of task names: one constructor per kind, chosen by the task's ``subject_kind``."""
