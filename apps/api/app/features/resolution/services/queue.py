"""The resolution task queue: enqueue a candidate, lease its packet, settle the verdict and count the queue."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Final, Protocol
from uuid import UUID, uuid4

from pydantic import JsonValue, ValidationError
from sqlalchemy import ColumnElement, delete, exists, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.features.discovery.domain.task_retry import FailureKind
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader
from app.features.resolution.services.documents import (
    SummaryWrite,
    load_document_for_update,
    member_excerpts,
    write_summary,
)
from app.features.resolution.services.errors import CandidateRejected
from app.features.resolution.services.outcomes import (
    Adjudicate,
    AdjudicationPacket,
    Create,
    Fragment,
    Join,
    Outcome,
    ResolutionPlan,
)
from app.features.resolution.services.packet import SUMMARY_ORIGIN, SummaryPacket, build_summary_packet
from app.features.resolution.services.policy import ResolutionPolicy
from app.features.search.domain.clock import Clock, utc_now
from app.features.search.domain.task_states import OPEN_TASK_PREDICATE
from app.features.search.repositories.leased_queue import LeasedQueue, ready_clause
from app.features.search.services.task_settle import complete_task, fail_task
from app.features.translation.services.document_enqueue import DocumentEnqueuer
from app.models.document import Document
from app.models.resolution import (
    AssignmentMethod,
    ResolutionRun,
    ResolutionRunStatus,
    ResolutionTask,
    ResolutionTaskKind,
)
from app.models.search import CANONICAL_LOCALE, CandidateEmbedding, WorkTaskStatus
from app.schema.resolution.machine import (
    VERDICT_ADAPTER,
    AbstainVerdict,
    AcceptVerdict,
    ClaimedResolutionTask,
    ClaimedSummaryTask,
    NewVerdict,
    PacketDocument,
    ResolutionClaimResponse,
    ResolutionCompleteItem,
    ResolutionCompleteResponse,
    ResolutionItemResult,
    ResolutionSummaryClaimResponse,
    ResolutionSummaryResponse,
    ResolutionVerdictOutcome,
    SummaryBlocked,
    SummaryCompleteItem,
    SummaryText,
)
from app.shared.object_store import ObjectStore

NOT_OWNED: Final = "task is not claimed by this key"
LEASE_EXPIRED: Final = "lease expired"
INVALID_VERDICT: Final = "invalid verdict"
NO_PACKET: Final = "no adjudication is pending"
OUTSIDE_PACKET: Final = "the document is outside the packet"
NOT_A_SUMMARY: Final = "task is not a summary"
NO_DOCUMENT: Final = "no document is represented by the candidate"
STALE_INPUT: Final = "stale input hash"
DEFAULT_PRIORITY: Final = 100
_CANDIDATE_SCOPE: Final = (ResolutionTask.kind == ResolutionTaskKind.CANDIDATE,)
_SUMMARY_SCOPE: Final = (ResolutionTask.kind == ResolutionTaskKind.SUMMARY,)


def _candidate_task(candidate_id: UUID) -> tuple[ColumnElement[bool], ...]:
    """Return the predicates that select the candidate task of ``candidate_id``, in any status."""
    return (ResolutionTask.candidate_id == candidate_id, *_CANDIDATE_SCOPE)


class CandidatePlanner(Protocol):
    """The resolver as the queue uses it: plan one candidate without writing, and apply a plan under a run."""

    @property
    def policy(self) -> ResolutionPolicy:
        """Return the policy whose versions every run of the queue records."""

    def plan(self, session: Session, candidate_id: UUID) -> ResolutionPlan:
        """Return the plan for ``candidate_id``; it writes no row."""

    def apply(
        self, session: Session, plan: ResolutionPlan, run: ResolutionRun, *, adjudication: JsonValue = None
    ) -> bool:
        """Write the outcome of ``plan`` under ``run``, with the verdict that decided it; return whether this call wrote it."""


class VerdictRefused(ValueError):
    """A verdict that the packet does not support; its message is the reason the item reports."""


class ClaimRefused(ValueError):
    """A settle step on a task that the key does not hold under a live lease; its message is the reason the item reports."""


class ResolutionPass:
    """One pass of the resolver: a run that the first write opens and the close of the pass completes."""

    def __init__(self, session: Session, planner: CandidatePlanner, now: datetime) -> None:
        """Bind the pass to ``session``, the ``planner`` that writes and the time it ends at."""
        self._session = session
        self._planner = planner
        self._now = now
        self._run: ResolutionRun | None = None
        self._applied = 0

    @property
    def now(self) -> datetime:
        """Return the time this pass runs at: the lease checks and the run's end read it."""
        return self._now

    def apply(self, plan: ResolutionPlan, *, adjudication: JsonValue = None) -> None:
        """Write ``plan`` under the run of this pass, opening that run on the first write.

        A fragment has no outcome to write, so it opens no run. ``adjudication`` is the posted verdict, or ``None``.
        """
        if isinstance(plan.outcome, Fragment):
            return
        if self._planner.apply(self._session, plan, self._open_run(), adjudication=adjudication):
            self._applied += 1

    def close(self) -> None:
        """Complete the run of this pass with the number of outcomes it wrote; a pass that wrote none opens no run."""
        if self._run is None:
            return
        self._run.status = ResolutionRunStatus.COMPLETED
        self._run.finished_at = self._now
        self._run.counts = {"applied": self._applied}
        self._session.flush()

    def _open_run(self) -> ResolutionRun:
        """Return the run of this pass, creating it under the policy versions when it does not exist yet."""
        if self._run is None:
            policy = self._planner.policy
            self._run = ResolutionRun(
                algorithm_version=policy.algorithm_version,
                calibration_version=policy.calibration_version,
                status=ResolutionRunStatus.RUNNING,
            )
            self._session.add(self._run)
            self._session.flush()
        return self._run


