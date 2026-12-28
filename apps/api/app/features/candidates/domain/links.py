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
from app.features.discovery.domain.excerpt_bundle import BundleText, edge_key, mention_key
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
class EvidenceText:
    """The German excerpt of one evidence row and its condition, when the row has one."""

    excerpt: str
    condition: str | None

    def present(self) -> tuple[str, ...]:
        """Return the German texts that have a value: the excerpt, and the condition when it has one."""
        return tuple(text for text in (self.excerpt, self.condition) if text is not None and text.strip())


@dataclass(frozen=True, slots=True)
class ServedEvidence:
    """The excerpt and condition of one evidence row, and the locale both are written in (``text_locale``)."""

    excerpt: str
    condition: str | None
    locale: str


def _served_locale(locale: ResolvedLocale, *texts: str | None) -> str:
    """Return the request locale when every text has a value there, else German: one language per response (L2c)."""
    return locale.code if is_complete(*texts) else DEFAULT_LOCALE


def evidence_keys(
    texts: Mapping[str, BundleText],
    mentions: Sequence[CandidateMentionRow] = (),
    edges: Sequence[EdgeRow] = (),
) -> list[str]:
    """Return the distinct, sorted keys of the bundle excerpts and conditions of ``mentions`` and ``edges``."""
    present = [text for row in mentions for text in _mention_evidence(row, texts).present()]
    present += [text for row in edges for text in _edge_evidence(row, texts).present()]
    return sorted({evidence_key(text) for text in present})


def _evidence_of(texts: Mapping[str, BundleText], key: str) -> EvidenceText:
    """Return the excerpt and condition the bundle holds under ``key``; an empty excerpt when it holds none."""
    text = texts.get(key)
    if text is None:
        return EvidenceText("", None)
    return EvidenceText(text.excerpt, text.condition)


def _mention_evidence(row: CandidateMentionRow, texts: Mapping[str, BundleText]) -> EvidenceText:
    """Return the evidence of a mention, read from the bundle by the mention's key (S6b)."""
    mention = row.mention
    return _evidence_of(texts, mention_key(mention.catalogue_service_id, mention.role, mention.source_field))


def _edge_evidence(row: EdgeRow, texts: Mapping[str, BundleText]) -> EvidenceText:
    """Return the evidence of an edge, read from the bundle by the edge's key (S6b)."""
    edge = row.edge
    return _evidence_of(
        texts, edge_key(edge.parent_candidate_id, edge.required_candidate_id, edge.catalogue_service_id)
    )


def _companions(evidence: EvidenceText, translations: Mapping[str, str]) -> tuple[str | None, ...]:
    """Return the translations a response showing ``evidence`` needs: one for each text that has a value."""
    return tuple(translations.get(evidence_key(text)) for text in evidence.present())


def _translated(text: str, translations: Mapping[str, str]) -> str:
    """Return the stored translation of ``text``, or ``text`` itself when none is stored."""
    return translations.get(evidence_key(text), text)


def served_evidence(
    evidence: EvidenceText, translations: Mapping[str, str], locale: ResolvedLocale, *companions: str | None
) -> ServedEvidence:
    """Return the excerpt and condition, and the locale they are written in, for a response in ``locale``.

    The response is in ``locale`` only when every ``companions`` text and every evidence text has a stored translation
    there; otherwise the German texts are served (L2c). Read the stored translations from ``translations``.
    """
    code = _served_locale(locale, *companions, *_companions(evidence, translations))
    if code == DEFAULT_LOCALE:
        return ServedEvidence(evidence.excerpt, evidence.condition, DEFAULT_LOCALE)
    condition = None if evidence.condition is None else _translated(evidence.condition, translations)
    return ServedEvidence(_translated(evidence.excerpt, translations), condition, code)


def _merged(
    group: list[EdgeRow], far: Far, context: CardContext, translations: Mapping[str, str]
) -> CandidateNeighbour:
    oldest, neighbour = group[0], far(group[0])
    evidence = _edge_evidence(oldest, context.excerpts)
    description, _source = context.describe(neighbour.id)
    titles = oldest.procedure.title_i18n
    companions = _companions(evidence, translations)
    served = context.served_text(neighbour, description, titles.get(context.locale.code), *companions)
    text = served_evidence(evidence, translations, ResolvedLocale(served.locale, context.locale.enabled))
    return CandidateNeighbour(
        id=neighbour.id,
        title=served.title,
        description=served.description,
        text_locale=text.locale,
        condition=text.condition,
        is_optional=all(row.edge.is_optional is True for row in group),
        excerpt=text.excerpt,
        basis=oldest.edge.basis,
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


def _source(
    row: CandidateMentionRow,
    locale: ResolvedLocale,
    translations: Mapping[str, str],
    texts: Mapping[str, BundleText],
) -> CandidateSource:
    mention = row.mention
    titles = row.procedure.title_i18n
    text = served_evidence(_mention_evidence(row, texts), translations, locale, (titles or {}).get(locale.code))
    return CandidateSource(
        procedure_title=localized(titles, ResolvedLocale(code=text.locale, enabled=locale.enabled)),
        text_locale=text.locale,
        portal_url=public_url(row.procedure.portal_url),
        role=mention.role,
        excerpt=text.excerpt,
        condition=text.condition,
        is_optional=mention.is_optional is True,
    )


def _mention_rank(row: CandidateMentionRow) -> tuple[int, datetime, UUID]:
    return role_rank(row.mention.role), row.mention.created_at, row.mention.id


def sources_of(
    mentions: Sequence[CandidateMentionRow],
    locale: ResolvedLocale,
    translations: Mapping[str, str],
    texts: Mapping[str, BundleText],
) -> list[CandidateSource]:
    """Return the best mention (role, then oldest) of each procedure, best procedures first, each in one language."""
    best: dict[UUID, CandidateMentionRow] = {}
    for row in sorted(mentions, key=_mention_rank):
        best.setdefault(row.procedure.id, row)
    return [_source(row, locale, translations, texts) for row in best.values()]
