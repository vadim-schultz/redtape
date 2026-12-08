"""Document scope: the lowest common ancestor of the jurisdictions of a document's members."""

from __future__ import annotations

from app.features.resolution.repositories.scope import document_scope
from app.models.jurisdiction import JurisdictionKind
from sqlalchemy.orm import Session

from features.resolution.repositories.support import (
    assign,
    make_candidate,
    make_document,
    make_jurisdiction,
    make_run,
)


def test_scope_is_lowest_common_ancestor_of_members(db_session: Session) -> None:
    """Happy path: members in two Länder give the scope of the country that contains both."""
    country = make_jurisdiction(db_session)
    berlin_state = make_jurisdiction(db_session, kind=JurisdictionKind.REGION, parent=country)
    berlin = make_jurisdiction(db_session, kind=JurisdictionKind.MUNICIPALITY, parent=berlin_state)
    bavaria = make_jurisdiction(db_session, kind=JurisdictionKind.REGION, parent=country)
    munich = make_jurisdiction(db_session, kind=JurisdictionKind.MUNICIPALITY, parent=bavaria)
    run = make_run(db_session)
    document = make_document(db_session, country)
    assign(db_session, make_candidate(db_session, berlin), document, run)
    assign(db_session, make_candidate(db_session, munich), document, run)

    assert document_scope(db_session, document_id=document.id) == country.id


def test_scope_with_no_members_is_absent(db_session: Session) -> None:
    """Negative path: a document without members has no scope."""
    country = make_jurisdiction(db_session)
    document = make_document(db_session, country)

    assert document_scope(db_session, document_id=document.id) is None
