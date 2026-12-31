"""Registry categories: a refresh gives each registry item the life-situation categories of its services' paths (D4a, step 1)."""

from __future__ import annotations

from app.models.jurisdiction import Jurisdiction
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from features.items.machine_support import listed_ids, refresh, register, upsert_service

BIRTH_LEAF = {"parent_code": "1010000", "leaf_code": "1010100"}
MARRIAGE_LEAF = {"parent_code": "1020000", "leaf_code": "1020300"}
UNMAPPED_LEAF = {"parent_code": "1010000", "leaf_code": "9999999"}
WRONG_PARENT_LEAF = {"parent_code": "1020000", "leaf_code": "1010100"}


def test_a_category_filter_lists_the_registry_items_of_that_life_situation(
    machine_client: TestClient[Litestar], machine_key: str, db_session: Session, country: Jurisdiction
) -> None:
    """Happy path: a service with a birth path and a marriage path lists its item under both category filters."""
    owner = register(db_session, country, "Geburtsurkunde", "14000000000001")
    upsert_service(machine_client, machine_key, country, "14000000000001", paths=[BIRTH_LEAF, MARRIAGE_LEAF])

    refresh(machine_client, machine_key)

    for filter_form in (False, True):
        assert str(owner.id) in listed_ids(machine_client, "birth-and-parenthood", filter_form=filter_form)
        assert str(owner.id) in listed_ids(machine_client, "marriage-and-partnership", filter_form=filter_form)


def test_a_category_filter_leaves_out_other_items_and_unmapped_leaves(
    machine_client: TestClient[Litestar], machine_key: str, db_session: Session, country: Jurisdiction
) -> None:
    """Negative path: an item of another life situation, an unmapped leaf and a leaf under the wrong parent add no birth link."""
    birth = register(db_session, country, "Geburtsurkunde", "14000000000002")
    marriage = register(db_session, country, "Heiratsurkunde", "14000000000003")
    unmapped = register(db_session, country, "Sonderantrag", "14000000000004")
    upsert_service(machine_client, machine_key, country, "14000000000002", paths=[BIRTH_LEAF])
    upsert_service(machine_client, machine_key, country, "14000000000003", paths=[MARRIAGE_LEAF])
    upsert_service(machine_client, machine_key, country, "14000000000004", paths=[UNMAPPED_LEAF, WRONG_PARENT_LEAF])

    refresh(machine_client, machine_key)

    listed = listed_ids(machine_client, "birth-and-parenthood")
    assert str(birth.id) in listed
    assert str(marriage.id) not in listed
    assert str(unmapped.id) not in listed


def test_a_service_without_stored_paths_adds_no_category(
    machine_client: TestClient[Litestar], machine_key: str, db_session: Session, country: Jurisdiction
) -> None:
    """Negative path: a service whose batch sends no paths gives its item no category, and the refresh counts none."""
    owner = register(db_session, country, "Meldebescheinigung", "14000000000005")
    upsert_service(machine_client, machine_key, country, "14000000000005")

    body = refresh(machine_client, machine_key)

    assert body["categories"] == 0
    assert str(owner.id) not in listed_ids(machine_client, "birth-and-parenthood")


def test_a_second_refresh_writes_nothing(
    machine_client: TestClient[Litestar], machine_key: str, db_session: Session, country: Jurisdiction
) -> None:
    """Regression: a repeat refresh of unchanged paths changes no category row and reports no change."""
    register(db_session, country, "Geburtsurkunde", "14000000000006")
    upsert_service(machine_client, machine_key, country, "14000000000006", paths=[BIRTH_LEAF, MARRIAGE_LEAF])
    first = refresh(machine_client, machine_key)
    assert first["categories"] == 2

    second = refresh(machine_client, machine_key)

    assert second["categories"] == 0
