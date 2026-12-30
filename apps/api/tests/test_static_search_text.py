"""Search text in R2 (chapter S5): a refresh writes the blob and its pointer, and the embed read path reads the blob."""

from __future__ import annotations

import hashlib
import json

import pytest
from app.config import settings
from app.features.search.domain.hashing import content_hash
from app.features.search.repositories.embedding import EmbeddingRepository
from app.features.search.repositories.search import SearchTextRepository
from app.features.search.services.enqueue import EmbeddingEnqueuer
from app.features.search.services.search import RefreshStatus, SearchTextService
from app.shared.object_store import ObjectStoreUnavailableError
from sqlalchemy import text as sql_text
from sqlalchemy.orm import Session

from search_support import BundleServingStore, make_candidate, make_mention, open_tasks

_ROW_SQL = sql_text(
    "SELECT text, text_storage_key, text_content_sha256, text_size_bytes, "
    "tsv_native::text, tsv_simple::text, content_hash "
    "FROM candidate_search_text WHERE candidate_id = :candidate_id AND locale = 'de'"
)


class ScriptedStore(BundleServingStore):
    """A store that counts its puts and refuses them while ``refusing`` is set, as a spent cap does."""

    def __init__(self) -> None:
        """Start empty, with no put yet and puts accepted."""
        super().__init__()
        self.puts = 0
        self.refusing = False

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Store the object, or raise ``ObjectStoreUnavailableError`` while refusing."""
        if self.refusing:
            raise ObjectStoreUnavailableError("monthly cap reached")
        self.puts += 1
        super().put(key, data, content_type)


def _service(session: Session, store: ScriptedStore) -> SearchTextService:
    """Return the search text service over ``session`` that writes its blobs to ``store``."""
    repository = SearchTextRepository(session)
    return SearchTextService(repository, EmbeddingEnqueuer(session, settings.embedding_model), store)


def _row(session: Session, candidate_id: object) -> object:
    """Return the German search row of ``candidate_id`` as a plain row, not an ORM object."""
    return session.execute(_ROW_SQL, {"candidate_id": candidate_id}).one()


def test_search_refresh_writes_blob_and_tsv_and_embed_reads_text(db_session: Session) -> None:
    """A refresh writes the blob, the pointer and the tsvectors; the embed read path returns the blob's text."""
    store = ScriptedStore()
    candidate = make_candidate(db_session)
    make_mention(db_session, candidate, "Elterngeld beantragen", score=0.9)

    result = _service(db_session, store).refresh(candidate.id)

    row = _row(db_session, candidate.id)
    blob = store.get(row.text_storage_key)
    text = json.loads(blob)["text"]
    assert result.status is RefreshStatus.WRITTEN
    assert row.text_storage_key == f"search/v1/{candidate.id}/de/{row.text_content_sha256}.json"
    assert row.text_content_sha256 == hashlib.sha256(blob).hexdigest()
    assert (row.text_size_bytes, json.loads(blob), row.content_hash) == (
        len(blob),
        {"text": text},
        content_hash(text),
    )
    tsv_matches = db_session.scalar(
        sql_text(
            "SELECT to_tsvector('simple', unaccent(:text))::text = tsv_simple::text "
            "FROM candidate_search_text WHERE candidate_id = :candidate_id AND locale = 'de'"
        ),
        {"text": text, "candidate_id": candidate.id},
    )
    assert tsv_matches is True
    db_session.execute(
        sql_text("UPDATE candidate_search_text SET text = 'column is not read' WHERE candidate_id = :candidate_id"),
        {"candidate_id": candidate.id},
    )
    repository = EmbeddingRepository(db_session, store)
    assert repository.texts_for(open_tasks(db_session))[(candidate.id, "de")].text == text
    assert repository.locked_text(candidate.id, "de").text == text


def test_unchanged_content_hash_makes_no_put(db_session: Session) -> None:
    """Refreshing an unchanged text puts nothing, so a repeated refresh costs no R2 write."""
    store = ScriptedStore()
    candidate = make_candidate(db_session)
    make_mention(db_session, candidate, "Elterngeld beantragen", score=0.9)
    service = _service(db_session, store)
    service.refresh(candidate.id)
    assert store.puts == 1

    result = service.refresh(candidate.id)

    assert (result.status, store.puts) == (RefreshStatus.UNCHANGED, 1)


def test_failed_put_leaves_search_row_unchanged(db_session: Session) -> None:
    """A put that raises leaves the row's previous pointer, text, tsvectors and hash in place."""
    store = ScriptedStore()
    candidate = make_candidate(db_session)
    make_mention(db_session, candidate, "Elterngeld beantragen", score=0.9)
    service = _service(db_session, store)
    service.refresh(candidate.id)
    before = _row(db_session, candidate.id)
    make_mention(db_session, candidate, "Bitte Geburtsurkunde mitbringen", score=0.8)
    store.refusing = True

    with pytest.raises(ObjectStoreUnavailableError):
        service.refresh(candidate.id)

    assert _row(db_session, candidate.id) == before
