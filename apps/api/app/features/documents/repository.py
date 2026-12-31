"""Persistence for documents, their category links, direct requirements and the jurisdiction tree."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence, Set
from dataclasses import dataclass
from datetime import datetime
from typing import Final, NamedTuple, TypeVar
from uuid import UUID

from sqlalchemy import ColumnElement, Select, case, exists, func, literal, or_, select, true
from sqlalchemy.orm import InstrumentedAttribute, Session, aliased, selectinload
from sqlalchemy.sql.expression import Subquery

from app.features.candidates.domain.roles import role_rank_column
from app.features.candidates.repositories.cards import CardRelations, CardRow
from app.features.candidates.repositories.public_filter import PublicCandidateFilter
from app.features.candidates.repositories.public_order import PublicSortKey
from app.features.candidates.repositories.public_scores import best_scores
from app.features.discovery.domain.excerpt_bundle import BundledMention, bundle_pointer, edge_key, mention_key
from app.features.discovery.repositories.candidate_completeness import completeness_subquery
from app.features.discovery.repositories.candidate_relations import mention_count_of, mention_stats
from app.features.discovery.repositories.candidate_sort import directed
from app.features.discovery.repositories.candidate_tag_scores import tag_scores_subquery
from app.features.documents.domain.card import MemberTranslation
from app.features.documents.domain.list_options import DocumentListOptions
from app.features.documents.domain.neighbours import LiftedEdgeRef
from app.features.documents.domain.ranking import MemberHit
from app.features.documents.domain.summary import MemberMentionRef
from app.features.search.repositories.retrieval import DocumentRetrieval, document_relation
from app.models.discovery import CatalogueService, DiscoveryEdgeBasis, DiscoveryMentionRole
from app.models.discovery import DiscoveryCandidateEdge as Edge
from app.models.discovery import DiscoveryCandidateMention as Mention
from app.models.discovery import DiscoveryDocumentCandidate as Candidate
from app.models.document import Document, DocumentRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentAlias, DocumentGroup, DocumentMember, DocumentOrigin
from app.models.taxonomy import Category, document_category
from app.models.translation import CandidateTranslation as Translation
from app.shared.documents_source import DocumentsSource
from app.shared.list_query import SortOrder
from app.shared.locale import DEFAULT_LOCALE

_T = TypeVar("_T")
_MEMBER_ORDERS = frozenset(
    {PublicSortKey.COMBINED, PublicSortKey.CONFIDENCE, PublicSortKey.COMPLETENESS, PublicSortKey.MENTIONS}
)
_MENTION_ORDERS = frozenset({PublicSortKey.COMBINED, PublicSortKey.COMPLETENESS, PublicSortKey.MENTIONS})
_COMPLETENESS_ORDERS = frozenset({PublicSortKey.COMBINED, PublicSortKey.COMPLETENESS})
_LINK_ORDERS = frozenset({PublicSortKey.COMBINED, PublicSortKey.CONFIDENCE})


def _german_title(values: Mapping[str, str]) -> str | None:
    """Return the German title of a procedure, or ``None`` when it is missing or empty."""
    return values.get(DEFAULT_LOCALE) or None


def _required(part: _T | None) -> _T:
    """Return a grouped read the request needs; the derivation builds every read the request uses."""
    if part is None:
        raise ValueError("this document list reads a grouped part that was not derived")
    return part


def _registry_visible() -> list[ColumnElement[bool]]:
    """List the live registry items. A registry item has no member, so :func:`_visible` would hide it."""
    return [Document.merged_into_id.is_(None), Document.origin == DocumentOrigin.REGISTRY]


def _visible() -> list[ColumnElement[bool]]:
    """Hide a tombstoned document, and a resolved document with no member; a suggestion stays listed as before.

    Suggestion documents are outside the resolved-membership rule: a promoted suggestion with no members is shown.
    """
    members = select(DocumentMember.document_id)
    return [
        Document.merged_into_id.is_(None),
        or_(Document.origin == DocumentOrigin.SUGGESTION, Document.id.in_(members)),
    ]


_LIST_CONDITIONS: Final[Mapping[DocumentsSource, Callable[[], list[ColumnElement[bool]]]]] = {
    DocumentsSource.RESOLVED: _visible,
    DocumentsSource.REGISTRY: _registry_visible,
}
"""The list conditions of each documents source: the resolved rows, or the live registry items."""
_SERVED_ORIGIN: Final[
    Mapping[DocumentsSource, Callable[[InstrumentedAttribute[DocumentOrigin]], ColumnElement[bool]]]
] = {
    DocumentsSource.RESOLVED: lambda origin: origin != DocumentOrigin.REGISTRY,
    DocumentsSource.REGISTRY: lambda origin: origin == DocumentOrigin.REGISTRY,
}
"""The origin test of a single row of each documents source; a registry item is served only under ``registry``."""


@dataclass(frozen=True, slots=True)
class _Derived:
    """The grouped reads of one list request; each is ``None`` when the request does not read it."""

    members: Subquery | None = None
    links: Subquery | None = None


def _derived(category_codes: Sequence[str], options: DocumentListOptions) -> _Derived:
    """Choose the grouped reads a list request needs; a plain list reads none of them."""
    sort = options.sort_by
    if not (category_codes or options.complete is not None or sort in _MEMBER_ORDERS):
        return _Derived()
    members = _member_totals(
        category_codes,
        mentions=sort in _MENTION_ORDERS,
        completeness=options.complete is not None or sort in _COMPLETENESS_ORDERS,
    )
    return _Derived(members=members, links=_link_best() if sort in _LINK_ORDERS else None)


def _member_totals(codes: Sequence[str], *, mentions: bool, completeness: bool) -> Subquery:
    """Return one row per document with members: its member count and best score among ``codes``, in one grouped pass.

    Mentions and completeness join only when a request reads them. Each candidate-level relation has one row per
    candidate, so the joins do not multiply the members.
    """
    scores = best_scores(tag_scores_subquery(), tuple(codes))
    columns = (
        DocumentMember.document_id.label("document_id"),
        func.count(DocumentMember.candidate_id).label("members"),
        func.max(scores.c.best).label("best"),
    )
    stmt = (
        select(*columns)
        .select_from(DocumentMember)
        .outerjoin(scores, scores.c.candidate_id == DocumentMember.candidate_id)
    )
    if mentions:
        stats = mention_stats()
        stmt = stmt.outerjoin(stats, stats.c.candidate_id == DocumentMember.candidate_id).add_columns(
            func.sum(mention_count_of(stats)).label("mentions")
        )
    if completeness:
        flags = completeness_subquery()
        stmt = stmt.outerjoin(flags, flags.c.candidate_id == DocumentMember.candidate_id).add_columns(
            func.max(flags.c.completeness).label("completeness"),
            func.bool_or(flags.c.complete).label("complete"),
        )
    return stmt.group_by(DocumentMember.document_id).subquery("member_totals")


def _link_best() -> Subquery:
    """Return ``(document_id, best)``: the highest category link confidence per document, in one grouped pass."""
    return (
        select(
            document_category.c.document_id.label("document_id"), func.max(document_category.c.confidence).label("best")
        )
        .group_by(document_category.c.document_id)
        .subquery("link_best")
    )


def _narrow(
    stmt: Select, category_ids: Sequence[UUID], category_codes: Sequence[str], members: Subquery | None
) -> Select:
    """Keep the documents that a category link or a member score puts in the selected categories.

    The two sources are OR-ed: a suggestion linked to a category and a resolved document with a member in it are both
    kept. With no codes, only the legacy link filter applies, and with no ids and no codes every document is kept.
    """
    if not category_codes:
        return stmt.where(_linked(category_ids)) if category_ids else stmt
    arms: list[ColumnElement[bool]] = [_required(members).c.best.is_not(None)]
    if category_ids:
        arms.append(_linked(category_ids))
    return stmt.where(or_(*arms))


def _linked(category_ids: Sequence[UUID]) -> ColumnElement[bool]:
    """Return the condition that a category link of the document names any of ``category_ids``."""
    return (
        select(1)
        .where(document_category.c.document_id == Document.id, document_category.c.category_id.in_(category_ids))
        .exists()
    )


def _option_conditions(options: DocumentListOptions, members: Subquery | None) -> list[ColumnElement[bool]]:
    """Return the title search, the completeness and the group conditions that the options set."""
    conditions: list[ColumnElement[bool]] = []
    if options.q is not None:
        conditions.append(_title_matches(options.q))
    if options.complete is not None:
        conditions.append(func.coalesce(_required(members).c.complete, False).is_(options.complete))
    if options.group is not None:
        conditions.append(Document.group_id.in_(select(DocumentGroup.id).where(DocumentGroup.code == options.group)))
    return conditions


def _title_matches(text: str) -> ColumnElement[bool]:
    """Return a predicate matching ``text`` against the title in any locale, as the candidate list does."""
    titles = func.jsonb_each_text(Document.title_i18n).table_valued("value")
    return exists(select(literal(1)).select_from(titles).where(titles.c.value.icontains(text, autoescape=True)))


def _title_expression() -> ColumnElement[str]:
    """Return the lower-cased German, else English, else slug title that orders the documents.

    The sort reads the document's stored title. D4 keeps that title equal to the representative candidate's title.
    """
    german, english = Document.title_i18n["de"].as_string(), Document.title_i18n["en"].as_string()
    return func.lower(func.coalesce(german, english, Document.slug))


def _confidence(derived: _Derived) -> ColumnElement[float]:
    """Return the card confidence: the best member score times the resolution, or the best link for a suggestion."""
    members = _required(derived.members)
    member_value = func.coalesce(members.c.best, 0.0) * Document.resolution_confidence
    return case(
        (members.c.members.is_not(None), member_value), else_=func.coalesce(_required(derived.links).c.best, 0.0)
    )


def _completeness(derived: _Derived) -> ColumnElement[int]:
    """Return the best member completeness of a document, ``0`` without a member."""
    return func.coalesce(_required(derived.members).c.completeness, 0)


def _mentions(derived: _Derived) -> ColumnElement[int]:
    """Return the sum of the member mentions of a document, ``0`` without a member."""
    return func.coalesce(_required(derived.members).c.mentions, 0)


def _combined(_order: SortOrder, derived: _Derived) -> tuple[ColumnElement, ...]:
    """Return the browse order of the candidate list: confidence, completeness, then mentions."""
    return (_confidence(derived).desc(), _completeness(derived).desc(), _mentions(derived).desc())


_PRIMARY: Mapping[PublicSortKey, Callable[[SortOrder, _Derived], tuple[ColumnElement, ...]]] = {
    PublicSortKey.COMBINED: _combined,
    PublicSortKey.CONFIDENCE: lambda order, derived: (directed(_confidence(derived), order),),
    PublicSortKey.COMPLETENESS: lambda order, derived: (
        directed(_completeness(derived), order),
        directed(_mentions(derived), order),
    ),
    PublicSortKey.MENTIONS: lambda order, derived: (directed(_mentions(derived), order),),
    PublicSortKey.TITLE: lambda order, _derived: (directed(_title_expression(), order),),
    PublicSortKey.CREATED_AT: lambda order, _derived: (directed(Document.created_at.expression, order),),
}


def _ordering(
    category_ids: Sequence[UUID], category_codes: Sequence[str], options: DocumentListOptions, derived: _Derived
) -> tuple[ColumnElement, ...]:
    """Return the order-by clauses. Every order ends with the document id, so a page never repeats or skips a row."""
    if options.sort_by is not None:
        primary = _PRIMARY[options.sort_by](options.sort_order, derived)
        return (*primary, _title_expression().asc(), Document.slug.asc(), Document.id.asc())
    return _default_order(category_ids, category_codes, derived.members)


def _default_order(
    category_ids: Sequence[UUID], category_codes: Sequence[str], members: Subquery | None
) -> tuple[ColumnElement, ...]:
    """Slug order; with categories, the best of the matched link and the member score first, then slug and id."""
    if not category_ids and not category_codes:
        return (Document.slug.asc(), Document.id.asc())
    score: ColumnElement[float] = func.coalesce(_matched_link_max(category_ids), 0.0)
    if category_codes:
        score = func.greatest(score, func.coalesce(_required(members).c.best, 0.0))
    return (score.desc(), Document.slug.asc(), Document.id.asc())


def _rank_position(ranked_ids: Sequence[UUID]) -> ColumnElement[int]:
    """Return the position of each document in ``ranked_ids``, best first; a document outside them sorts last."""
    if not ranked_ids:
        return literal(0)
    positions = {document_id: position for position, document_id in enumerate(ranked_ids)}
    return case(positions, value=Document.id, else_=len(ranked_ids))


def _list_order(selection: DocumentSelection, derived: _Derived) -> tuple[ColumnElement, ...]:
    """Return the order of a list: the search rank unless the request sorts, else the order of the list itself."""
    options = selection.options
    if selection.ranked_ids is not None and options.sort_by is None:
        return (_rank_position(selection.ranked_ids), Document.slug.asc(), Document.id.asc())
    return _ordering(selection.category_ids, selection.category_codes, options, derived)


def _matched_link_max(category_ids: Sequence[UUID]) -> ColumnElement[float]:
    """Return the highest link confidence of the document among ``category_ids``, empty when none is linked."""
    link = document_category
    return (
        select(func.max(link.c.confidence))
        .where(link.c.document_id == Document.id, link.c.category_id.in_(category_ids))
        .scalar_subquery()
    )


@dataclass(frozen=True, slots=True)
class _LiftEnds:
    """The two edge columns of one lift: the end a member of the document holds, and the end at the far document."""

    near: InstrumentedAttribute[UUID]
    far: InstrumentedAttribute[UUID]


_INGRESS = _LiftEnds(near=Edge.parent_candidate_id, far=Edge.required_candidate_id)
_EGRESS = _LiftEnds(near=Edge.required_candidate_id, far=Edge.parent_candidate_id)


def _lifted_statement(document_id: UUID, ends: _LiftEnds) -> Select:
    """Select the columns of :class:`LiftedEdgeRef` for the edges that ``ends`` lift to far documents.

    The excerpt is not selected: it sits in the bundle of the near candidate, which the statement selects the pointer of.
    """
    near_member, far_member = aliased(DocumentMember), aliased(DocumentMember)
    near_candidate = aliased(Candidate)
    return (
        select(
            far_member.document_id,
            Edge.id,
            Edge.created_at,
            Edge.is_optional,
            Edge.basis,
            Edge.parent_candidate_id,
            Edge.required_candidate_id,
            Edge.catalogue_service_id,
            CatalogueService.title_i18n,
            near_candidate.excerpt_bundle_storage_key,
            near_candidate.excerpt_bundle_sha256,
            near_candidate.excerpt_bundle_size_bytes,
        )
        .select_from(Edge)
        .join(near_member, near_member.candidate_id == ends.near)
        .join(far_member, far_member.candidate_id == ends.far)
        .join(near_candidate, near_candidate.id == ends.near)
        .join(CatalogueService, CatalogueService.id == Edge.catalogue_service_id)
        .where(near_member.document_id == document_id, far_member.document_id != document_id)
        .order_by(Edge.created_at, Edge.id)
    )


class _LiftRow(NamedTuple):
    """One row of the lifted-edge statement, in the statement's column order."""

    document_id: UUID
    id: UUID
    created_at: datetime
    is_optional: bool | None
    basis: DiscoveryEdgeBasis
    parent_candidate_id: UUID
    required_candidate_id: UUID
    catalogue_service_id: UUID
    title_i18n: dict[str, str]
    storage_key: str | None
    sha256: str | None
    size_bytes: int | None


