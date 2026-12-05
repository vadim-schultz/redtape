"""The replies of a document read as values: the stored page a read resolves to, and the reply it answers with."""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple

from app.features.candidates.domain.etag import etag_of
from app.schema.candidate.document_translation import DocumentTranslationRead


class StoredPage(NamedTuple):
    """An index row that points at an object: the artifact it was checked against, the object's key and its hash."""

    artifact_sha256: str
    storage_key: str
    content_sha256: str


@dataclass(frozen=True, slots=True)
class DocumentReply:
    """What to answer: the entity tag and the blocks (``None`` when the client copy is current)."""

    etag: str
    body: DocumentTranslationRead | None


def reply_etag(content_sha256: str, stale: bool) -> str:
    """Derive the tag from the content hash, and from the stale flag too: it is in the body but not in the content."""
    return etag_of(f"{content_sha256}.stale" if stale else content_sha256)
