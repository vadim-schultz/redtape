"""Read model of a document one requirement edge away, lifted from the candidate edges behind it."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.discovery import DiscoveryEdgeBasis
from app.shared.locale import DEFAULT_LOCALE


class DocumentNeighbour(BaseModel):
    """A document that another document requires (ingress) or that requires it (egress).

    The evidence is that of the oldest candidate edge between the two documents. ``is_optional`` is true only when
    every candidate edge between them is optional. ``title``, ``description`` and ``procedure_title`` are in
    ``text_locale``: the request locale when all three have a value there, German for all three otherwise (L2d).
    """

    model_config = ConfigDict(from_attributes=False)

    id: UUID
    slug: str
    title: str
    description: str
    condition: str | None
    is_optional: bool
    excerpt: str
    basis: DiscoveryEdgeBasis
    procedure_title: str
    text_locale: str = DEFAULT_LOCALE