def _lifted_ref(row: _LiftRow) -> LiftedEdgeRef:
    """Return the lifted edge of one statement row, with the bundle slot of its excerpt on the near candidate."""
    key = edge_key(row.parent_candidate_id, row.required_candidate_id, row.catalogue_service_id)
    pointer = bundle_pointer(row.storage_key, row.sha256, row.size_bytes)
    return LiftedEdgeRef(
        far_document_id=row.document_id,
        edge_id=row.id,
        created_at=row.created_at,
        is_optional=row.is_optional,
        basis=row.basis,
        procedure_title_i18n=row.title_i18n,
        bundled=BundledMention(pointer, key),
    )


def _lifted_rows(session: Session, document_id: UUID, ends: _LiftEnds) -> list[LiftedEdgeRef]:
    """Return the edges whose ``ends.near`` end is a member of ``document_id`` and whose far end is another document's.

    An edge between two members of the same document is left out: it is not a requirement between documents.
    """
    stmt = _lifted_statement(document_id, ends)
    return [_lifted_ref(_LiftRow(*row)) for row in session.execute(stmt).tuples()]


def _provenance(code: str, leaf_codes: dict[str, str]) -> dict[str, str]:
    """Return a category link's provenance: the promotion source, and the PVOG leaf it came from when one was given."""
    provenance = {"source": "category_code_promotion"}
    if code in leaf_codes:
        provenance["pvog_leaf_code"] = leaf_codes[code]
    return provenance


