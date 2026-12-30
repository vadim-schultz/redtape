"""The excerpt bundle key of the longest candidate fits its column (S12a)."""

from __future__ import annotations

import uuid

import pytest
from app.models.discovery import DiscoveryDocumentCandidate
from sqlalchemy import select
from sqlalchemy.exc import DataError
from sqlalchemy.orm import Session

from search_support import make_candidate

BUNDLE_PREFIX = "excerpt-bundle/v1/"
"""The kind and version that open every excerpt bundle key (``StaticContentStore.put_json``)."""
LONGEST_CANDIDATE_KEY = 200
"""The candidate key column is ``String(200)``, so this is the longest entity part of a bundle key."""
LONGEST_BUNDLE_KEY = len(BUNDLE_PREFIX) + 36 + 1 + LONGEST_CANDIDATE_KEY + 1 + 64 + len(".json")
"""325 characters: the prefix, the jurisdiction id, the candidate key, the SHA-256 and the extension."""


def _bundle_key(length: int) -> str:
    """Return a bundle key of exactly ``length`` characters with the real shape of one."""
    entity = f"{uuid.uuid4()}/"
    candidate_key = "k" * (length - len(BUNDLE_PREFIX) - len(entity) - 1 - 64 - len(".json"))
    return f"{BUNDLE_PREFIX}{entity}{candidate_key}/{'a' * 64}.json"


def test_the_longest_bundle_key_is_stored_and_read_back(db_session: Session) -> None:
    """Happy path: a candidate keeps a bundle key of the longest possible length."""
    row = make_candidate(db_session)
    key = _bundle_key(LONGEST_BUNDLE_KEY)

    row.excerpt_bundle_storage_key = key
    db_session.flush()
    db_session.expire(row)

    assert row.excerpt_bundle_storage_key == key


def test_a_key_past_the_widened_column_is_refused_and_nothing_is_written(db_session: Session) -> None:
    """Negative path: a key of 513 characters raises ``DataError``, and the stored pointer stays empty."""
    row = make_candidate(db_session)
    db_session.flush()

    with pytest.raises(DataError, match="value too long"), db_session.begin_nested():
        row.excerpt_bundle_storage_key = _bundle_key(513)

    stored = db_session.scalar(
        select(DiscoveryDocumentCandidate.excerpt_bundle_storage_key).where(DiscoveryDocumentCandidate.id == row.id)
    )
    assert stored is None
