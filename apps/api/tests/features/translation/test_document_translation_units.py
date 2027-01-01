"""Document translation units: a stored rung-2 summary queues one unit per target locale, and a document without one queues none."""

from __future__ import annotations

import uuid
from typing import Final

from app.features.discovery.services.page_reads import ProcedurePageReads
from app.features.documents.services.promotion import store_description_texts
from app.features.documents.services.static_text import StaticTextReader
from app.features.resolution.services.packet import SUMMARY_ORIGIN
from app.features.translation.repositories.document_source import DocumentSourceRepository
from app.features.translation.repositories.task import TaskRepository
from app.features.translation.services.document_enqueue import DocumentEnqueuer
from app.features.translation.services.queue import TranslationQueue
from app.features.translation.services.translation import TranslationCompletion
from app.models.discovery.discovery_candidate_mention import DiscoveryCandidateMention
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.discovery.enums import DiscoveryMentionRole
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction
from app.models.translation import DocumentTranslation, TranslationSource, TranslationTask
from app.schema.resolution import machine as wire
from app.schema.translation.machine import TranslationCompleteItem, TranslationOutcome
from sqlalchemy import select
from sqlalchemy.orm import Session

from embedding_support import make_key
from excerpt_bundle_support import remember_text, write_bundle
from features.resolution.controllers.support import make_queue, new_key_id
from features.resolution.repositories.support import (
    assign,
    make_candidate,
    make_document,
    make_jurisdiction,
    make_run,
    make_service,
)
from search_support import search_store
from translation_support import NOW, configured_locales

EXCERPTS: Final = (
    "Der Antrag auf einen Reisepass kostet 45 Euro.",
    "Der Antrag wird beim Bürgeramt gestellt.",
)
"""The member excerpts a document's summary is composed from."""
SUMMARY: Final = "Der Antrag auf einen Reisepass kostet 45 Euro und wird beim Bürgeramt gestellt."
"""The German summary the worker returns for :data:`EXCERPTS`."""


def _add_member(session: Session, document: Document, excerpt: str) -> DiscoveryDocumentCandidate:
    """Make a new candidate a member of ``document`` with one required mention that states ``excerpt``."""
    jurisdiction = session.get(Jurisdiction, document.jurisdiction_id)
    assert jurisdiction is not None
    service = make_service(session, jurisdiction)
    member = make_candidate(session, jurisdiction)
    assign(session, member, document, make_run(session))
    mention = DiscoveryCandidateMention(
        candidate_id=member.id,
        catalogue_service_id=service.id,
        role=DiscoveryMentionRole.REQUIRED,
        source_field=f"field-{uuid.uuid4().hex}",
        extractor="llm",
        extractor_version="1",
    )
    session.add(mention)
    session.flush()
    remember_text(mention.id, excerpt)
    write_bundle(search_store(), session, member)
    return member


def _summarisable_document(session: Session) -> Document:
    """Return a document with one member per :data:`EXCERPTS` entry and no stored summary."""
    document = make_document(session, make_jurisdiction(session))
    first = _add_member(session, document, EXCERPTS[0])
    document.representative_candidate_id = first.id
    _add_member(session, document, EXCERPTS[1])
    session.flush()
    return document


def _store_summary(session: Session, document: Document) -> None:
    """Store :data:`SUMMARY` as the rung-2 summary of ``document`` through the resolution apply path."""
    queue, key_id = make_queue(session), new_key_id(session)
    assert queue.enqueue_summary(document.id)
    (claimed,) = queue.claim_summaries(key_id, limit=1).items
    summary = wire.SummaryText(outcome="summary", text=SUMMARY)
    (answer,) = queue.complete_summaries(
        key_id, [wire.SummaryCompleteItem(task_id=claimed.task_id, result=summary)]
    ).items
    assert (answer.outcome, answer.reason) == ("applied", None)


def _document_tasks(session: Session) -> list[TranslationTask]:
    """Return the translation tasks that have no candidate subject, which is every document unit, by locale."""
    stmt = select(TranslationTask).where(TranslationTask.candidate_id.is_(None)).order_by(TranslationTask.locale)
    return list(session.scalars(stmt))


def test_changed_summary_enqueues_a_document_unit_per_target_locale(db_session: Session) -> None:
    """Happy path: a stored rung-2 summary queues one pending document unit for each configured target locale."""
    document = _summarisable_document(db_session)

    _store_summary(db_session, document)

    tasks = _document_tasks(db_session)
    assert sorted(task.locale for task in tasks) == sorted(configured_locales())
    assert {task.document_id for task in tasks} == {document.id}


def test_rung_0_document_reuses_the_candidate_translation(db_session: Session) -> None:
    """Negative path: a document without a stored summary (rung 0) queues no document unit.

    The positive anchor stores the summary of the same document: its units then appear, so the empty result above is
    not a silent failure of the queue.
    """
    document = _summarisable_document(db_session)
    assert _document_tasks(db_session) == []

    _store_summary(db_session, document)

    assert len(_document_tasks(db_session)) == len(configured_locales())


