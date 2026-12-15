"""Read model of the related documents: the siblings of a document in its group, as cards."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.schema.document.read import DocumentCard


class DocumentRelatedResponse(BaseModel):
    """The siblings of one document as cards, most similar first.

    ``group_total`` counts every live member of the group, the document itself included. A document with no group has
    no items and a ``group_total`` of zero.
    """

    model_config = ConfigDict(from_attributes=False)

    items: list[DocumentCard]
    group_total: int
