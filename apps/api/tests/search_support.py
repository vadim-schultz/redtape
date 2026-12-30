"""Builders shared by the search-text tests: a candidate with mentions on a real database."""

from __future__ import annotations

import uuid

import pytest
from app.config import settings
from app.features.documents.services.static_text import StaticTextReader
from app.features.search.repositories.search import SearchTextBlob
from app.features.search.services.search import SearchTextService
from app.models.discovery import (
    CatalogueService,
    DiscoveryCandidateMention,
    DiscoveryDocumentCandidate,
    DiscoveryMentionRole,
)
from app.models.document import Document
from app.models.search import CandidateEmbedding, CandidateSearchText, EmbeddingTask
from app.shared.object_store import InMemoryObjectStore, ObjectNotFoundError, ObjectStore
from app.shared.object_store import provider as object_store_provider
from app.shared.static_content import StaticContentPointer, StaticContentStore
from sqlalchemy import select
from sqlalchemy.orm import Session

from discovery_support import _catalogue
from excerpt_bundle_support import remember_text, write_bundle


def make_candidate(session: Session, title: str = "Kindergeldantrag") -> DiscoveryDocumentCandidate:
    """Add a candidate titled ``title`` in a fresh jurisdiction."""
    catalogue = _catalogue(session, external_id=f"svc-{uuid.uuid4().hex[:8]}")
    row = DiscoveryDocumentCandidate(
        jurisdiction_id=catalogue.jurisdiction_id, key=uuid.uuid4().hex, title_i18n={"de": title} if title else {}
    )
    session.add(row)
    session.flush()
    return row


def make_mention(
    session: Session, candidate: DiscoveryDocumentCandidate, excerpt: str, score: float | None = None
) -> DiscoveryCandidateMention:
    """Add a mention of ``candidate`` with ``excerpt`` and a direct category confidence of ``score``."""
    catalogue = session.scalars(select(CatalogueService)).first()
    assert catalogue is not None
    mention = DiscoveryCandidateMention(
        candidate_id=candidate.id,
        catalogue_service_id=catalogue.id,
        role=DiscoveryMentionRole.REQUIRED,
        source_field=f"details[{uuid.uuid4().hex[:6]}]",
        extractor="test",
        extractor_version="1",
        direct_category_confidence=score,
    )
    session.add(mention)
    session.flush()
    remember_text(mention.id, excerpt)
    write_bundle(search_store(), session, candidate)
    return mention


_STORE = InMemoryObjectStore()


class BundleServingStore(InMemoryObjectStore):
    """An in-memory store that also serves the bundles the tests seed into the shared store.

    A translation completion or enqueue reads the excerpt bundle of a candidate to hash its unit, so the stores the tests
    hand to the app serve those reads. A key the store does not hold falls back to the shared store; writes stay here.
    """

    def get(self, key: str) -> bytes:
        """Return the bytes at ``key`` from this store, else from the shared store where the bundles are seeded."""
        try:
            return super().get(key)
        except ObjectNotFoundError:
            return search_store().get(key)


def search_store() -> InMemoryObjectStore:
    """Return the one in-memory store the search helpers write blobs to and the embedding readers read them from.

    Keys are content-addressed and candidate ids are fresh per test, so one store serves every test and no R2 call is
    made (INV-8). Sharing it lets a test write with one session and read with another.
    """
    return _STORE


@pytest.fixture
def search_route_store(monkeypatch: pytest.MonkeyPatch) -> InMemoryObjectStore:
    """Serve the discovery routes the shared search store, so a route reads the blobs the test wrote (no R2 call)."""
    store = search_store()
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: store)
    return store


def search_service(session: Session) -> SearchTextService:
    """Return the service as the hooks build it, over the shared in-memory object store (no R2 call)."""
    return SearchTextService.for_session(session, search_store())


def open_tasks(session: Session) -> list[EmbeddingTask]:
    """Return every embedding task, oldest first."""
    return list(session.scalars(select(EmbeddingTask).order_by(EmbeddingTask.created_at, EmbeddingTask.id)))


def embed(session: Session, candidate: DiscoveryDocumentCandidate, text_hash: str, locale: str = "de") -> None:
    """Store an embedding of ``candidate`` for the configured model and ``locale`` at ``text_hash``."""
    session.add(
        CandidateEmbedding(
            candidate_id=candidate.id,
            model=settings.embedding_model,
            locale=locale,
            dim=settings.embedding_dim,
            text_hash=text_hash,
            embedding=[0.0] * settings.embedding_dim,
        )
    )
    session.flush()


def description_texts(document: Document) -> dict[str, str]:
    """Return the description map that ``document`` serves, read through its pointer from the shared search store."""
    return StaticTextReader(search_store()).description_of(document)


def blob_text(row: CandidateSearchText, store: ObjectStore | None = None) -> str:
    """Return the text that the blob of a search row holds; the row keeps no text column (S14).

    Reads the shared search store unless ``store`` names the store the test wrote to.
    """
    assert row.text_storage_key is not None
    assert row.text_content_sha256 is not None
    assert row.text_size_bytes is not None
    pointer = StaticContentPointer(row.text_storage_key, row.text_content_sha256, row.text_size_bytes)
    blobs = StaticContentStore(search_store() if store is None else store)
    return SearchTextBlob.model_validate_json(blobs.get_bytes(pointer)).text