class ResolutionQueue:
    """Enqueue candidates for resolution, lease their packets to machine keys, settle the verdicts and count the queue."""

    def __init__(
        self,
        session: Session,
        planner: CandidatePlanner,
        clock: Clock = utc_now,
        *,
        object_store: ObjectStore | None,
    ) -> None:
        """Bind the queue to ``session``, the resolver ``planner``, the ``clock`` and the ``object_store`` for summaries."""
        self._session = session
        self._planner = planner
        self._leased = LeasedQueue(session, ResolutionTask)
        self._clock = clock
        self._object_store = object_store
        self._excerpts = ExcerptBundleReader(object_store)

    def enqueue(self, candidate_id: UUID, model: str, text_hash: str) -> bool:
        """Queue ``candidate_id`` at ``text_hash``; return whether an open task now carries that hash.

        A candidate that a completed task already resolved at this hash is not queued again. A changed hash queues the
        candidate again, so the resolver reselects its representative in the same write.
        """
        if self._resolved_at(candidate_id, text_hash):
            self._retire_pending(candidate_id)
            return False
        return self._upsert_open(candidate_id, model, text_hash)

    def enqueue_all(self, model: str) -> int:
        """Enqueue every candidate that has a canonical-locale vector of ``model``; return how many were queued."""
        rows = self._session.execute(
            select(CandidateEmbedding.candidate_id, CandidateEmbedding.text_hash).where(
                CandidateEmbedding.model == model, CandidateEmbedding.locale == CANONICAL_LOCALE
            )
        ).all()
        return sum(self.enqueue(candidate_id, model, text_hash) for candidate_id, text_hash in rows)

    def claim(self, api_key_id: UUID, limit: int) -> ResolutionClaimResponse:
        """Lease up to ``limit`` candidates to ``api_key_id``; an ambiguous one comes back as a packet, the rest settle."""
        now = self._clock()
        tasks = self._leased.claim(api_key_id, now, limit, scope=_CANDIDATE_SCOPE)
        resolver_pass = ResolutionPass(self._session, self._planner, now)
        items = [item for task in tasks if (item := self._serve(task, resolver_pass)) is not None]
        resolver_pass.close()
        return ResolutionClaimResponse(items=items)

    def complete(self, api_key_id: UUID, items: Sequence[ResolutionCompleteItem]) -> ResolutionCompleteResponse:
        """Settle the verdicts ``api_key_id`` posts; each item is applied or rejected, and a rejection changes nothing."""
        resolver_pass = ResolutionPass(self._session, self._planner, self._clock())
        results = [self._settle(api_key_id, item, resolver_pass) for item in items]
        resolver_pass.close()
        self._session.flush()
        return ResolutionCompleteResponse(items=results)

    def summary(self) -> ResolutionSummaryResponse:
        """Count the candidate tasks by status, and the pending ones that are ready to lease now."""
        now = self._clock()
        counts = self._session.execute(
            select(
                func.count().filter(ResolutionTask.status == WorkTaskStatus.PENDING),
                func.count().filter(ResolutionTask.status == WorkTaskStatus.CLAIMED),
                func.count().filter(ResolutionTask.status == WorkTaskStatus.COMPLETED),
                func.count().filter(ResolutionTask.status == WorkTaskStatus.FAILED),
                func.count().filter(*ready_clause(ResolutionTask, now)),
            ).where(*_CANDIDATE_SCOPE)
        ).one()
        pending, claimed, completed, failed, ready = counts
        return ResolutionSummaryResponse(
            pending=pending, claimed=claimed, completed=completed, failed=failed, ready=ready
        )

    def enqueue_summary(self, document_id: UUID) -> bool:
        """Queue a summary of ``document_id`` when its packet hash differs from the stored one; return whether an open summary carries that hash.

        An unchanged packet, and a packet that a summary task already settled, queue nothing and write nothing.
        """
        target = self._summary_target(document_id)
        if target is None:
            return False
        candidate_id, input_hash = target
        return self._upsert_open(candidate_id, SUMMARY_ORIGIN, input_hash, ResolutionTaskKind.SUMMARY)

    def claim_summaries(self, api_key_id: UUID, limit: int) -> ResolutionSummaryClaimResponse:
        """Lease up to ``limit`` summary tasks to ``api_key_id``; each one whose document still needs a summary comes back with its excerpts."""
        now = self._clock()
        tasks = self._leased.claim(api_key_id, now, limit, scope=_SUMMARY_SCOPE)
        items = [item for task in tasks if (item := self._serve_summary(task)) is not None]
        return ResolutionSummaryClaimResponse(items=items)

    def complete_summaries(self, api_key_id: UUID, items: Sequence[SummaryCompleteItem]) -> ResolutionCompleteResponse:
        """Settle the summary results ``api_key_id`` posts; a current summary is stored in one write, and a blocked one fails its task."""
        now = self._clock()
        results = [self._settle_summary(api_key_id, item, now) for item in items]
        self._session.flush()
        return ResolutionCompleteResponse(items=results)

    def _summary_target(self, document_id: UUID) -> tuple[UUID, str] | None:
        """Return the representative candidate and packet hash to queue for ``document_id``, or ``None`` when nothing is due."""
        document = self._session.get(Document, document_id)
        if document is None or document.representative_candidate_id is None:
            return None
        due = self._due_summary(document)
        if due is None or self._summary_settled_at(document.representative_candidate_id, due.input_hash):
            return None
        return document.representative_candidate_id, due.input_hash

    def _serve_summary(self, task: ResolutionTask) -> ClaimedSummaryTask | None:
        """Return the packet of the summary ``task``, or settle the task when its document has no summary due."""
        document = self._summary_document(task)
        if document is None:
            fail_task(task, NO_DOCUMENT, FailureKind.PERMANENT, self._clock())
            return None
        due = self._due_summary(document)
        if due is None:
            complete_task(task)
            return None
        task.text_hash = due.input_hash
        assert task.lease_expires_at is not None
        return ClaimedSummaryTask(
            task_id=task.id,
            document_id=document.id,
            input_hash=due.input_hash,
            lease_expires_at=task.lease_expires_at,
            excerpts=list(due.excerpts),
        )

    def _due_summary(self, document: Document) -> SummaryPacket | None:
        """Return the packet of ``document`` when its excerpts hash differently from the stored summary, else ``None``."""
        built = build_summary_packet(member_excerpts(self._session, self._excerpts, document.id))
        if built is None or built.input_hash == document.summary_input_hash:
            return None
        return built

    def _settle_summary(self, api_key_id: UUID, item: SummaryCompleteItem, now: datetime) -> ResolutionItemResult:
        """Check the claim and the lease of the summary task, then apply its result; a rejection changes nothing."""
        try:
            task = self._claimed_task(item.task_id, api_key_id, now)
        except ClaimRefused as refusal:
            return _rejected(item.task_id, str(refusal))
        if task.kind != ResolutionTaskKind.SUMMARY:
            return _rejected(item.task_id, NOT_A_SUMMARY)
        return self._apply_summary(task, item.result)

    def _claimed_task(self, task_id: UUID, api_key_id: UUID, now: datetime) -> ResolutionTask:
        """Return the task of ``task_id`` when ``api_key_id`` holds it under a lease that runs at ``now``; refuse it otherwise."""
        task = self._leased.owned(task_id, api_key_id)
        if task is None:
            raise ClaimRefused(NOT_OWNED)
        if not _lease_is_live(task, now):
            raise ClaimRefused(LEASE_EXPIRED)
        return task

    def _apply_summary(self, task: ResolutionTask, result: SummaryText | SummaryBlocked) -> ResolutionItemResult:
        """Route a summary result to its write: a blocked result fails the task, and a text is stored when its inputs are current."""
        match result:
            case SummaryBlocked():
                return self._block_summary(task, result.reason)
            case SummaryText():
                return self._store_summary(task, result.text)

    def _block_summary(self, task: ResolutionTask, reason: str) -> ResolutionItemResult:
        """Fail ``task`` as blocked for ``reason``; the document keeps its current text and no summary is written."""
        fail_task(task, f"blocked: {reason}", FailureKind.PERMANENT, self._clock())
        return ResolutionItemResult(task_id=task.id, outcome=ResolutionVerdictOutcome.APPLIED)

    def _store_summary(self, task: ResolutionTask, text: str) -> ResolutionItemResult:
        """Write ``text`` as the summary when the document's packet still hashes to the claimed one, then complete ``task``."""
        document = self._locked_summary_document(task)
        if document is None:
            return _rejected(task.id, NO_DOCUMENT)
        if self._current_summary_hash(document) != task.text_hash:
            return _rejected(task.id, STALE_INPUT)
        written = write_summary(
            self._object_store, document, SummaryWrite(text=text, origin=SUMMARY_ORIGIN, input_hash=task.text_hash)
        )
        complete_task(task)
        if written:
            self._session.flush()
            DocumentEnqueuer(self._session, object_store=self._object_store).enqueue_document(document.id)
        return ResolutionItemResult(task_id=task.id, outcome=ResolutionVerdictOutcome.APPLIED)

    def _summary_document(self, task: ResolutionTask) -> Document | None:
        """Return the document that the summary ``task`` writes: the one whose representative is the task's candidate."""
        return self._session.scalar(select(Document).where(Document.representative_candidate_id == task.candidate_id))

    def _locked_summary_document(self, task: ResolutionTask) -> Document | None:
        """Return the summary document of ``task`` with its row locked until the transaction ends.

        A member that joins after the hash check waits for the lock, so the summary is never written after an unseen change.
        """
        found = self._summary_document(task)
        return None if found is None else load_document_for_update(self._session, found.id)

    def _current_summary_hash(self, document: Document) -> str | None:
        """Return the hash that the current excerpts of ``document`` give, or ``None`` when none is usable."""
        built = build_summary_packet(member_excerpts(self._session, self._excerpts, document.id))
        return None if built is None else built.input_hash

    def _summary_settled_at(self, candidate_id: UUID, text_hash: str) -> bool:
        """Return whether a summary task of ``candidate_id`` already completed or failed at ``text_hash``."""
        stmt = select(
            exists().where(
                ResolutionTask.candidate_id == candidate_id,
                ResolutionTask.kind == ResolutionTaskKind.SUMMARY,
                ResolutionTask.text_hash == text_hash,
                ResolutionTask.status.in_((WorkTaskStatus.COMPLETED, WorkTaskStatus.FAILED)),
            )
        )
        return bool(self._session.scalar(stmt))

    def _serve(self, task: ResolutionTask, resolver_pass: ResolutionPass) -> ClaimedResolutionTask | None:
        """Return the packet of ``task``, or settle the task on its own when the resolver decides without a verdict."""
        try:
            plan = self._planner.plan(self._session, task.candidate_id)
        except CandidateRejected as error:
            fail_task(task, str(error), FailureKind.PERMANENT, resolver_pass.now)
            return None
        if isinstance(plan.outcome, Adjudicate):
            return self._packet_item(task, plan.identity.source_title, plan.outcome.packet)
        resolver_pass.apply(plan)
        self._complete(task)
        return None

    def _packet_item(self, task: ResolutionTask, title: str, packet: AdjudicationPacket) -> ClaimedResolutionTask:
        """Return the claim item of ``task``: its title and the documents of ``packet``, under the task's lease."""
        assert task.lease_expires_at is not None
        documents = [
            PacketDocument(
                document_id=entry.document_id,
                title_i18n=self._title_of(entry.document_id),
                raw_score=entry.raw_score,
                confidence=entry.confidence,
            )
            for entry in packet.documents
        ]
        return ClaimedResolutionTask(
            task_id=task.id,
            candidate_id=task.candidate_id,
            title=title,
            lease_expires_at=task.lease_expires_at,
            documents=documents,
        )

    def _title_of(self, document_id: UUID) -> dict[str, str]:
        """Return the titles of the document ``document_id``; a missing document has none."""
        document = self._session.get(Document, document_id)
        return {} if document is None else dict(document.title_i18n)

    def _settle(
        self, api_key_id: UUID, item: ResolutionCompleteItem, resolver_pass: ResolutionPass
    ) -> ResolutionItemResult:
        """Validate, check the lease and the packet, then write the verdict. A rejection leaves every row as it was."""
        try:
            verdict = VERDICT_ADAPTER.validate_python(item.verdict)
        except ValidationError:
            return _rejected(item.task_id, INVALID_VERDICT)
        try:
            task = self._claimed_task(item.task_id, api_key_id, resolver_pass.now)
            plan = self._verdict_plan(task, verdict)
        except (ClaimRefused, VerdictRefused, CandidateRejected) as error:
            return _rejected(item.task_id, str(error))
        resolver_pass.apply(plan, adjudication=item.verdict)
        self._complete(task)
        return ResolutionItemResult(task_id=task.id, outcome=ResolutionVerdictOutcome.APPLIED)

    def _complete(self, task: ResolutionTask) -> None:
        """Complete ``task`` and queue its candidate again when the text moved during the lease."""
        complete_task(task)
        self._requeue_if_text_moved(task)

    def _requeue_if_text_moved(self, task: ResolutionTask) -> None:
        """Queue the candidate again when its stored vector moved past the hash that the settled task resolved.

        A text change during the lease leaves the claimed task alone, so the settle step compares the stored hash with
        the one the task resolved, and queues the candidate at the stored hash when they differ.
        """
        self._session.flush()
        current = self._session.scalar(
            select(CandidateEmbedding.text_hash).where(
                CandidateEmbedding.candidate_id == task.candidate_id,
                CandidateEmbedding.model == task.model,
                CandidateEmbedding.locale == CANONICAL_LOCALE,
            )
        )
        if current is not None and current != task.text_hash:
            self.enqueue(task.candidate_id, task.model, current)

    def _verdict_plan(
        self, task: ResolutionTask, verdict: AcceptVerdict | NewVerdict | AbstainVerdict
    ) -> ResolutionPlan:
        """Return the plan that writes ``verdict`` for the candidate of ``task``; refuse what the packet does not support."""
        plan = self._planner.plan(self._session, task.candidate_id)
        return ResolutionPlan(
            candidate_id=plan.candidate_id,
            identity=plan.identity,
            raw_score=plan.raw_score,
            outcome=_outcome_of(verdict, plan),
        )

    def _resolved_at(self, candidate_id: UUID, text_hash: str) -> bool:
        """Return whether a completed task already resolved ``candidate_id`` at ``text_hash``."""
        stmt = select(
            exists().where(
                *_candidate_task(candidate_id),
                ResolutionTask.status == WorkTaskStatus.COMPLETED,
                ResolutionTask.text_hash == text_hash,
            )
        )
        return bool(self._session.scalar(stmt))

    def _retire_pending(self, candidate_id: UUID) -> None:
        """Delete the pending task of ``candidate_id``, which a resolution at the current hash makes unnecessary."""
        self._session.execute(
            delete(ResolutionTask).where(
                *_candidate_task(candidate_id), ResolutionTask.status == WorkTaskStatus.PENDING
            )
        )

    def _upsert_open(
        self, candidate_id: UUID, model: str, text_hash: str, kind: ResolutionTaskKind = ResolutionTaskKind.CANDIDATE
    ) -> bool:
        """Insert the open task of ``kind`` for ``candidate_id``, or move a pending one to ``text_hash``; a claimed one stays."""
        insert = pg_insert(ResolutionTask).values(
            id=uuid4(),
            candidate_id=candidate_id,
            kind=kind,
            model=model,
            locale=CANONICAL_LOCALE,
            text_hash=text_hash,
            status=WorkTaskStatus.PENDING,
            priority=DEFAULT_PRIORITY,
            phase=1,
        )
        upsert = insert.on_conflict_do_update(
            index_elements=[ResolutionTask.candidate_id, ResolutionTask.kind],
            index_where=OPEN_TASK_PREDICATE,
            set_={"text_hash": insert.excluded.text_hash, "updated_at": func.now()},
            where=(ResolutionTask.status == WorkTaskStatus.PENDING)
            & (ResolutionTask.text_hash != insert.excluded.text_hash),
        )
        return self._session.execute(upsert.returning(ResolutionTask.id)).first() is not None


