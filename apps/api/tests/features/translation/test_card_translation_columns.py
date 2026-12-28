"""Card text columns of ``candidate_translation``: a machine write fills them, and a human row keeps its text."""

from __future__ import annotations

from app.features.discovery.services.page_reads import ProcedurePageReads
from app.features.translation.services.translation import TranslationCompletion
from app.models.api_key import ApiKey
from app.models.discovery import DiscoveryDocumentCandidate
from app.models.translation import CandidateTranslation, TranslationTask
from app.schema.translation.machine import TranslationCompleteItem, TranslationItemResult, TranslationOutcome
from app.shared.object_store import ObjectStore
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from search_support import BundleServingStore, search_store
from translation_support import NOW, claimed_by, complete_item, human_row, make_key, queued_task


class UntouchableStore(BundleServingStore):
    """A store that fails the test when a write reaches it; its reads fall back to the shared bundles."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Fail: a refused item must not write an object."""
        raise AssertionError(f"put of {key}")


def _claimed(session: Session) -> tuple[DiscoveryDocumentCandidate, TranslationTask, ApiKey]:
    candidate, task = queued_task(session, "en")
    key = make_key(session)
    claimed_by(session, task, key)
    return candidate, task, key


def _complete(
    session: Session, key: ApiKey, item: TranslationCompleteItem, store: ObjectStore
) -> TranslationItemResult:
    pages = ProcedurePageReads.for_session(session)
    completion = TranslationCompletion(session, store, clock=lambda: NOW, pages=pages)
    (result,) = completion.complete(key.id, [item])
    return result


def _card_text(session: Session) -> tuple[str | None, str | None]:
    """Return the title and description columns of the translation row in the session."""
    row = session.execute(select(CandidateTranslation.title, CandidateTranslation.description)).one()
    return row.title, row.description


def test_translation_write_stores_title_and_description_columns(db_session: Session) -> None:
    _, task, key = _claimed(db_session)

    result = _complete(db_session, key, complete_item(task, db_session), search_store())

    assert result.outcome is TranslationOutcome.STORED
    assert _card_text(db_session) == ("Child benefit application", "Please bring your ID")


def test_human_row_is_not_overwritten_by_a_machine_write(db_session: Session) -> None:
    candidate, task, key = _claimed(db_session)
    human_row(db_session, candidate, "en")
    db_session.execute(
        update(CandidateTranslation).values(title="Menschlicher Titel", description="Menschliche Beschreibung")
    )

    result = _complete(db_session, key, complete_item(task, db_session), UntouchableStore())

    assert (result.outcome, result.reason) == (TranslationOutcome.REJECTED, "human_exists")
    assert _card_text(db_session) == ("Menschlicher Titel", "Menschliche Beschreibung")
