"""The worker's evidence unit: a claimed evidence task has no title and is keyed by the hash of its German text (L4b)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from discovery_ingest.translation.glossary import Glossary
from discovery_ingest.translation.units import TranslationUnit
from discovery_ingest.translation.validate import validate_unit
from discovery_ingest.translation_models import ClaimedTranslationTask
from pydantic import ValidationError

EVIDENCE_HASH = "a" * 64
GERMAN_TEXT = "Bitte Ausweis mitbringen"
ENGLISH_TEXT = "Please bring your ID"
KEY = "evidence"


def _claim(**subject: object) -> dict[str, object]:
    """Return the wire body of one claimed task, with the subject fields ``subject`` given."""
    return {
        "task_id": uuid4(),
        "locale": "en",
        "title": "",
        "description": GERMAN_TEXT,
        "source_hash": EVIDENCE_HASH,
        "lease_expires_at": datetime(2026, 12, 14, 12, 0, tzinfo=UTC),
        **subject,
    }


def test_claimed_evidence_task_is_a_unit_with_no_title() -> None:
    """Happy path: a claim that names an evidence text parses with its hash, an empty title and the German text."""
    task = ClaimedTranslationTask.model_validate(_claim(evidence_sha256=EVIDENCE_HASH))

    assert (task.evidence_sha256, task.candidate_id, task.document_id, task.title, task.description) == (
        EVIDENCE_HASH,
        None,
        None,
        "",
        GERMAN_TEXT,
    )


def test_claim_naming_a_candidate_and_an_evidence_text_is_refused() -> None:
    """Negative path: a claim that names both a candidate and an evidence text is refused, and a candidate alone parses.

    The positive anchor is the candidate-only claim: it parses, so the refusal of the two-subject claim is not a silent
    failure of the wire model.
    """
    assert ClaimedTranslationTask.model_validate(_claim(candidate_id=uuid4())).candidate_id is not None

    with pytest.raises(ValidationError, match="exactly one subject"):
        ClaimedTranslationTask.model_validate(_claim(candidate_id=uuid4(), evidence_sha256=EVIDENCE_HASH))


def test_evidence_unit_with_a_faithful_translation_passes_validation() -> None:
    """Characterization, no production change: an evidence unit with an empty title validates a faithful description."""
    findings = validate_unit(
        TranslationUnit(KEY, "", GERMAN_TEXT), TranslationUnit(KEY, "", ENGLISH_TEXT), Glossary()
    )

    assert findings == []


def test_evidence_unit_refuses_an_invented_title() -> None:
    """Characterization, no production change: a title invented for an evidence unit with no title is a finding."""
    findings = validate_unit(
        TranslationUnit(KEY, "", GERMAN_TEXT), TranslationUnit(KEY, "Invented", ENGLISH_TEXT), Glossary()
    )

    assert [(finding.field, finding.check) for finding in findings] == [("title", "non_empty")]
