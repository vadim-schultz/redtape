"""The category codes a candidate inherits from the page codes of each procedure it appears in."""

from __future__ import annotations

from sqlalchemy import Float, cast, func, literal, null, select
from sqlalchemy.sql.expression import Select, Subquery

from app.features.discovery.domain.tags import INHERITED_EXTRACTOR
from app.models.discovery import DiscoveryCandidateMention as Mention
from app.models.discovery import DiscoveryProcedureCategory as ProcedureCategory


def _page_codes() -> Subquery:
    """Return ``(catalogue_service_id, code)`` once for each code a procedure's pages state."""
    cols = (ProcedureCategory.catalogue_service_id, ProcedureCategory.category_code.label("code"))
    return select(*cols).distinct().subquery()


def _appearances() -> Subquery:
    """Return ``(candidate_id, catalogue_service_id)`` once for each procedure a candidate's mentions name."""
    return select(Mention.candidate_id, Mention.catalogue_service_id).distinct().subquery()


def _own_codes() -> Select:
    """Return ``(candidate_id, catalogue_service_id, code)`` for each code a candidate's own mentions carry."""
    code = func.unnest(Mention.category_codes).label("code")
    return select(Mention.candidate_id, Mention.catalogue_service_id, code)


def _offered() -> Select:
    """Return the codes each candidate's procedures state, before the candidate's own codes are removed."""
    pages, appearances = _page_codes(), _appearances()
    cols = (appearances.c.candidate_id, appearances.c.catalogue_service_id, pages.c.code)
    return select(*cols).join(pages, pages.c.catalogue_service_id == appearances.c.catalogue_service_id)


def inherited_categories() -> Select:
    """Return the page codes each candidate inherits, shaped as LLM-style category rows.

    A procedure's codes reach a candidate only for the codes its own mentions in that procedure do not carry,
    so one procedure never counts a code twice.
    """
    fresh = _offered().except_(_own_codes()).subquery()
    confidence = cast(null(), Float).label("confidence")
    cols = (fresh.c.candidate_id, fresh.c.catalogue_service_id, literal(INHERITED_EXTRACTOR).label("extractor"))
    return select(*cols, confidence, fresh.c.code)
