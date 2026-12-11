"""Read queries of the related documents: the live members of a group and the centroid similarity of its siblings."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from uuid import UUID

from app.models.document import Document
from sqlalchemy import select, true
from sqlalchemy.orm import Session
from sqlalchemy.sql.expression import Subquery

CentroidQuery = Callable[[str], Subquery]
"""The centroid query of document resolution: one row per live document, with its ``document_id`` and ``centroid``."""


class DocumentRelatedRepository:
    """Group membership and centroid similarity of documents, read through the injected centroid query."""

    def __init__(self, session: Session, centroids: CentroidQuery, model: str) -> None:
        """Bind the repository to its session, to the centroid query that the provider injects and to the embedding model."""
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
