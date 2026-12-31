"""Reads and writes of the item search text: the names, the description pointer and the service titles of each item (D4b)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import ColumnElement, cast, func, select
from sqlalchemy.dialects.postgresql import REGCONFIG
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.features.discovery.repositories.base import SessionRepository
from app.features.search.domain.text import TS_CONFIG_BY_LOCALE, BuiltText
from app.features.translation.domain.source_hash import evidence_key
from app.models.discovery import CatalogueService
from app.models.document import Document
from app.models.items import DocumentServiceKey
from app.models.resolution import DocumentOrigin
from app.models.search import DocumentSearchText
from app.models.translation import EvidenceTranslation
from app.shared.static_content import StaticContentPointer


@dataclass(frozen=True, slots=True)
class ItemSource:
    """What the search texts of one registry item are built from: its names, its description pointer and its titles."""

    document_id: UUID
    names: Mapping[str, str]
    description: StaticContentPointer | None
    titles: tuple[str, ...]


def _vector(config: str, text: str) -> ColumnElement[str]:
    """Return the SQL that builds the tsvector of ``text`` for the text-search ``config``, accents removed."""
    return func.to_tsvector(cast(config, REGCONFIG), func.unaccent(text))


class ItemSearchRepository(SessionRepository):
    """Read the inputs of the item search texts and write the ``document_search_text`` rows."""

    def sources(self, document_ids: Sequence[UUID]) -> list[ItemSource]:
        """Return the source of each live registry item among ``document_ids``, in id order."""
        stmt = (
            select(Document)
            .where(
                Document.id.in_(list(document_ids)),
                Document.origin == DocumentOrigin.REGISTRY,
                Document.merged_into_id.is_(None),
            )
            .order_by(Document.id)
        )
        documents = list(self._session.scalars(stmt))
        titles = self._titles_of(document_ids)
        return [
            ItemSource(document.id, document.title_i18n, document.description_pointer, titles.get(document.id, ()))
            for document in documents
        ]

    def _titles_of(self, document_ids: Sequence[UUID]) -> dict[UUID, tuple[str, ...]]:
        """Return the distinct German service titles of each item among ``document_ids``, in title order."""
        title = CatalogueService.title_i18n["de"].as_string()
        stmt = (
            select(DocumentServiceKey.document_id, title)
            .select_from(DocumentServiceKey)
            .join(CatalogueService, CatalogueService.steckbrief_key == DocumentServiceKey.leika_key)
            .where(DocumentServiceKey.document_id.in_(list(document_ids)))
            .order_by(DocumentServiceKey.document_id, title)
        )
        grouped: defaultdict[UUID, list[str]] = defaultdict(list)
        for item_id, text in self._session.execute(stmt).tuples():
            if text:
                grouped[item_id].append(text)
        return {item_id: tuple(texts) for item_id, texts in grouped.items()}

    def translations(self, texts: Sequence[str], locale: str) -> dict[str, str]:
        """Return the stored translation into ``locale`` of each German text in ``texts`` that has one."""
        keys = {evidence_key(text): text for text in texts}
        if not keys:
            return {}
        stmt = select(EvidenceTranslation.text_sha256, EvidenceTranslation.text).where(
            EvidenceTranslation.text_sha256.in_(list(keys)), EvidenceTranslation.locale == locale
        )
        return {keys[key]: text for key, text in self._session.execute(stmt).tuples() if key in keys}

    def stored_hash(self, document_id: UUID, locale: str) -> str | None:
        """Return the content hash stored for the item's ``locale`` text, or ``None`` when there is no row."""
        stmt = select(DocumentSearchText.content_hash).where(
            DocumentSearchText.document_id == document_id, DocumentSearchText.locale == locale
        )
        return self._session.scalar(stmt)

    def upsert(self, document_id: UUID, built: BuiltText, pointer: StaticContentPointer) -> bool:
        """Write the row of ``built`` with its tsvectors and pointer; return ``False`` when the hash is unchanged.

        The blob named by ``pointer`` must already be in the object store.
        """
        values = {
            "tsv_native": _vector(TS_CONFIG_BY_LOCALE[built.locale], built.text),
            "tsv_simple": _vector("simple", built.text),
            "content_hash": built.content_hash,
            "text_storage_key": pointer.storage_key,
            "text_content_sha256": pointer.content_sha256,
            "text_size_bytes": pointer.size_bytes,
        }
        insert = pg_insert(DocumentSearchText).values(document_id=document_id, locale=built.locale, **values)
        stmt = insert.on_conflict_do_update(
            index_elements=[DocumentSearchText.document_id, DocumentSearchText.locale],
            set_={**values, "updated_at": func.now()},
            where=DocumentSearchText.content_hash != built.content_hash,
        ).returning(DocumentSearchText.document_id)
        return self._session.execute(stmt).first() is not None
