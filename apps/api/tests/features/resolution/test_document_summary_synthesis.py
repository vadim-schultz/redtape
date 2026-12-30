"""Document summary: a claimed summary is stored with its origin and input hash, a blocked one keeps rung 1, and an unchanged packet is not queued again."""

from __future__ import annotations

import uuid
from typing import Final

import pytest
from app.features.resolution.services import packet
from app.models.discovery.discovery_candidate_mention import DiscoveryCandidateMention
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.discovery.enums import DiscoveryMentionRole
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction
from app.models.resolution import ResolutionTask, ResolutionTaskKind
from app.models.search import WorkTaskStatus
from app.schema.resolution import machine as wire
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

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
from search_support import description_texts, search_store

EXCERPTS: Final = (
    "Der Antrag auf einen Reisepass kostet 45 Euro.",
    "Der Antrag wird beim Bürgeramt gestellt.",
)
"""The member excerpts of a document that a summary is composed from."""
SUMMARY: Final = "Der Antrag auf einen Reisepass kostet 45 Euro und wird beim Bürgeramt gestellt."
"""A German summary of :data:`EXCERPTS` that the worker would return."""


def _add_member(session: Session, document: Document, excerpt: str) -> DiscoveryDocumentCandidate:
    """Make a new candidate a member of ``document`` with one mention that states ``excerpt``."""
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
    session.flush()
    write_bundle(search_store(), session, member)
    return member


def summarisable_document(session: Session) -> Document:
    """Return a document with one member per :data:`EXCERPTS` entry; its first member is the representative."""
    jurisdiction = make_jurisdiction(session)
    document = make_document(session, jurisdiction)
    first = _add_member(session, document, EXCERPTS[0])
    document.representative_candidate_id = first.id
    _add_member(session, document, EXCERPTS[1])
    session.flush()
    return document


def _open_summary_tasks(session: Session, document: Document) -> list[ResolutionTask]:
    """Return the open summary tasks that queue ``document`` (its representative is their candidate)."""
    stmt = select(ResolutionTask).where(
        ResolutionTask.candidate_id == document.representative_candidate_id,
        ResolutionTask.kind == ResolutionTaskKind.SUMMARY,
        ResolutionTask.status.in_((WorkTaskStatus.PENDING, WorkTaskStatus.CLAIMED)),
    )
    return list(session.scalars(stmt).all())


def _summary_result(task_id: uuid.UUID, text: str) -> wire.SummaryCompleteItem:
    """Return the complete item that posts ``text`` as the German summary of ``task_id``."""
    return wire.SummaryCompleteItem(task_id=task_id, result=wire.SummaryText(outcome="summary", text=text))


def _blocked_result(task_id: uuid.UUID, reason: str) -> wire.SummaryCompleteItem:
    """Return the complete item that reports ``task_id`` as blocked for ``reason``."""
    return wire.SummaryCompleteItem(task_id=task_id, result=wire.SummaryBlocked(outcome="blocked", reason=reason))


def test_synthesis_stores_summary_with_origin_and_input_hash(db_session: Session) -> None:
    """Happy path: a claimed summary task stores its German text, its origin and its packet hash in one write."""
    document = summarisable_document(db_session)
    queue, key_id = make_queue(db_session), new_key_id(db_session)
    assert queue.enqueue_summary(document.id)
    (item,) = queue.claim_summaries(key_id, limit=1).items

    (answer,) = queue.complete_summaries(key_id, [_summary_result(item.task_id, SUMMARY)]).items

    db_session.refresh(document)
    assert (answer.outcome, answer.reason) == ("applied", None)
    assert description_texts(document)["de"] == SUMMARY
    assert (document.summary_origin, document.summary_input_hash) == (packet.SUMMARY_ORIGIN, item.input_hash)
    assert item.input_hash == packet.build_summary_packet(item.excerpts).input_hash


def test_summary_with_an_invented_number_is_rejected_and_falls_back(db_session: Session) -> None:
    """Negative path: the worker guard blocks an invented number, so the task fails and the document keeps rung 1.

    The number check runs in the worker (S2). This test covers what the API does with the blocked result.
    """
    document = summarisable_document(db_session)
    queue, key_id = make_queue(db_session), new_key_id(db_session)
    assert queue.enqueue_summary(document.id)
    (item,) = queue.claim_summaries(key_id, limit=1).items

    (answer,) = queue.complete_summaries(key_id, [_blocked_result(item.task_id, "invented number 90")]).items

    task = db_session.get(ResolutionTask, item.task_id)
    db_session.refresh(document)
    assert (answer.outcome, answer.reason) == ("applied", None)
    assert task is not None and task.status == WorkTaskStatus.FAILED
    assert task.last_error == "blocked: invented number 90"
    assert (description_texts(document), document.summary_origin, document.summary_input_hash) == ({}, None, None)


