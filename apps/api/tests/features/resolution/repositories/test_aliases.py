"""Alias lookup: the documents whose alias has the looked-up locale and normalised text."""

from __future__ import annotations

from app.features.resolution.repositories.aliases import AliasMatch, aliases_matching
from sqlalchemy.orm import Session

from features.resolution.repositories.support import make_alias, make_document, make_jurisdiction


def test_alias_lookup_finds_exact_normalized_match(db_session: Session) -> None:
    """Happy path: an alias with the same locale and normalised text is found, with its document and confidence."""
    jurisdiction = make_jurisdiction(db_session)
    document = make_document(db_session, jurisdiction)
    make_alias(db_session, document, locale="de", normalized_text="reisepass", confidence=0.9)

    found = aliases_matching(db_session, locale="de", normalized_text="reisepass")

    assert found == [AliasMatch(document_id=document.id, confidence=0.9)]


def test_alias_lookup_misses_a_different_normalized_text(db_session: Session) -> None:
    """Negative path: a near-miss normalised text, one letter longer, finds no alias."""
    jurisdiction = make_jurisdiction(db_session)
    document = make_document(db_session, jurisdiction)
    make_alias(db_session, document, locale="de", normalized_text="reisepass")

    found = aliases_matching(db_session, locale="de", normalized_text="reisepasse")

    assert found == []


def test_alias_lookup_returns_the_live_document_beside_a_tombstoned_one(db_session: Session) -> None:
    """Happy path, data-design finding DD1 and I3: a merged-away document is skipped and the live survivor is found."""
    jurisdiction = make_jurisdiction(db_session)
    survivor = make_document(db_session, jurisdiction)
    tombstone = make_document(db_session, jurisdiction)
    make_alias(db_session, survivor, locale="de", normalized_text="reisepass", confidence=0.9)
    make_alias(db_session, tombstone, locale="de", normalized_text="reisepass", confidence=0.8)
    tombstone.merged_into_id = survivor.id
    db_session.flush()

    found = aliases_matching(db_session, locale="de", normalized_text="reisepass")

    assert found == [AliasMatch(document_id=survivor.id, confidence=0.9)]


def test_alias_of_a_tombstoned_document_is_not_returned(db_session: Session) -> None:
    """Negative path, data-design finding DD1 and I3: an alias whose only document is tombstoned is no hit."""
    jurisdiction = make_jurisdiction(db_session)
    survivor = make_document(db_session, jurisdiction)
    tombstone = make_document(db_session, jurisdiction)
    make_alias(db_session, tombstone, locale="de", normalized_text="reisepass")
    tombstone.merged_into_id = survivor.id
    db_session.flush()

    found = aliases_matching(db_session, locale="de", normalized_text="reisepass")

    assert found == []
