"""Persistence for documents, their category links, direct requirements and the jurisdiction tree."""

from __future__ import annotations

from collections.abc import Sequence, Set
from uuid import UUID

from sqlalchemy import ColumnElement, Select, func, or_, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql.expression import Subquery

from app.features.candidates.repositories.cards import CardRelations, CardRow
from app.features.candidates.repositories.public_filter import PublicCandidateFilter
from app.features.candidates.repositories.public_scores import best_scores
from app.features.discovery.repositories.candidate_tag_scores import tag_scores_subquery
from app.models.discovery import DiscoveryDocumentCandidate as Candidate
from app.models.document import Document, DocumentRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentGroup, DocumentMember, DocumentOrigin
from app.models.taxonomy import Category, document_category


def _visible() -> list[ColumnElement[bool]]:
    """Hide a tombstoned document, and a resolved document with no member; a suggestion stays listed as before.

    Suggestion documents are outside the resolved-membership rule: a promoted suggestion with no members is shown.
    """
    members = select(DocumentMember.document_id)
    return [
        Document.merged_into_id.is_(None),
        or_(Document.origin == DocumentOrigin.SUGGESTION, Document.id.in_(members)),
    ]


def _member_best(codes: Sequence[str]) -> Subquery:
    """Return ``(document_id, best)``: the best member score per document among ``codes``, in one grouped pass.

    The score relation is grouped once by candidate (``best_scores``), then once by document. A document without a
    member scoring in ``codes`` has no row, so the outer join leaves its ``best`` empty.
    """
    scores = best_scores(tag_scores_subquery(), tuple(codes))
    return (
        select(DocumentMember.document_id.label("document_id"), func.max(scores.c.best).label("best"))
        .join(scores, scores.c.candidate_id == DocumentMember.candidate_id)
        .group_by(DocumentMember.document_id)
        .subquery("member_best")
    )


def _narrow(stmt: Select, category_ids: Sequence[UUID], category_codes: Sequence[str]) -> Select:
    """Keep the documents that a category link or a member score puts in the selected categories.

    The two sources are OR-ed: a suggestion linked to a category and a resolved document with a member in it are both
    kept. With no codes and no ids, every document is kept.
    """
    if not category_codes:
        return stmt.where(_linked(category_ids)) if category_ids else stmt
    return _narrow_by_members(stmt, category_ids, category_codes)


def _narrow_by_members(stmt: Select, category_ids: Sequence[UUID], category_codes: Sequence[str]) -> Select:
    """Join the grouped member scores, and keep the documents with a matching member or a matching link."""
    member_best = _member_best(category_codes)
    arms: list[ColumnElement[bool]] = [member_best.c.best.is_not(None)]
    if category_ids:
        arms.append(_linked(category_ids))
    return stmt.outerjoin(member_best, member_best.c.document_id == Document.id).where(or_(*arms))


def _linked(category_ids: Sequence[UUID]) -> ColumnElement[bool]:
    """Return the condition that a category link of the document names any of ``category_ids``."""
    return (
        select(1)
        .where(document_category.c.document_id == Document.id, document_category.c.category_id.in_(category_ids))
        .exists()
    )


def _order_by(category_ids: Sequence[UUID]) -> tuple:
    """Order by slug, or by the highest matched category confidence first with the slug as the tiebreak."""
    if not category_ids:
        return (Document.slug.asc(),)
    link = document_category
    max_confidence = (
        select(func.max(link.c.confidence))
        .where(link.c.document_id == Document.id, link.c.category_id.in_(category_ids))
        .scalar_subquery()
    )
    return (max_confidence.desc(), Document.slug.asc())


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


class DocumentRepository:
    """Persistence for documents and direct requirements."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the request's database session."""
        self._session = session

    def _base_select(
        self, jurisdiction_id: UUID | None, category_ids: Sequence[UUID], category_codes: Sequence[str]
    ) -> Select:
        stmt = select(Document).where(*_visible()).order_by(*_order_by(category_ids))
        if jurisdiction_id is not None:
            stmt = stmt.where(Document.jurisdiction_id == jurisdiction_id)
        return _narrow(stmt, category_ids, category_codes)

    def count(
        self,
        *,
        jurisdiction_id: UUID | None,
        category_ids: Sequence[UUID] = (),
        category_codes: Sequence[str] = (),
    ) -> int:
        """Count documents matching the jurisdiction and category filters, ignoring pagination."""
        filtered = self._base_select(jurisdiction_id, category_ids, category_codes).order_by(None).subquery()
        return int(self._session.scalar(select(func.count()).select_from(filtered)) or 0)

    def list_page(
        self,
        *,
        jurisdiction_id: UUID | None,
        offset: int,
        limit: int,
        category_ids: Sequence[UUID] = (),
        category_codes: Sequence[str] = (),
    ) -> list[Document]:
        """Return one page of matching documents in the repository ordering."""
        stmt = self._base_select(jurisdiction_id, category_ids, category_codes).offset(offset).limit(limit)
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

    def get_by_id(self, document_id: UUID) -> Document | None:
        """Return the document with its requirements and categories eager-loaded, or `None` when absent."""
        stmt = (
            select(Document)
            .options(
                selectinload(Document.outgoing_requirements).selectinload(DocumentRequirement.required_document),
                selectinload(Document.categories),
            )
            .where(Document.id == document_id)
        )
        return self._session.scalar(stmt)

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
