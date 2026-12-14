"""Neighbours and sources of a candidate: edges merged per neighbour, mentions reduced per procedure."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlparse
from uuid import UUID

from app.features.candidates.domain.card_builder import CardContext, is_complete
from app.features.candidates.domain.localize import localized
from app.features.candidates.domain.roles import role_rank
from app.features.discovery.repositories import EdgeRow
from app.features.discovery.repositories.candidate_listing import CandidateMentionRow
from app.features.translation.domain.source_hash import evidence_key
from app.models.discovery import DiscoveryDocumentCandidate as Candidate
from app.schema.candidate import CandidateNeighbour, CandidateSource
from app.shared.locale import DEFAULT_LOCALE, ResolvedLocale

NEIGHBOUR_CAP = 50
WEB_SCHEMES = ("http", "https")
Far = Callable[[EdgeRow], Candidate]


@dataclass(frozen=True, slots=True)
class NeighbourSide:
    """The neighbours on one side of a candidate and whether the cap cut some off."""

    items: list[CandidateNeighbour]
    truncated: bool


@dataclass(frozen=True, slots=True)
class ServedEvidence:
    """The excerpt and condition of one evidence row, and the locale both are written in (``text_locale``)."""

    excerpt: str
    condition: str | None
    locale: str


def served_locale(locale: ResolvedLocale, *texts: str | None) -> str:
    """Return the request locale when every text has a value there, else German: one language per response (L2c)."""
    return locale.code if is_complete(*texts) else DEFAULT_LOCALE


def evidence_keys(mentions: Sequence[CandidateMentionRow] = (), edges: Sequence[EdgeRow] = ()) -> list[str]:
    """Return the distinct, sorted keys of the excerpts and conditions of ``mentions`` and ``edges``, for one batch read."""
    texts = [text for row in mentions for text in (row.mention.excerpt, row.mention.condition)]
    texts += [text for row in edges for text in (row.edge.excerpt, row.edge.condition)]
    return sorted({evidence_key(text) for text in texts if text is not None and text.strip()})


def _evidence_companions(
    excerpt: str, condition: str | None, translations: Mapping[str, str]
) -> tuple[str | None, ...]:
    """Return the translations a response showing this evidence needs: the excerpt's, and the condition's when present."""
    texts = (excerpt, condition)
    return tuple(translations.get(evidence_key(text)) for text in texts if text is not None and text.strip())


def served_evidence(
    excerpt: str, condition: str | None, translations: Mapping[str, str], code: str
) -> ServedEvidence:
    """Return the excerpt and condition in ``code``, read from ``translations``, or the German texts for German.

    The caller picks ``code`` with :func:`served_locale` over every companion translation, so each text read here is stored.
    """
    if code == DEFAULT_LOCALE:
        return ServedEvidence(excerpt, condition, DEFAULT_LOCALE)
    return ServedEvidence(translations[evidence_key(excerpt)], _translated(condition, translations), code)


def _translated(text: str | None, translations: Mapping[str, str]) -> str | None:
    """Return the translation of ``text``; an absent or blank text stays as it is."""
    if text is None or not text.strip():
        return text
    return translations[evidence_key(text)]


def _merged(group: list[EdgeRow], far: Far, context: CardContext, translations: Mapping[str, str]) -> CandidateNeighbour:
    oldest, neighbour = group[0], far(group[0])
    edge = oldest.edge
    description, _source = context.describe(neighbour.id)
    titles = oldest.procedure.title_i18n
    companions = _evidence_companions(edge.excerpt, edge.condition, translations)
    served = context.served_text(neighbour, description, titles.get(context.locale.code), *companions)
    evidence = served_evidence(edge.excerpt, edge.condition, translations, served.locale)
    return CandidateNeighbour(
        id=neighbour.id,
        title=served.title,
        description=served.description,
        text_locale=evidence.locale,
        condition=evidence.condition,
        is_optional=all(row.edge.is_optional is True for row in group),
        excerpt=evidence.excerpt,
        basis=edge.basis,
        procedure_title=localized(titles, ResolvedLocale(code=served.locale, enabled=context.locale.enabled)),
    )


def _grouped(edges: Sequence[EdgeRow], far: Far) -> list[list[EdgeRow]]:
    groups: dict[UUID, list[EdgeRow]] = {}
    for row in edges:
        groups.setdefault(far(row).id, []).append(row)
    return list(groups.values())


def merged_neighbours(
    edges: Sequence[EdgeRow], far: Far, context: CardContext, translations: Mapping[str, str]
) -> NeighbourSide:
    """Merge ``edges`` (oldest first) per far-end candidate, ordered by title then id and capped at 50."""
    merged = [_merged(group, far, context, translations) for group in _grouped(edges, far)]
    merged.sort(key=lambda neighbour: (neighbour.title.casefold(), neighbour.id))
    return NeighbourSide(merged[:NEIGHBOUR_CAP], len(merged) > NEIGHBOUR_CAP)


def public_url(url: str | None) -> str | None:
    """Return ``url`` only when it is an http or https URL; anything else (``javascript:``, ``data:``) is hidden."""
    return url if url and urlparse(url).scheme in WEB_SCHEMES else None


def _source(row: CandidateMentionRow, locale: ResolvedLocale, translations: Mapping[str, str]) -> CandidateSource:
    mention = row.mention
    titles = row.procedure.title_i18n
    companions = _evidence_companions(mention.excerpt, mention.condition, translations)
    code = served_locale(locale, (titles or {}).get(locale.code), *companions)
    evidence = served_evidence(mention.excerpt, mention.condition, translations, code)
    return CandidateSource(
        procedure_title=localized(titles, ResolvedLocale(code=code, enabled=locale.enabled)),
        text_locale=evidence.locale,
        portal_url=public_url(row.procedure.portal_url),
        role=mention.role,
        excerpt=evidence.excerpt,
        condition=evidence.condition,
        is_optional=mention.is_optional is True,
    )


def _mention_rank(row: CandidateMentionRow) -> tuple[int, datetime, UUID]:
    return role_rank(row.mention.role), row.mention.created_at, row.mention.id


def sources_of(
    mentions: Sequence[CandidateMentionRow], locale: ResolvedLocale, translations: Mapping[str, str]
) -> list[CandidateSource]:
    """Return the best mention (role, then oldest) of each procedure, best procedures first, each in one language."""
    best: dict[UUID, CandidateMentionRow] = {}
    for row in sorted(mentions, key=_mention_rank):
        best.setdefault(row.procedure.id, row)
    return [_source(row, locale, translations) for row in best.values()]
