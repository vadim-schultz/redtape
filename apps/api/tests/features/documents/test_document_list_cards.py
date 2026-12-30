"""The document list returns cards of visible documents, with category filter, sort and paging."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime

import pytest
from app.db import engine as db_engine
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.promotion import store_description_texts
from app.main import create_app
from app.models.discovery import DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import AssignmentMethod, DocumentGroup, DocumentMember, DocumentOrigin, ResolutionRun
from app.models.taxonomy import Category
from litestar import Litestar
from litestar.testing import TestClient
from scripts.seed_taxonomy import seed_canonical_taxonomy
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from candidates_public_world import HOUSING, Scene
from search_support import search_store

URL = "/api/v1/documents"
IDENTITY = "identity-and-documents"
# A root category that is not a descendant of HOUSING; it serves the negative cases.


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    """A client with no auth patches: the document list is public; its object store is the shared search store."""
    seed_canonical_taxonomy(db_session)
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    monkeypatch.setattr("app.shared.object_store.provider.get_object_store", lambda *_args, **_kwargs: search_store())
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def scene(db_session: Session) -> Scene:
    """One jurisdiction with candidates and their category scores."""
    return Scene(db_session)


@contextmanager
def _counted_statements() -> Iterator[list[str]]:
    """Record the SQL statements the engine runs inside the block."""
    statements: list[str] = []

    def record(conn: object, cursor: object, statement: str, parameters: object, context: object, many: bool) -> None:
        """Keep the text of one statement."""
        statements.append(statement)

    event.listen(db_engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(db_engine, "before_cursor_execute", record)


def _document(
    session: Session,
    scene: Scene,
    slug: str,
    members: Sequence[DiscoveryDocumentCandidate],
    *,
    merged_into: Document | None = None,
    origin: DocumentOrigin = DocumentOrigin.RESOLVED,
    created_at: datetime | None = None,
    title: dict[str, str] | None = None,
    group: DocumentGroup | None = None,
) -> Document:
    """Persist a document whose members are ``members``, one resolution run and one assignment per member."""
    document = Document(
        jurisdiction_id=scene.jurisdiction.id,
        slug=slug,
        title_i18n=title or {"de": slug},
        merged_into_id=None if merged_into is None else merged_into.id,
        origin=origin,
        group_id=None if group is None else group.id,
    )
    if created_at is not None:
        document.created_at = created_at
    session.add(document)
    session.flush()
    run = ResolutionRun(algorithm_version="test", calibration_version="test")
    session.add(run)
    session.flush()
    for candidate in members:
        session.add(
            DocumentMember(
                candidate_id=candidate.id,
                document_id=document.id,
                confidence=1.0,
                method=AssignmentMethod.SINGLETON,
                run_id=run.id,
            )
        )
    session.flush()
    return document


def test_tombstoned_and_memberless_documents_are_not_listed(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """Only the live resolved document with a member is listed.

    A tombstone is hidden, and so is a resolved document with no member. Suggestion documents are outside this
    rule: one without members stays listed, as the partner test below checks.
    """
    live = _document(db_session, scene, "live", [scene.scored("live-candidate", categories={HOUSING: 0.8})])
    _document(
        db_session, scene, "tombstoned", [scene.scored("old-candidate", categories={HOUSING: 0.7})], merged_into=live
    )
    _document(db_session, scene, "memberless", [], origin=DocumentOrigin.RESOLVED)

    body = client.get(URL).json()

    assert [item["slug"] for item in body["items"]] == ["live"]
    assert body["total"] == 1


def test_suggestion_document_without_members_stays_listed(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A suggestion document with no members is listed, as before the resolver (partner added at implementation)."""
    _document(db_session, scene, "suggested", [], origin=DocumentOrigin.SUGGESTION)

    body = client.get(URL).json()

    assert [item["slug"] for item in body["items"]] == ["suggested"]
    assert body["total"] == 1


