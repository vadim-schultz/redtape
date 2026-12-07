"""Edge neighbourhood: the documents at the far ends of the requirement edges of some candidates."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from dataclasses import dataclass

from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class EdgeEnd:
    """One far end of a requirement edge: the candidate on the near side, the far candidate and its document."""

    near_candidate_id: uuid.UUID
    far_candidate_id: uuid.UUID
    document_id: uuid.UUID


def edge_neighbourhood(session: Session, *, candidate_ids: Collection[uuid.UUID]) -> list[EdgeEnd]:
    """Return the edges of ``candidate_ids`` in both directions, each with its far end mapped to a document.

    A far end without a membership is dropped.
    """
    raise NotImplementedError
