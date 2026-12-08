"""Document groups: documents with close centroids share one group, and a group never changes membership.

The identity vectors share one axis, so any two of them have cosine ``SHARED * SHARED``, which clears the group
threshold ``GROUP_THRESHOLD``. A stranger vector sits on an axis that no identity vector uses, so its
cosine with every identity vector is zero.
"""

from __future__ import annotations

import math
import uuid
from typing import Final

import pytest
from app.config import Settings
from app.features.resolution.domain.groups import GroupPlan, group_code
from app.features.resolution.repositories.groups import write_groups
from app.features.resolution.services.groups import GroupPass
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction
from app.models.resolution import DocumentGroup
from app.models.search import EMBEDDING_DIM
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from features.resolution.repositories.support import (
    EMBEDDING_MODEL,
    assign,
    embed,
    make_candidate,
    make_document,
    make_jurisdiction,
    make_run,
)
from features.resolution.services.support import POLICY

SHARED: Final = 0.95
"""The first component of every identity vector; two identity vectors have cosine ``SHARED * SHARED``."""
GROUP_THRESHOLD: Final = 0.5
"""The group threshold of the test passes: below the test policy's accept, and cleared by every identity pair."""


def identity_vector(own_axis: int) -> list[float]:
    """Return a unit vector with the shared first axis and its own axis ``own_axis``."""
    vector = [0.0] * EMBEDDING_DIM
    vector[0] = SHARED
    vector[own_axis] = math.sqrt(1.0 - SHARED * SHARED)
    return vector


def stranger_vector() -> list[float]:
    """Return a unit vector on the last axis, which no identity vector uses."""
    vector = [0.0] * EMBEDDING_DIM
    vector[EMBEDDING_DIM - 1] = 1.0
    return vector


def pair_vectors(cosine: float, axis: int) -> tuple[list[float], list[float]]:
    """Return two unit vectors on axes ``axis`` and ``axis + 1`` whose cosine is ``cosine``."""
    first = [0.0] * EMBEDDING_DIM
    first[axis] = 1.0
    second = [0.0] * EMBEDDING_DIM
    second[axis] = cosine
    second[axis + 1] = math.sqrt(1.0 - cosine * cosine)
    return first, second


def document_with_vector(session: Session, jurisdiction: Jurisdiction, vector: list[float]) -> Document:
    """Return a document whose one member has ``vector`` as its embedding."""
    run = make_run(session)
    candidate = make_candidate(session, jurisdiction)
    embed(session, candidate, vector)
    document = make_document(session, jurisdiction)
    assign(session, candidate, document, run)
    return document


def group_of(session: Session, document: Document) -> uuid.UUID | None:
    """Return the group of ``document`` as the database holds it now."""
    return session.scalar(select(Document.group_id).where(Document.id == document.id))


def test_three_identity_documents_land_in_one_group(db_session: Session) -> None:
    """Three documents with close centroids share one group, and no document of them is left out."""
    jurisdiction = make_jurisdiction(db_session)
    documents = [document_with_vector(db_session, jurisdiction, identity_vector(axis)) for axis in (1, 2, 3)]

    GroupPass(POLICY, threshold=GROUP_THRESHOLD).run(db_session)

    groups = {group_of(db_session, document) for document in documents}
    assert len(groups) == 1
    assert None not in groups


def test_dissimilar_document_stays_ungrouped(db_session: Session) -> None:
    """A document far from every other stays ungrouped, while the close pair next to it still forms a group."""
    jurisdiction = make_jurisdiction(db_session)
    pair = [document_with_vector(db_session, jurisdiction, identity_vector(axis)) for axis in (1, 2)]
    stranger = document_with_vector(db_session, jurisdiction, stranger_vector())

    GroupPass(POLICY, threshold=GROUP_THRESHOLD).run(db_session)

    assert group_of(db_session, pair[0]) is not None
    assert group_of(db_session, pair[0]) == group_of(db_session, pair[1])
    assert group_of(db_session, stranger) is None