def test_list_supports_category_filter_sort_and_paging(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """The category filter matches member scores, sort and paging apply, and each item is a card."""
    _document(db_session, scene, "alpha", [scene.scored("alpha-candidate", categories={HOUSING: 0.9})])
    _document(db_session, scene, "beta", [scene.scored("beta-candidate", categories={IDENTITY: 0.9})])
    _document(db_session, scene, "gamma", [scene.scored("gamma-candidate", categories={HOUSING: 0.4})])
    db_session.flush()
    query = {"filter[category]": HOUSING, "sort_by": "title", "sort_order": "desc", "limit": "1"}

    first = client.get(URL, params=query).json()
    second = client.get(URL, params={**query, "offset": "1"}).json()

    assert first["total"] == 2
    assert [item["slug"] for item in first["items"]] == ["gamma"]
    assert [item["slug"] for item in second["items"]] == ["alpha"]
    card = first["items"][0]
    assert {"confidence", "rating", "flags", "categories", "translation", "group"} <= set(card)
    assert [tag["code"] for tag in card["categories"]] == [HOUSING]


def test_member_category_filter_lists_a_document_once_however_many_members_match(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A document whose two members both score in the category is listed once (DD3, partner added at implementation)."""
    members = [
        scene.scored("first-candidate", categories={HOUSING: 0.9}),
        scene.scored("second-candidate", categories={HOUSING: 0.6}),
    ]
    _document(db_session, scene, "two-matches", members)

    body = client.get(URL, params={"filter[category]": HOUSING}).json()

    assert [item["slug"] for item in body["items"]] == ["two-matches"]
    assert body["total"] == 1


def test_member_category_filter_excludes_documents_whose_members_lack_the_category(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """Only the document with a member scoring in the category is listed, not one whose member scores elsewhere.

    Partner added at implementation. The control document has a member in the filtered category, so the test
    fails unless the member match works.
    """
    _document(db_session, scene, "moving-only", [scene.scored("moving-candidate", categories={IDENTITY: 0.9})])
    _document(db_session, scene, "housing", [scene.scored("housing-candidate", categories={HOUSING: 0.9})])

    body = client.get(URL, params={"filter[category]": HOUSING}).json()

    assert [item["slug"] for item in body["items"]] == ["housing"]


def _linked(session: Session, scene: Scene, slug: str, code: str) -> Document:
    """Persist a suggestion document with a category link to ``code`` and no members, as promotion writes it."""
    category = session.scalars(select(Category).where(Category.code == code)).one()
    document = Document(
        jurisdiction_id=scene.jurisdiction.id,
        slug=slug,
        title_i18n={"de": slug},
        categories=[category],
        origin=DocumentOrigin.SUGGESTION,
    )
    session.add(document)
    session.flush()
    return document


def test_category_filter_matches_document_links_and_member_scores(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A suggestion linked to the category and a resolved document with a member in it are both listed.

    Partner added at implementation. The filter is the union of the two sources, as the chief decided.
    """
    _linked(db_session, scene, "linked", HOUSING)
    _document(db_session, scene, "resolved", [scene.scored("resolved-candidate", categories={HOUSING: 0.8})])

    body = client.get(URL, params={"filter[category]": HOUSING}).json()

    assert sorted(item["slug"] for item in body["items"]) == ["linked", "resolved"]
    assert body["total"] == 2


def test_category_filter_ignores_a_link_to_another_category(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A suggestion linked only to another category is not listed under the filter (partner added at implementation)."""
    _linked(db_session, scene, "identity-link", IDENTITY)

    body = client.get(URL, params={"filter[category]": HOUSING}).json()

    assert body["items"] == []
    assert body["total"] == 0


def test_member_cards_are_read_in_one_query_per_page(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """The statements of a page do not grow with its documents or members (DD3, partner added at implementation)."""
    client.get(URL)
    _document(db_session, scene, "single", [scene.scored("single-candidate", categories={HOUSING: 0.9})])
    db_session.flush()
    with _counted_statements() as one_document:
        client.get(URL)
    for slug in ("first", "second", "third"):
        members = [
            scene.scored(f"{slug}-a", categories={HOUSING: 0.9}),
            scene.scored(f"{slug}-b", categories={HOUSING: 0.4}),
        ]
        _document(db_session, scene, slug, members)
    with _counted_statements() as three_documents:
        client.get(URL)

    assert len(three_documents) == len(one_document)


def test_member_card_read_with_no_ids_runs_no_query(db_session: Session) -> None:
    """A page with no member ids reads no card and runs no statement (DD3, partner added at implementation)."""
    with _counted_statements() as statements:
        rows = DocumentRepository(db_session).member_card_rows([], [])

    assert rows == []
    assert statements == []


def _sortable(session: Session, scene: Scene) -> None:
    """Persist three resolved documents whose sort keys give three different orders.

    ``bravo`` has the most mentions, ``alpha`` the highest confidence, and ``charlie`` the earliest creation. The extra
    mentions carry no category, so they count as mentions without changing any category score. The three have equal
    completeness, so the completeness order falls back to mentions.
    """
    procedure = scene.procedure()
    bravo = scene.scored("bravo-candidate", categories={HOUSING: 0.5})
    for _ in range(2):
        scene.mention(bravo, procedure)
    charlie = scene.scored("charlie-candidate", categories={HOUSING: 0.7})
    scene.mention(charlie, procedure)
    _document(session, scene, "bravo", [bravo], created_at=datetime(2026, 1, 2, tzinfo=UTC))
    _document(
        session,
        scene,
        "alpha",
        [scene.scored("alpha-candidate", categories={HOUSING: 0.9})],
        created_at=datetime(2026, 1, 3, tzinfo=UTC),
    )
    _document(session, scene, "charlie", [charlie], created_at=datetime(2026, 1, 1, tzinfo=UTC))
    session.flush()


@pytest.mark.parametrize(
    ("sort_by", "sort_order", "expected"),
    [
        ("title", "asc", ["alpha", "bravo", "charlie"]),
        ("title", "desc", ["charlie", "bravo", "alpha"]),
        ("created_at", "asc", ["charlie", "bravo", "alpha"]),
        ("created_at", "desc", ["alpha", "bravo", "charlie"]),
        ("mentions", "desc", ["bravo", "charlie", "alpha"]),
        ("mentions", "asc", ["alpha", "charlie", "bravo"]),
        ("confidence", "desc", ["alpha", "charlie", "bravo"]),
        ("confidence", "asc", ["bravo", "charlie", "alpha"]),
        ("completeness", "desc", ["bravo", "charlie", "alpha"]),
        ("combined", "desc", ["alpha", "charlie", "bravo"]),
    ],
)
def test_each_candidate_sort_key_orders_the_cards(
    client: TestClient[Litestar],
    db_session: Session,
    scene: Scene,
    sort_by: str,
    sort_order: str,
    expected: list[str],
) -> None:
    """Every sort key of the candidate list orders the document cards in the stated direction (partner added at implementation)."""
    _sortable(db_session, scene)

    body = client.get(URL, params={"sort_by": sort_by, "sort_order": sort_order}).json()

    assert [item["slug"] for item in body["items"]] == expected


def test_sort_key_outside_the_candidate_contract_is_rejected(client: TestClient[Litestar]) -> None:
    """A sort key the candidate list does not accept is a 400 (partner added at implementation)."""
    response = client.get(URL, params={"sort_by": "slug"})

    assert response.status_code == 400


def test_sort_order_without_sort_by_is_rejected(client: TestClient[Litestar]) -> None:
    """A sort order without a sort key is a 400, as the candidate list rejects it (partner added at implementation)."""
    response = client.get(URL, params={"sort_order": "asc"})

    assert response.status_code == 400


def test_q_matches_a_document_title_in_any_locale(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """The title search matches the title in every locale, as the candidate list does (partner added at implementation)."""
    _document(
        db_session,
        scene,
        "ausweis",
        [scene.scored("ausweis-candidate", categories={IDENTITY: 0.8})],
        title={"de": "Personalausweis", "en": "Identity card"},
    )
    _document(db_session, scene, "meldung", [scene.scored("meldung-candidate", categories={IDENTITY: 0.8})])

    body = client.get(URL, params={"q": "identity"}).json()

    assert [item["slug"] for item in body["items"]] == ["ausweis"]
    assert body["total"] == 1


def test_q_longer_than_the_search_limit_is_rejected(client: TestClient[Litestar]) -> None:
    """A search text over 200 characters is a 400, as on the candidate list (partner added at implementation)."""
    response = client.get(URL, params={"q": "x" * 201})

    assert response.status_code == 400


def test_complete_filter_lists_documents_with_a_complete_member(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A document is complete when one of its members is; the filter keeps the complete ones or the rest (partner)."""
    _document(db_session, scene, "complete", [scene.complete_candidate("complete-candidate")])
    _document(db_session, scene, "partial", [scene.scored("partial-candidate", categories={IDENTITY: 0.8})])

    complete = client.get(URL, params={"filter[complete]": "yes"}).json()
    partial = client.get(URL, params={"filter[complete]": "no"}).json()

    assert [item["slug"] for item in complete["items"]] == ["complete"]
    assert [item["slug"] for item in partial["items"]] == ["partial"]


def test_complete_filter_rejects_an_unknown_value(client: TestClient[Litestar]) -> None:
    """A completeness value other than yes or no is a 400 (partner added at implementation)."""
    response = client.get(URL, params={"filter[complete]": "maybe"})

    assert response.status_code == 400


def test_pages_over_equal_slugs_return_each_document_once(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """Documents that share a slug across jurisdictions are paged without repeats or gaps (DD24, partner added at implementation).

    Guard test: the slug is not unique across jurisdictions, and the id is the final sort key, so the pages cover
    every document once.
    """
    other = Jurisdiction(
        kind=JurisdictionKind.COUNTRY,
        code="YY",
        administrative_roles=["COUNTRY"],
        name_i18n={"de": "Anderland"},
        multiple_postal_codes=False,
        last_updated=datetime.now(UTC),
    )
    db_session.add(other)
    db_session.flush()
    _document(db_session, scene, "same", [scene.scored("same-a", categories={IDENTITY: 0.5})])
    second = Document(
        jurisdiction_id=other.id,
        slug="same",
        title_i18n={"de": "same"},
        origin=DocumentOrigin.SUGGESTION,
    )
    db_session.add(second)
    db_session.flush()
    _document(db_session, scene, "other", [scene.scored("other-a", categories={IDENTITY: 0.5})])

    seen = [
        client.get(URL, params={"limit": "1", "offset": str(offset)}).json()["items"][0]["id"] for offset in range(3)
    ]

    assert len(set(seen)) == 3


def test_offset_past_the_end_returns_no_items_and_the_total(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A page past the last document is empty, and the total still counts every document (partner added at implementation)."""
    _document(db_session, scene, "only", [scene.scored("only-candidate", categories={IDENTITY: 0.5})])

    body = client.get(URL, params={"offset": "10"}).json()

    assert body["items"] == []
    assert body["total"] == 1


def test_suggestion_card_shows_its_own_text_and_links(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A memberless suggestion shows its own title and its category link; no candidate stands behind it (partner)."""
    category = db_session.scalars(select(Category).where(Category.code == IDENTITY)).one()
    document = Document(
        jurisdiction_id=scene.jurisdiction.id,
        slug="suchtitel",
        title_i18n={"de": "Suchtitel"},
        categories=[category],
        origin=DocumentOrigin.SUGGESTION,
    )
    db_session.add(document)
    db_session.flush()
    store_description_texts(search_store(), document, {"de": "Kurzbeschreibung"})
    db_session.flush()

    card = client.get(URL).json()["items"][0]

    assert (card["title"], card["description"], card["mention_count"]) == ("Suchtitel", "Kurzbeschreibung", 0)
    assert [(tag["code"], tag["confidence"]) for tag in card["categories"]] == [(IDENTITY, 1.0)]
    assert card["flags"]["has_category"] is True
    assert card["group"] is None


def test_resolved_card_carries_its_group_label_in_the_locale(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A document in a group shows the group code and its label in the response locale, which follows the decision (L2f)."""
    group = DocumentGroup(code="ausweise", label_i18n={"de": "Ausweise", "en": "Identity documents"})
    db_session.add(group)
    db_session.flush()
    _document(
        db_session, scene, "grouped", [scene.scored("grouped-candidate", categories={IDENTITY: 0.8})], group=group
    )

    card = client.get(URL, headers={"Accept-Language": "en"}).json()["items"][0]

    assert card["group"] == {"code": "ausweise", "label": "Ausweise", "text_locale": "de"}


def test_resolved_card_without_a_group_has_no_group(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """A document with no group shows no group (partner added at implementation)."""
    _document(db_session, scene, "ungrouped", [scene.scored("ungrouped-candidate", categories={IDENTITY: 0.8})])

    card = client.get(URL).json()["items"][0]

    assert card["group"] is None