def _outcome_of(verdict: AcceptVerdict | NewVerdict | AbstainVerdict, plan: ResolutionPlan) -> Outcome:
    """Return the outcome that ``verdict`` gives the candidate of ``plan``; refuse a verdict the packet does not support."""
    if not isinstance(plan.outcome, Adjudicate):
        raise VerdictRefused(NO_PACKET)
    match verdict:
        case AcceptVerdict():
            return _join_packet_document(verdict.document_id, plan.outcome.packet)
        case NewVerdict() | AbstainVerdict():
            return Create()


def _join_packet_document(document_id: UUID, packet: AdjudicationPacket) -> Join:
    """Return the join to ``document_id``, which must be one of the documents of ``packet``."""
    entry = next((entry for entry in packet.documents if entry.document_id == document_id), None)
    if entry is None:
        raise VerdictRefused(OUTSIDE_PACKET)
    return Join(target_id=entry.document_id, method=AssignmentMethod.ADJUDICATED, confidence=entry.confidence)


def _lease_is_live(task: ResolutionTask, now: datetime) -> bool:
    """Return whether the lease of ``task`` still runs at ``now``."""
    return task.lease_expires_at is not None and task.lease_expires_at > now


def _rejected(task_id: UUID, reason: str) -> ResolutionItemResult:
    """Return the result of a verdict that changed nothing, with its reason."""
    return ResolutionItemResult(task_id=task_id, outcome=ResolutionVerdictOutcome.REJECTED, reason=reason)