def test_group_of_two_documents_is_kept(db_session: Session) -> None:
    """A group of two documents is kept: both hold it, and a second pass over the same documents keeps its id.

    Partner added at conversion (C-10): the happy path of the dissolve loop.
    """
    jurisdiction = make_jurisdiction(db_session)
    pair = [document_with_vector(db_session, jurisdiction, identity_vector(axis)) for axis in (1, 2)]

    GroupPass(POLICY, threshold=GROUP_THRESHOLD).run(db_session)
    first = group_of(db_session, pair[0])
    GroupPass(POLICY, threshold=GROUP_THRESHOLD).run(db_session)

    assert first is not None
    assert group_of(db_session, pair[0]) == group_of(db_session, pair[1]) == first
    assert db_session.scalar(select(func.count()).select_from(DocumentGroup)) == 1


def test_single_document_group_is_dissolved(db_session: Session) -> None:
    """A group that holds one document is dissolved: the document loses it, and the empty group row is deleted."""
    jurisdiction = make_jurisdiction(db_session)
    lone = document_with_vector(db_session, jurisdiction, identity_vector(1))
    group = DocumentGroup(code="group-left-alone", label_i18n={})
    db_session.add(group)
    db_session.flush()
    lone.group_id = group.id
    db_session.flush()

    GroupPass(POLICY, threshold=GROUP_THRESHOLD).run(db_session)

    assert group_of(db_session, lone) is None
    assert db_session.scalar(select(func.count()).select_from(DocumentGroup).where(DocumentGroup.id == group.id)) == 0


def test_write_links_every_live_member_of_a_plan(db_session: Session) -> None:
    """Valid input: a plan of two live documents links both of them to the group the plan names."""
    jurisdiction = make_jurisdiction(db_session)
    pair = [document_with_vector(db_session, jurisdiction, identity_vector(axis)) for axis in (1, 2)]
    members = tuple(sorted(document.id for document in pair))

    write_groups(db_session, [GroupPlan(code=group_code(members), members=members, confidence=0.9)])

    groups = {group_of(db_session, document) for document in pair}
    assert len(groups) == 1
    assert None not in groups


def test_write_never_links_a_merged_document(db_session: Session) -> None:
    """Invalid input: a plan that names a document merged away after its snapshot links the live member only."""
    jurisdiction = make_jurisdiction(db_session)
    live = document_with_vector(db_session, jurisdiction, identity_vector(1))
    merged = document_with_vector(db_session, jurisdiction, identity_vector(2))
    merged.merged_into_id = live.id
    db_session.flush()
    members = tuple(sorted((live.id, merged.id)))

    write_groups(db_session, [GroupPlan(code=group_code(members), members=members, confidence=0.9)])

    assert group_of(db_session, live) is not None
    assert group_of(db_session, merged) is None


def test_group_pass_uses_the_configured_threshold(db_session: Session) -> None:
    """Happy path: the pass built from the settings links a pair at 0.85 and leaves a pair at 0.78 ungrouped."""
    from app.features.resolution.dependencies import build_group_pass

    source = Settings(_env_file=None, embedding_model=EMBEDDING_MODEL)
    jurisdiction = make_jurisdiction(db_session)
    linked = [document_with_vector(db_session, jurisdiction, vector) for vector in pair_vectors(0.85, 1)]
    unlinked = [document_with_vector(db_session, jurisdiction, vector) for vector in pair_vectors(0.78, 3)]

    build_group_pass(source).run(db_session)

    assert group_of(db_session, linked[0]) is not None
    assert group_of(db_session, linked[0]) == group_of(db_session, linked[1])
    assert group_of(db_session, unlinked[0]) is None
    assert group_of(db_session, unlinked[1]) is None


def test_group_pass_with_no_threshold_does_not_fall_back_to_the_merge_floor() -> None:
    """Invalid input: a pass built without a threshold fails at construction, so it never runs at the merge floor."""
    with pytest.raises(TypeError, match="threshold"):
        GroupPass(POLICY)
