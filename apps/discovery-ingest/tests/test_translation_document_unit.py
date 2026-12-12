"""The worker's claim model reads a document unit: the claimed task names its document, not a candidate."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from discovery_ingest.translation_models import ClaimedTranslationTask
from pydantic import ValidationError

LEASE_EXPIRES = datetime(2026, 1, 1, 12, 5, tzinfo=UTC)
SUMMARY_HASH = "a" * 64


def _claim(**subject: UUID) -> dict[str, object]:
    """Return the wire fields of one claimed task for ``subject`` (a candidate id or a document id)."""
    return {
        "task_id": uuid4(),
        "locale": "en",
        "title": "Reisepass",
        "description": "Der Antrag auf einen Reisepass kostet 45 Euro.",
        "source_hash": SUMMARY_HASH,
        "lease_expires_at": LEASE_EXPIRES,
        **subject,
    }


def test_document_claim_parses_and_names_its_document() -> None:
    """Happy path: a claim whose subject is a document parses, keeps the document id and has no candidate."""
    document_id = uuid4()

    item = ClaimedTranslationTask.model_validate(_claim(document_id=document_id))

    assert (item.document_id, item.candidate_id) == (document_id, None)
    assert item.description == "Der Antrag auf einen Reisepass kostet 45 Euro."


def test_claim_naming_a_candidate_and_a_document_is_refused() -> None:
    """Negative path: a claim with two subjects is refused. The candidate-only claim is the positive anchor."""
    candidate_id, document_id = uuid4(), uuid4()
    assert ClaimedTranslationTask.model_validate(_claim(candidate_id=candidate_id)).candidate_id == candidate_id

    with pytest.raises(ValidationError):
        ClaimedTranslationTask.model_validate(_claim(candidate_id=candidate_id, document_id=document_id))