def _document_unit_hash(session: Session, document: Document) -> str:
    """Return the current source hash of the stored summary of ``document``."""
    return (
        DocumentSourceRepository(session, StaticTextReader(search_store()))
        .document_units([document.id])[document.id]
        .source_hash
    )


def _document_with_summary(session: Session) -> Document:
    """Return a document whose rung-2 summary is stored, without the enqueue hook, so no task exists yet."""
    document = make_document(session, make_jurisdiction(session))
    store_description_texts(search_store(), document, {"de": SUMMARY})
    document.summary_origin = SUMMARY_ORIGIN
    document.summary_input_hash = "b" * 64
    session.flush()
    return document


def _mark_translated(session: Session, document: Document) -> None:
    """Store an index row at the current hash of ``document`` for every configured target locale."""
    source_hash = _document_unit_hash(session, document)
    for locale in configured_locales():
        session.add(
            DocumentTranslation(
                document_id=document.id,
                locale=locale,
                source_hash=source_hash,
                source=TranslationSource.MT,
                engine="llm",
                model="qwen",
            )
        )
    session.flush()


def _translated_text(locale: str) -> str:
    """Return the text a worker posts for ``locale`` in these tests."""
    return f"Reisepass-Antrag ({locale})"


def test_drain_writes_description_i18n_for_the_locale(db_session: Session) -> None:
    """Partner, added at conversion: a drained document unit writes its translation to ``description_i18n[locale]``."""
    document = _summarisable_document(db_session)
    _store_summary(db_session, document)
    key = make_key(db_session)

    claimed = TranslationQueue(db_session, clock=lambda: NOW, object_store=search_store()).claim(key.id, 50).items
    assert len(claimed) == len(configured_locales())

    items = [
        TranslationCompleteItem(
            task_id=task.task_id,
            source_hash=task.source_hash,
            title="Reisepass",
            description=_translated_text(task.locale),
            engine="llm",
            model="qwen",
        )
        for task in claimed
    ]
    completion = TranslationCompletion(
        db_session, search_store(), clock=lambda: NOW, pages=ProcedurePageReads.for_session(db_session)
    )
    results = completion.complete(key.id, items)

    assert {result.outcome for result in results} == {TranslationOutcome.STORED}
    db_session.refresh(document)
    for task in claimed:
        assert StaticTextReader(search_store()).description_of(document)[task.locale] == _translated_text(task.locale)


def test_unchanged_summary_enqueues_nothing(db_session: Session) -> None:
    """Negative path: a document whose stored translations match its summary hash queues no unit.

    The positive anchor is a second document whose summary has no stored translation: it queues one unit per locale,
    so the zero result for the first document is not a silent failure of the enqueuer.
    """
    current, changed = _document_with_summary(db_session), _document_with_summary(db_session)
    _mark_translated(db_session, current)
    enqueuer = DocumentEnqueuer(db_session, object_store=search_store())

    assert enqueuer.enqueue_document(current.id) == 0
    assert _document_tasks(db_session) == []
    assert enqueuer.enqueue_document(changed.id) == len(configured_locales())


def _pending_for(session: Session, locale: str) -> list[TranslationTask]:
    """Return the pending document tasks of ``locale``."""
    return [task for task in _document_tasks(session) if task.locale == locale]


def test_retirement_deletes_the_pending_task_at_the_settled_hash(db_session: Session) -> None:
    """Happy path: a pending document task at the hash an enqueue judged settled is deleted.

    The other locales keep their tasks, so only the settled locale changes.
    """
    document = _document_with_summary(db_session)
    DocumentEnqueuer(db_session, object_store=search_store()).enqueue_document(document.id)
    settled_locale, *others = configured_locales()
    (pending,) = _pending_for(db_session, settled_locale)

    TaskRepository(db_session).retire_document_pending([(document.id, settled_locale, pending.source_hash)])

    assert _pending_for(db_session, settled_locale) == []
    assert len(_document_tasks(db_session)) == len(others)


def test_retirement_keeps_a_pending_task_at_a_newer_hash(db_session: Session) -> None:
    """Negative path: a pending document task at a newer hash survives the retirement of an older settled hash.

    A summary change can queue the newer hash while an enqueue judged the older hash settled. Retiring at the older hash
    must keep the newer task, or the new summary would stay untranslated with no task left to drain it.
    """
    document = _document_with_summary(db_session)
    DocumentEnqueuer(db_session, object_store=search_store()).enqueue_document(document.id)
    locale = configured_locales()[0]
    (pending,) = _pending_for(db_session, locale)

    TaskRepository(db_session).retire_document_pending([(document.id, locale, "0" * 64)])

    assert _pending_for(db_session, locale) == [pending]
