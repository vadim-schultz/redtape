"""Item registry tables: a registry document, its service keys, entries, link decision and link (D1, step 1)."""

from __future__ import annotations

import hashlib
import uuid

import pytest
from app.models.discovery import CatalogueService, DiscoverySource
from app.models.document import Document
from app.models.items import DocumentServiceKey, EntryDecision, EntryLink, ServiceRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

ENTRY_TEXT = "Personalausweis oder Reisepass"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.fixture
def country(db_session: Session) -> Jurisdiction:
    """Return a country jurisdiction with a unique code."""
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, name_i18n={"de": "Testland"}, code=f"T{uuid.uuid4().hex[:8]}")
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture
def service(db_session: Session, country: Jurisdiction) -> CatalogueService:
    """Return one PVOG catalogue row in the test country."""
    row = CatalogueService(
        source=DiscoverySource.PVOG,
        external_id=f"pvog:{uuid.uuid4().hex[:8]}",
        jurisdiction_id=country.id,
        title_i18n={"de": "Wohnsitz anmelden"},
        pipeline_stage="T0",
    )
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture
def registry_item(db_session: Session, country: Jurisdiction) -> Document:
    """Return one registry document, a task filed under the country jurisdiction."""
    row = Document(
        jurisdiction_id=country.id,
        slug=f"item-wohnsitz-anmelden-{uuid.uuid4().hex[:8]}",
        title_i18n={"de": "Wohnsitz anmelden"},
        origin=DocumentOrigin.REGISTRY,
        item_kind="task",
    )
    db_session.add(row)
    db_session.flush()
    return row


def test_registry_rows_round_trip(
    db_session: Session, service: CatalogueService, registry_item: Document
) -> None:
    """Happy path: a registry document, a key with an item, a key with no item, an entry, a decision and a link persist."""
    text_hash = _sha(ENTRY_TEXT)
    requirement = ServiceRequirement(
        catalogue_service_id=service.id,
        position=0,
        entry_kind="requirement",
        text=ENTRY_TEXT,
        text_sha256=text_hash,
    )
    db_session.add_all(
        [
            DocumentServiceKey(leika_key="99115005104000", document_id=registry_item.id),
            DocumentServiceKey(leika_key="99115005000000", document_id=None),
            requirement,
            EntryDecision(
                text_sha256=text_hash,
                linker_version="probe-1",
                candidates_sha256=_sha("candidates"),
                outcome="decided",
                attempts=1,
            ),
            EntryLink(
                text_sha256=text_hash,
                document_id=registry_item.id,
                finder_model="finder",
                confirmer_model="confirmer",
            ),
        ]
    )
    db_session.flush()
    db_session.expire_all()

    stored = db_session.get(Document, registry_item.id)
    assert stored is not None
    assert (stored.origin, stored.item_kind) == (DocumentOrigin.REGISTRY, "task")
    assert db_session.get(DocumentServiceKey, "99115005000000").document_id is None
    assert db_session.get(DocumentServiceKey, "99115005104000").document_id == registry_item.id
    assert db_session.get(ServiceRequirement, requirement.id).text == ENTRY_TEXT
    assert db_session.get(EntryDecision, text_hash).outcome == "decided"


def test_duplicate_key_position_or_decision_is_refused(
    db_session: Session, service: CatalogueService, registry_item: Document
) -> None:
    """Negative path: a second key, a second entry position and a second decision for one text each raise IntegrityError."""
    text_hash = _sha(ENTRY_TEXT)
    db_session.add_all(
        [
            DocumentServiceKey(leika_key="99115005104000", document_id=registry_item.id),
            ServiceRequirement(
                catalogue_service_id=service.id, position=0, entry_kind="form", text=ENTRY_TEXT, text_sha256=text_hash
            ),
            EntryDecision(
                text_sha256=text_hash, linker_version="probe-1", candidates_sha256=_sha("c"), outcome="decided"
            ),
        ]
    )
    db_session.flush()
    duplicates = [
        DocumentServiceKey(leika_key="99115005104000", document_id=None),
        ServiceRequirement(
            catalogue_service_id=service.id, position=0, entry_kind="form", text="Anderer Text", text_sha256=_sha("x")
        ),
        EntryDecision(
            text_sha256=text_hash, linker_version="probe-2", candidates_sha256=_sha("d"), outcome="invalid"
        ),
    ]
    for row in duplicates:
        with pytest.raises(IntegrityError), db_session.begin_nested():
            db_session.add(row)
            db_session.flush()
