"""Aliases stay out of candidate search text: adding one leaves the candidate's text hash and refresh outcome unchanged."""

from __future__ import annotations

from app.features.search.domain.results import RefreshStatus
from app.models.resolution import DocumentAlias
from app.models.search import CANONICAL_LOCALE
from app.models.search import CandidateSearchText as SearchText
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document
from search_support import search_service


def _stored_hash(session: Session, candidate_id: object) -> str | None:
    """Return the stored content hash of the candidate's canonical search text, read without the identity map."""
    stmt = select(SearchText.content_hash).where(
        SearchText.candidate_id == candidate_id, SearchText.locale == CANONICAL_LOCALE
    )
    return session.scalar(stmt)


def test_adding_an_alias_leaves_candidate_text_hash_unchanged(db_session: Session) -> None:
    """A candidate whose document gains the alias "Passport" keeps its text hash, and its refresh writes nothing."""
    scene = Scene(db_session)
    candidate = scene.candidate("reisepass-antrag", title={"de": "Reisepass beantragen"})
    search_service(db_session).refresh(candidate.id)
    hash_before = _stored_hash(db_session, candidate.id)
    document = resolved_document(db_session, scene, "reisepass", [candidate])
    db_session.add(
        DocumentAlias(
            document_id=document.id,
            locale="en",
            text="Passport",
            normalized_text="passport",
            source="test",
            confidence=1.0,
        )
    )
    db_session.flush()

    result = search_service(db_session).refresh(candidate.id)

    assert db_session.scalar(select(func.count()).select_from(DocumentAlias)) == 1
    assert result.status is RefreshStatus.UNCHANGED
    assert _stored_hash(db_session, candidate.id) == hash_before
