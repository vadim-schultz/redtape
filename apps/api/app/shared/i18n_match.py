"""SQL predicate that matches a text against the values of a locale-keyed JSONB title map."""

from __future__ import annotations

from sqlalchemy import ColumnElement, exists, func, literal, select
from sqlalchemy.orm import InstrumentedAttribute


def title_in_any_locale(title_column: InstrumentedAttribute[dict], text: str) -> ColumnElement[bool]:
    """Return a predicate matching ``text`` case-insensitively against the title in any locale of ``title_column``."""
    values = func.jsonb_each_text(title_column).table_valued("value")
    return exists(select(literal(1)).select_from(values).where(values.c.value.icontains(text, autoescape=True)))
