"""Group rows: the exact cosine scan over document centroids, and the writes that link each group's members."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from pgvector.sqlalchemy import HALFVEC
from sqlalchemy import and_, delete, func, select, type_coerce, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from sqlalchemy.sql.expression import Subquery

from app.features.resolution.domain.groups import CentroidPair, GroupPlan
from app.models.document import Document
from app.models.resolution import DocumentGroup, DocumentMember
from app.models.search import CANONICAL_LOCALE, EMBEDDING_DIM, CandidateEmbedding


def centroid_pairs(session: Session, *, model: str, threshold: float) -> list[CentroidPair]:
    """Return every pair of live documents whose centroids have a cosine at or above ``threshold``.

    The scan is exact: each centroid meets every other one in the query, with no index that could miss a pair.
    """
    first = _centroids(model).alias("first_centroid")
    second = _centroids(model).alias("second_centroid")
    similarity = 1.0 - first.c.centroid.cosine_distance(second.c.centroid)
    stmt = select(first.c.document_id, second.c.document_id, similarity.label("similarity")).where(
        first.c.document_id < second.c.document_id, similarity >= threshold
    )
    return [
        CentroidPair(left=left, right=right, similarity=float(score))
        for left, right, score in session.execute(stmt).all()
    ]


def write_groups(session: Session, plans: Sequence[GroupPlan]) -> None:
    """Hold exactly the groups of ``plans``: link each plan's members to its group, then dissolve the other groups."""
    kept = [_link(session, plan) for plan in plans]
    _dissolve_except(session, kept)
    session.flush()


def _link(session: Session, plan: GroupPlan) -> uuid.UUID:
    """Create the group row of ``plan`` when it is missing, set the group of its members, and return the group id."""
    group_id = _group_id(session, plan.code)
    session.execute(
        update(Document)
        .where(Document.id.in_(plan.members), Document.merged_into_id.is_(None))
        .values(group_id=group_id)
    )
    return group_id


def _dissolve_except(session: Session, kept: Sequence[uuid.UUID]) -> None:
    """Clear the group of every document whose group is not in ``kept``, then delete the groups that nothing holds."""
    session.execute(
        update(Document).where(Document.group_id.is_not(None), Document.group_id.not_in(kept)).values(group_id=None)
    )
    session.execute(delete(DocumentGroup).where(DocumentGroup.id.not_in(kept)))


def _centroids(model: str) -> Subquery:
    """Return one row per live document: the mean of its members' embeddings for ``model`` in the canonical locale."""
    mean = type_coerce(func.avg(CandidateEmbedding.embedding), HALFVEC(EMBEDDING_DIM))
    return (
        select(DocumentMember.document_id.label("document_id"), mean.label("centroid"))
        .join(Document, Document.id == DocumentMember.document_id)
        .join(
            CandidateEmbedding,
            and_(
                CandidateEmbedding.candidate_id == DocumentMember.candidate_id,
                CandidateEmbedding.model == model,
                CandidateEmbedding.locale == CANONICAL_LOCALE,
            ),
        )
        .where(Document.merged_into_id.is_(None))
        .group_by(DocumentMember.document_id)
        .subquery("centroids")
    )


def _group_id(session: Session, code: str) -> uuid.UUID:
    """Return the id of the group named ``code``, inserting it without a label when it does not exist yet."""
    session.execute(
        pg_insert(DocumentGroup)
        .values(id=uuid.uuid4(), code=code, label_i18n={})
        .on_conflict_do_nothing(index_elements=["code"])
    )
    group_id = session.scalar(select(DocumentGroup.id).where(DocumentGroup.code == code))
    if group_id is None:
        raise LookupError(f"document group {code} is neither inserted nor present")
    return group_id