def _category_link_rows(
    document_id: UUID,
    scores: dict[str, float],
    category_ids: dict[str, UUID],
    leaf_codes: dict[str, str],
) -> list[dict[str, UUID | float | str | dict[str, str]]]:
    """Return one ``document_category`` row per score, carrying its confidence and PVOG provenance."""
    return [
        {
            "document_id": document_id,
            "category_id": category_ids[code],
            "confidence": confidence,
            "source": "promotion",
            "provenance": _provenance(code, leaf_codes),
        }
        for code, confidence in scores.items()
    ]


@dataclass(frozen=True, slots=True)
class DocumentSelection:
    """The rows a document query reads: the scope, the list options and, for a search, the document ids best first."""

    jurisdiction_id: UUID | None
    category_ids: Sequence[UUID] = ()
    category_codes: Sequence[str] = ()
    options: DocumentListOptions = DocumentListOptions()
    ranked_ids: tuple[UUID, ...] | None = None


class _MemberRow(NamedTuple):
    """One row of the member-mention statement, in the statement's column order."""

    document_id: UUID
    role_rank: int
    catalogue_service_id: UUID
    role: DiscoveryMentionRole
    source_field: str
    title_i18n: dict[str, str]
    storage_key: str | None
    sha256: str | None
    size_bytes: int | None


