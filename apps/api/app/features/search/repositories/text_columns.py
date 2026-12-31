"""Column values of a search-text row, shared by the candidate and the registry item rows: tsvectors and blob pointer."""

from __future__ import annotations

from typing import TypedDict

from sqlalchemy import ColumnElement, cast, func
from sqlalchemy.dialects.postgresql import REGCONFIG

from app.features.search.domain.text import TS_CONFIG_BY_LOCALE, BuiltText
from app.shared.static_content import StaticContentPointer


class TextRowValues(TypedDict):
    """The columns a search-text row takes from a built text: both tsvectors, the hash and the blob pointer."""

    tsv_native: ColumnElement[str]
    tsv_simple: ColumnElement[str]
    content_hash: str
    text_storage_key: str
    text_content_sha256: str
    text_size_bytes: int


def tsvector(config: str, text: str) -> ColumnElement[str]:
    """Return the SQL that builds the tsvector of ``text`` for the text-search ``config``, accents removed."""
    return func.to_tsvector(cast(config, REGCONFIG), func.unaccent(text))


def text_row_values(built: BuiltText, pointer: StaticContentPointer) -> TextRowValues:
    """Return the columns of the row that holds ``built``, with the blob ``pointer`` it names."""
    return {
        "tsv_native": tsvector(TS_CONFIG_BY_LOCALE[built.locale], built.text),
        "tsv_simple": tsvector("simple", built.text),
        "content_hash": built.content_hash,
        "text_storage_key": pointer.storage_key,
        "text_content_sha256": pointer.content_sha256,
        "text_size_bytes": pointer.size_bytes,
    }
