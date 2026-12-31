"""Scene builders of the item page tests: registry items, catalogue services, entries and link decisions (D3a)."""

from __future__ import annotations

import hashlib
from uuid import uuid4

from app.models.discovery import CatalogueService, DiscoverySource
from app.models.document import Document
from app.models.items import DocumentServiceKey, EntryDecision, EntryLink, ServiceRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin
from sqlalchemy.orm import Session

LINKER = "link-test"


def sha(text: str) -> str:
    """Return the SHA-256 of ``text``, the hash that an entry text and its decision share."""
    return hashlib.sha256(text.encode()).hexdigest()


def jurisdiction(session: Session, kind: JurisdictionKind, code: str) -> Jurisdiction:
    """Insert a jurisdiction of ``kind`` with ``code``."""
    row = Jurisdiction(kind=kind, name_i18n={"de": code}, code=code)
    session.add(row)
    session.flush()
    return row


def item(session: Session, country: Jurisdiction, name: str, *, item_kind: str = "document") -> Document:
    """Insert a registry item named ``name``."""
    row = Document(
        jurisdiction_id=country.id,
        slug=f"item-{uuid4().hex[:12]}",
        title_i18n={"de": name},
        origin=DocumentOrigin.REGISTRY,
        item_kind=item_kind,
    )
    session.add(row)
    session.flush()
    return row


def assign_key(session: Session, leika_key: str, owner: Document) -> None:
    """Name the service key ``leika_key`` with the item ``owner``."""
    session.add(DocumentServiceKey(leika_key=leika_key, document_id=owner.id))
    session.flush()


def service(
    session: Session,
    jurisdiction_row: Jurisdiction,
    *,
    external_id: str,
    key: str,
    title: str,
    portal_url: str | None = None,
) -> CatalogueService:
    """Insert a catalogue service of ``key`` with a German ``title`` and an optional portal address."""
    row = CatalogueService(
        source=DiscoverySource.PVOG,
        external_id=external_id,
        jurisdiction_id=jurisdiction_row.id,
        title_i18n={"de": title},
        portal_url=portal_url,
        steckbrief_key=key,
        pipeline_stage="T0",
    )
    session.add(row)
    session.flush()
    return row


def entry(
    session: Session,
    owner: CatalogueService,
    text: str,
    *,
    position: int,
    kind: str = "requirement",
    condition: str | None = None,
    url: str | None = None,
) -> ServiceRequirement:
    """Insert one entry of ``owner`` at ``position``, with its text hash."""
    row = ServiceRequirement(
        catalogue_service_id=owner.id,
        position=position,
        entry_kind=kind,
        text=text,
        text_sha256=sha(text),
        condition=condition,
        url=url,
    )
    session.add(row)
    session.flush()
    return row


def link(session: Session, text: str, target: Document) -> None:
    """Record a decision for the entry ``text`` if none exists, and link that text to ``target``."""
    text_hash = sha(text)
    if session.get(EntryDecision, text_hash) is None:
        session.add(
            EntryDecision(
                text_sha256=text_hash,
                linker_version=LINKER,
                candidates_sha256=sha("candidates"),
                outcome="decided",
                attempts=1,
            )
        )
    session.add(EntryLink(text_sha256=text_hash, document_id=target.id, finder_model="f", confirmer_model="c"))
    session.flush()