def _member_ref(row: _MemberRow) -> MemberMentionRef:
    """Return the member mention of one statement row, with the bundle slot of its excerpt."""
    pointer = bundle_pointer(row.storage_key, row.sha256, row.size_bytes)
    return MemberMentionRef(
        role_rank=row.role_rank,
        source=row.catalogue_service_id,
        source_title=_german_title(row.title_i18n),
        bundled=BundledMention(pointer, mention_key(row.catalogue_service_id, row.role, row.source_field)),
    )


class DocumentRepository:
    """Persistence for documents and direct requirements, for the rows of one documents source."""

    def __init__(self, session: Session, source: DocumentsSource = DocumentsSource.RESOLVED) -> None:
        """Bind the repository to the request's database session and to the documents source it serves."""
        self._session = session
        self._source = source

    def search_hits(self, search: DocumentRetrieval) -> list[MemberHit]:
        """Return the member hits of the fused pool of ``search``, one row for each candidate of a live document."""
        search.prepare(self._session)
        pool = document_relation(search)
        stmt = (
            select(pool.c.candidate_id, DocumentMember.document_id, pool.c.relevance)
            .select_from(pool)
            .join(DocumentMember, DocumentMember.candidate_id == pool.c.candidate_id)
        )
        return [MemberHit(*row) for row in self._session.execute(stmt).tuples()]

    def _base_select(self, selection: DocumentSelection) -> Select:
        options = selection.options
        derived = _derived(selection.category_codes, options)
        stmt = select(Document).where(*_LIST_CONDITIONS[self._source]())
        if derived.members is not None:
            stmt = stmt.outerjoin(derived.members, derived.members.c.document_id == Document.id)
        if derived.links is not None:
            stmt = stmt.outerjoin(derived.links, derived.links.c.document_id == Document.id)
        if selection.ranked_ids is not None:
            stmt = stmt.where(Document.id.in_(selection.ranked_ids))
        if selection.jurisdiction_id is not None:
            stmt = stmt.where(Document.jurisdiction_id == selection.jurisdiction_id)
        stmt = _narrow(stmt, selection.category_ids, selection.category_codes, derived.members)
        conditions = _option_conditions(options, derived.members)
        if conditions:
            stmt = stmt.where(*conditions)
        return stmt.order_by(*_list_order(selection, derived))

    def count(
        self,
        *,
        jurisdiction_id: UUID | None,
        category_ids: Sequence[UUID] = (),
        category_codes: Sequence[str] = (),
        options: DocumentListOptions | None = None,
        ranked_ids: tuple[UUID, ...] | None = None,
    ) -> int:
        """Count documents matching the scope, category, search and completeness filters, ignoring pagination."""
        selection = DocumentSelection(
            jurisdiction_id, category_ids, category_codes, options or DocumentListOptions(), ranked_ids
        )
        filtered = self._base_select(selection).order_by(None).subquery()
        return int(self._session.scalar(select(func.count()).select_from(filtered)) or 0)

    def list_page(
        self,
        *,
        jurisdiction_id: UUID | None,
        offset: int,
        limit: int,
        category_ids: Sequence[UUID] = (),
        category_codes: Sequence[str] = (),
        options: DocumentListOptions | None = None,
        ranked_ids: tuple[UUID, ...] | None = None,
    ) -> list[Document]:
        """Return one page of matching documents in the requested order."""
        selection = DocumentSelection(
            jurisdiction_id, category_ids, category_codes, options or DocumentListOptions(), ranked_ids
        )
        stmt = self._base_select(selection).offset(offset).limit(limit)
        return list(self._session.scalars(stmt).all())

    def add(
        self,
        document: Document,
        *,
        category_scores: dict[str, float],
        pvog_leaf_codes: dict[str, str] | None = None,
    ) -> Document:
        """Insert a document and flush it, then link each category with its confidence and PVOG provenance."""
        self._session.add(document)
        self._session.flush()
        self._link_categories(document.id, category_scores, pvog_leaf_codes or {})
        return document

    def _link_categories(self, document_id: UUID, scores: dict[str, float], leaf_codes: dict[str, str]) -> None:
        """Insert one category link per score; an unknown category code is rejected before any row is written."""
        if not scores:
            return
        known = self._category_ids(scores)
        unknown = sorted(set(scores) - known.keys())
        if unknown:
            raise ValueError(f"Unknown category code(s): {', '.join(unknown)}")
        rows = _category_link_rows(document_id, scores, known, leaf_codes)
        self._session.execute(document_category.insert(), rows)

    def _category_ids(self, codes: dict[str, float]) -> dict[str, UUID]:
        rows = self._session.execute(select(Category.code, Category.id).where(Category.code.in_(set(codes)))).all()
        return {code: category_id for code, category_id in rows}

    def aliases_of(self, document_id: UUID) -> list[DocumentAlias]:
        """Return the aliases that name ``document_id``, ordered by locale and text."""
        stmt = (
            select(DocumentAlias)
            .where(DocumentAlias.document_id == document_id)
            .order_by(DocumentAlias.locale, DocumentAlias.text)
        )
        return list(self._session.scalars(stmt))

    def get_by_id(self, document_id: UUID) -> Document | None:
        """Return the document with its requirements and categories eager-loaded, or `None` when absent."""
        stmt = (
            select(Document)
            .options(
                selectinload(Document.outgoing_requirements).selectinload(DocumentRequirement.required_document),
                selectinload(Document.categories),
            )
            .where(Document.id == document_id, _SERVED_ORIGIN[self._source](Document.origin))
        )
        return self._session.scalar(stmt)

    def ingress_edges(self, document_id: UUID) -> list[LiftedEdgeRef]:
        """Return the edges that a member of ``document_id`` has as parent, each seen from its required document."""
        return _lifted_rows(self._session, document_id, _INGRESS)

    def egress_edges(self, document_id: UUID) -> list[LiftedEdgeRef]:
        """Return the edges that a member of ``document_id`` is required by, each seen from its parent document."""
        return _lifted_rows(self._session, document_id, _EGRESS)

    def live_survivor_id(self, document_id: UUID) -> UUID | None:
        """Return the document that ``document_id`` was merged into, when that document is live; otherwise ``None``.

        One query follows the single merge link. A survivor that is itself tombstoned yields ``None``, so no redirect
        ever names a tombstone.
        """
        survivor = aliased(Document)
        stmt = (
            select(survivor.id)
            .select_from(Document)
            .join(survivor, survivor.id == Document.merged_into_id)
            .where(
                Document.id == document_id,
                survivor.merged_into_id.is_(None),
                _SERVED_ORIGIN[self._source](survivor.origin),
            )
        )
        return self._session.scalar(stmt)

    def is_live(self, document_id: UUID) -> bool:
        """Return whether ``document_id`` names a document that is not tombstoned."""
        stmt = select(Document.id).where(
            Document.id == document_id, Document.merged_into_id.is_(None), _SERVED_ORIGIN[self._source](Document.origin)
        )
        return self._session.scalar(stmt) is not None

    def member_rows(self, document_id: UUID) -> list[tuple[DocumentMember, Candidate]]:
        """Return each member of ``document_id`` with its candidate, the strongest assignment first."""
        stmt = (
            select(DocumentMember, Candidate)
            .join(Candidate, Candidate.id == DocumentMember.candidate_id)
            .where(DocumentMember.document_id == document_id)
            .order_by(DocumentMember.confidence.desc(), DocumentMember.candidate_id)
        )
        return [(member, candidate) for member, candidate in self._session.execute(stmt).tuples()]

    def live_documents(self, document_ids: Set[UUID]) -> dict[UUID, Document]:
        """Return the documents with ``document_ids`` that are not tombstoned, in one query; the others are absent."""
        if not document_ids:
            return {}
        stmt = select(Document).where(Document.id.in_(list(document_ids)), Document.merged_into_id.is_(None))
        return {document.id: document for document in self._session.scalars(stmt)}

    def get_category_confidence(self, document_id: UUID) -> dict[UUID, float]:
        """Return the persisted confidence of every category link of ``document_id``, keyed by category id."""
        link = document_category
        stmt = select(link.c.category_id, link.c.confidence).where(link.c.document_id == document_id)
        return dict(self._session.execute(stmt).tuples().all())

    def get_jurisdiction_path(self, *, jurisdiction_id: UUID) -> list[Jurisdiction]:
        """Walk `geographic_parent_id` links to build a root → leaf breadcrumb."""
        path: list[Jurisdiction] = []
        current_id: UUID | None = jurisdiction_id
        # Safety cap to avoid cycles in bad data.
        for _ in range(10):
            if current_id is None:
                break
            row = self._session.scalar(select(Jurisdiction).where(Jurisdiction.id == current_id))
            if row is None:
                break
            path.append(row)
            current_id = row.geographic_parent_id
        path.reverse()
        return path

    def find_conflicting_document_ids(
        self, *, jurisdiction_id: UUID, slug: str, normalized_url: str | None
    ) -> list[UUID]:
        """Ids of documents in the jurisdiction whose slug or stored normalized URL equals the candidate's.

        The URL arm is left out when the candidate has no normalized URL, so a URL-less candidate matches on the
        slug alone. Ordered by ``created_at, id`` for stability; callers only test membership.
        """
        clash: ColumnElement[bool] = Document.slug == slug
        if normalized_url is not None:
            clash = or_(clash, Document.normalized_url == normalized_url)
        stmt = (
            select(Document.id)
            .where(Document.jurisdiction_id == jurisdiction_id, clash)
            .order_by(Document.created_at, Document.id)
        )
        return list(self._session.scalars(stmt))

    def jurisdiction_exists(self, jurisdiction_id: UUID) -> bool:
        """Return whether a jurisdiction with this id exists."""
        return self._session.scalar(select(Jurisdiction.id).where(Jurisdiction.id == jurisdiction_id)) is not None

    def get_municipality_jurisdiction_id(self, *, municipality_code: str) -> UUID | None:
        """Resolve OpenPLZ municipality code → our jurisdiction UUID."""
        stmt = select(Jurisdiction).where(
            Jurisdiction.kind == JurisdictionKind.MUNICIPALITY,
            Jurisdiction.code == municipality_code,
        )
        row = self._session.scalar(stmt)
        return row.id if row is not None else None

    def get_jurisdiction_for_document(self, document_id: UUID) -> UUID | None:
        """Return the jurisdiction id of a document, or `None` when the document does not exist."""
        return self._session.scalar(select(Document.jurisdiction_id).where(Document.id == document_id))

    def find_requirement(
        self, *, jurisdiction_id: UUID, parent_document_id: UUID, required_document_id: UUID
    ) -> UUID | None:
        """Return the id of the requirement between two documents in a jurisdiction, or `None`."""
        stmt = select(DocumentRequirement.id).where(
            DocumentRequirement.jurisdiction_id == jurisdiction_id,
            DocumentRequirement.parent_document_id == parent_document_id,
            DocumentRequirement.required_document_id == required_document_id,
        )
        return self._session.scalar(stmt)

    def add_requirement(self, requirement: DocumentRequirement) -> DocumentRequirement:
        """Insert a requirement and flush it so its id is available to the caller."""
        self._session.add(requirement)
        self._session.flush()
        return requirement

    def member_candidate_ids(self, document_ids: Sequence[UUID]) -> dict[UUID, list[UUID]]:
        """Return the member candidate ids of each document in ``document_ids``, in id order, in one query."""
        if not document_ids:
            return {}
        stmt = (
            select(DocumentMember.document_id, DocumentMember.candidate_id)
            .where(DocumentMember.document_id.in_(document_ids))
            .order_by(DocumentMember.candidate_id)
        )
        grouped: dict[UUID, list[UUID]] = {}
        for document_id, candidate_id in self._session.execute(stmt).tuples():
            grouped.setdefault(document_id, []).append(candidate_id)
        return grouped

    def member_mentions(self, document_ids: Sequence[UUID]) -> dict[UUID, list[MemberMentionRef]]:
        """Return the mentions of the members of each document, best role first, in one query; each names its bundle slot.

        Each ref carries the German title of its procedure. A document with no member mention has no entry.
        """
        if not document_ids:
            return {}
        stmt = (
            select(
                DocumentMember.document_id,
                role_rank_column().label("role_rank"),
                Mention.catalogue_service_id,
                Mention.role,
                Mention.source_field,
                CatalogueService.title_i18n,
                Candidate.excerpt_bundle_storage_key,
                Candidate.excerpt_bundle_sha256,
                Candidate.excerpt_bundle_size_bytes,
            )
            .join(Mention, Mention.candidate_id == DocumentMember.candidate_id)
            .join(CatalogueService, CatalogueService.id == Mention.catalogue_service_id)
            .join(Candidate, Candidate.id == DocumentMember.candidate_id)
            .where(DocumentMember.document_id.in_(document_ids))
            .order_by(role_rank_column(), Mention.created_at, Mention.id)
        )
        grouped: dict[UUID, list[MemberMentionRef]] = {}
        for raw in self._session.execute(stmt).tuples():
            row = _MemberRow(*raw)
            grouped.setdefault(row.document_id, []).append(_member_ref(row))
        return grouped

    def member_card_rows(self, candidate_ids: Sequence[UUID], category_codes: Sequence[str]) -> list[CardRow]:
        """Return the card rows of ``candidate_ids``; the confidence is the best score among ``category_codes``, else overall.

        An empty id list runs no query, so a memberless document costs nothing here.
        """
        if not candidate_ids:
            return []
        relations = CardRelations.build(PublicCandidateFilter(category_codes=tuple(category_codes)))
        stmt = relations.cards().where(Candidate.id.in_(candidate_ids))
        return [CardRow(*row) for row in self._session.execute(stmt).all()]

    def category_links(self, document_ids: Sequence[UUID]) -> dict[UUID, list[tuple[Category, float]]]:
        """Return the category links of each document in ``document_ids`` with their confidence, in one query."""
        if not document_ids:
            return {}
        stmt = (
            select(document_category.c.document_id, Category, document_category.c.confidence)
            .join(Category, Category.id == document_category.c.category_id)
            .where(document_category.c.document_id.in_(document_ids))
        )
        grouped: dict[UUID, list[tuple[Category, float]]] = {}
        for document_id, category, confidence in self._session.execute(stmt).tuples():
            grouped.setdefault(document_id, []).append((category, confidence))
        return grouped

    def groups_of(self, group_ids: Set[UUID]) -> dict[UUID, DocumentGroup]:
        """Return the document groups with the ids in ``group_ids``, in one query; unknown ids are absent."""
        if not group_ids:
            return {}
        stmt = select(DocumentGroup).where(DocumentGroup.id.in_(group_ids))
        return {group.id: group for group in self._session.scalars(stmt)}

    def requirement_edge_exists(self, *, parent_document_id: UUID, required_document_id: UUID) -> bool:
        """Whether `parent_document_id` already directly requires `required_document_id`, in any jurisdiction."""
        stmt = select(DocumentRequirement.id).where(
            DocumentRequirement.parent_document_id == parent_document_id,
            DocumentRequirement.required_document_id == required_document_id,
        )
        return self._session.scalar(stmt) is not None

    def requirements_with_notes_of(self, document_ids: Sequence[UUID]) -> dict[UUID, list[DocumentRequirement]]:
        """Return the requirement edges with a notes pointer that each document in ``document_ids`` requires, in one query.

        The notes stay in their blobs; the caller reads them through the pointers. A document with no notes has no entry.
        """
        if not document_ids:
            return {}
        stmt = select(DocumentRequirement).where(
            DocumentRequirement.parent_document_id.in_(document_ids),
            DocumentRequirement.notes_storage_key.is_not(None),
        )
        grouped: dict[UUID, list[DocumentRequirement]] = {}
        for edge in self._session.scalars(stmt):
            grouped.setdefault(edge.parent_document_id, []).append(edge)
        return grouped

    def member_translations_in(self, document_ids: Sequence[UUID], code: str) -> dict[UUID, list[MemberTranslation]]:
        """Return the translated title and description in ``code`` of each member of each document, in one query.

        A member with no translation row in ``code`` has no entry. German is the source, never a target, so it answers
        empty without a query.
        """
        if not document_ids or code == DEFAULT_LOCALE:
            return {}
        stmt = (
            select(DocumentMember.document_id, Translation.candidate_id, Translation.title, Translation.description)
            .join(Translation, Translation.candidate_id == DocumentMember.candidate_id)
            .where(DocumentMember.document_id.in_(document_ids), Translation.locale == code)
        )
        grouped: dict[UUID, list[MemberTranslation]] = {}
        for document_id, candidate_id, title, description in self._session.execute(stmt).tuples():
            grouped.setdefault(document_id, []).append(MemberTranslation(candidate_id, title, description))
        return grouped