def test_changed_inputs_resummarise(db_session: Session) -> None:
    """Happy path (partner): a member added after a summary was stored changes the hash, so one task is queued."""
    document = summarisable_document(db_session)
    queue, key_id = make_queue(db_session), new_key_id(db_session)
    assert queue.enqueue_summary(document.id)
    (item,) = queue.claim_summaries(key_id, limit=1).items
    queue.complete_summaries(key_id, [_summary_result(item.task_id, SUMMARY)])
    _add_member(db_session, document, "Die Gebühr wird bar bezahlt.")

    assert queue.enqueue_summary(document.id)

    (task,) = _open_summary_tasks(db_session, document)
    assert (task.status, task.text_hash) == (
        WorkTaskStatus.PENDING,
        packet.build_summary_packet([*EXCERPTS, "Die Gebühr wird bar bezahlt."]).input_hash,
    )


def test_unchanged_inputs_do_not_resummarise(db_session: Session) -> None:
    """Negative path: the same packet hash as the stored one queues nothing and writes nothing."""
    document = summarisable_document(db_session)
    queue, key_id = make_queue(db_session), new_key_id(db_session)
    assert queue.enqueue_summary(document.id)
    (item,) = queue.claim_summaries(key_id, limit=1).items
    queue.complete_summaries(key_id, [_summary_result(item.task_id, SUMMARY)])
    db_session.refresh(document)
    before = (description_texts(document), document.summary_origin, document.summary_input_hash)

    assert not queue.enqueue_summary(document.id)

    db_session.refresh(document)
    assert (description_texts(document), document.summary_origin, document.summary_input_hash) == before
    assert (
        len(db_session.scalars(select(ResolutionTask).where(ResolutionTask.kind == ResolutionTaskKind.SUMMARY)).all())
        == 1
    )


def test_blocked_summary_stays_blocked_and_a_second_result_is_rejected(db_session: Session) -> None:
    """Negative path (DD18): a failed summary task is terminal, so a second result is rejected and its hash is not queued again."""
    document = summarisable_document(db_session)
    queue, key_id = make_queue(db_session), new_key_id(db_session)
    assert queue.enqueue_summary(document.id)
    (item,) = queue.claim_summaries(key_id, limit=1).items
    queue.complete_summaries(key_id, [_blocked_result(item.task_id, "invented number 90")])

    (second,) = queue.complete_summaries(key_id, [_summary_result(item.task_id, SUMMARY)]).items

    task = db_session.get(ResolutionTask, item.task_id)
    db_session.refresh(document)
    assert (second.outcome, second.reason) == ("rejected", "task is not claimed by this key")
    assert task is not None and task.status == WorkTaskStatus.FAILED
    assert description_texts(document) == {}
    assert not queue.enqueue_summary(document.id)


def test_stale_input_hash_writes_nothing(db_session: Session) -> None:
    """Negative path (DD15, DD19): a member that joins during the lease makes the summary stale, so nothing is written."""
    document = summarisable_document(db_session)
    queue, key_id = make_queue(db_session), new_key_id(db_session)
    assert queue.enqueue_summary(document.id)
    (item,) = queue.claim_summaries(key_id, limit=1).items
    _add_member(db_session, document, "Die Gebühr wird bar bezahlt.")

    (answer,) = queue.complete_summaries(key_id, [_summary_result(item.task_id, SUMMARY)]).items

    task = db_session.get(ResolutionTask, item.task_id)
    db_session.refresh(document)
    assert (answer.outcome, answer.reason) == ("rejected", "stale input hash")
    assert task is not None and task.status == WorkTaskStatus.CLAIMED
    assert (description_texts(document), document.summary_origin, document.summary_input_hash) == ({}, None, None)


def test_packet_keeps_at_most_eight_distinct_excerpts_of_300_characters() -> None:
    """Happy path (DD20): the packet keeps the first eight distinct excerpts, each cut to 300 characters."""
    texts = [f"Eintrag {index} " + "x" * 400 for index in range(12)]

    built = packet.build_summary_packet([*texts, texts[0]])

    assert built is not None
    assert len(built.excerpts) == 8
    assert all(len(text) <= 300 for text in built.excerpts)


def test_packet_without_a_usable_excerpt_is_not_built() -> None:
    """Negative path (DD20): blank excerpts build no packet, so no summary task is served for them."""
    assert packet.build_summary_packet(["", "   "]) is None


def test_summary_text_over_280_characters_is_rejected() -> None:
    """Negative path (DD20): a summary longer than the card limit fails validation before it reaches the document."""
    with pytest.raises(ValidationError):
        wire.SummaryText(outcome="summary", text="x" * 281)