CentroidQuery = Callable[[str], Subquery]
"""The centroid query of document resolution: one row per live document, with its ``document_id`` and ``centroid``."""


class DocumentRelatedRepository:
    """Group membership and centroid similarity of documents, read through the injected centroid query."""

    def __init__(self, session: Session, centroids: CentroidQuery, model: str) -> None:
        """Bind the repository to its session, the centroid query the provider injects and the embedding model."""
        self._session = session
        self._centroids = centroids
        self._model = model

    def group_id_of(self, document_id: UUID) -> UUID | None:
        """Return the group of ``document_id``, or ``None`` when it has none."""
        return self._session.scalar(select(Document.group_id).where(Document.id == document_id))

    def group_member_ids(self, group_id: UUID) -> list[UUID]:
        """Return the ids of the live documents in ``group_id``, in id order."""
        stmt = select(Document.id).where(Document.group_id == group_id, Document.merged_into_id.is_(None))
        return list(self._session.scalars(stmt.order_by(Document.id)))

    def similarities(self, document_id: UUID, sibling_ids: Sequence[UUID]) -> dict[UUID, float]:
        """Return the cosine similarity of the centroid of ``document_id`` to each sibling that has a centroid.

        A sibling with no centroid, such as one with no embedded member, is absent from the result.
        """
        if not sibling_ids:
            return {}
        target = self._centroids(self._model).alias("target_centroid")
        sibling = self._centroids(self._model).alias("sibling_centroid")
        similarity = 1.0 - sibling.c.centroid.cosine_distance(target.c.centroid)
        stmt = (
            select(sibling.c.document_id, similarity.label("similarity"))
            .select_from(sibling)
            .join(target, true())
            .where(target.c.document_id == document_id, sibling.c.document_id.in_(list(sibling_ids)))
        )
        return {row.document_id: float(row.similarity) for row in self._session.execute(stmt)}
