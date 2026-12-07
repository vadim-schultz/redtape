"""Rating and completeness flags on the public candidate card and detail, and the list order they must keep."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from app.features.candidates.domain.rating import RatingInputs, RatingWeights, rating_of
from app.main import create_app
from app.models.discovery import DiscoveryArtifactKind, DiscoveryDocumentCandidate
from httpx import Response
from litestar import Litestar
from litestar.testing import TestClient
from scripts.seed_taxonomy import seed_canonical_taxonomy
from sqlalchemy.orm import Session

from candidates_public_world import HOUSING, Scene
from query_embedder_support import FakeQueryEmbedder
from search_api_fixtures import indexed_scored, serve_with, vector_for

URL = "/api/v1/candidates"


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    """A client of a fresh app on the test session, with the canonical taxonomy seeded."""
    seed_canonical_taxonomy(db_session)
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def keyword_client(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, embedder: FakeQueryEmbedder
) -> Iterator[TestClient[Litestar]]:
    """A client with hybrid search off, so a query runs the keyword leg alone."""
    with serve_with(monkeypatch, db_session, embedder, hybrid=False) as test_client:
        yield test_client


@pytest.fixture
def scene(db_session: Session) -> Scene:
    """The rows of one test."""
    return Scene(db_session)


def _flags(
    category: bool = False, edges: bool = False, snapshot: bool = False, screenshot: bool = False
) -> dict[str, bool]:
    """Return the four completeness flags as the API spells them."""
    return {"has_category": category, "has_edges": edges, "has_snapshot": snapshot, "has_screenshot": screenshot}


def _cards(response: Response) -> dict[str, dict]:
    """Return the cards of a list response keyed by candidate key."""
    return {item["key"]: item for item in response.json()["items"]}


def _with_artifact(scene: Scene, key: str, kind: DiscoveryArtifactKind) -> DiscoveryDocumentCandidate:
    """Return a candidate whose one uncategorised mention sits on a procedure that holds one artifact of ``kind``."""
    owner = scene.candidate(key)
    procedure = scene.procedure()
    scene.mention(owner, procedure)
    scene.artifact(procedure, kind)
    return owner


def _complete_at(scene: Scene, key: str, confidence: float) -> DiscoveryDocumentCandidate:
    """Return a candidate with all four steps done, whose category scores ``confidence``."""
    owner = scene.candidate(key)
    procedure = scene.procedure()
    scene.mention(owner, procedure, extractor="pvog", categories=[HOUSING], category_confidence=confidence)
    scene.artifact(procedure, DiscoveryArtifactKind.HTML_SNAPSHOT, content_type="text/html")
    scene.artifact(procedure, DiscoveryArtifactKind.SCREENSHOT)
    scene.edge(owner, scene.candidate(f"{key}-needs"))
    return owner


def test_a_card_carries_the_four_completeness_flags(client: TestClient[Litestar], scene: Scene) -> None:
    """candidates API · a card carries the four completeness flags."""
    scene.complete_candidate("complete")
    _with_artifact(scene, "snapshot-only", DiscoveryArtifactKind.HTML_SNAPSHOT)
    _with_artifact(scene, "screenshot-only", DiscoveryArtifactKind.SCREENSHOT)
    scene.candidate("bare")

    cards = _cards(client.get(URL))

    assert cards["complete"]["flags"] == _flags(True, True, True, True)
    assert cards["complete-needs"]["flags"] == _flags(edges=True)
    assert cards["snapshot-only"]["flags"] == _flags(snapshot=True)
    assert cards["screenshot-only"]["flags"] == _flags(screenshot=True)
    assert cards["bare"]["flags"] == _flags()


def test_the_list_order_does_not_depend_on_the_rating(client: TestClient[Litestar], scene: Scene) -> None:
    """candidates API · the list order does not depend on the rating."""
    scene.scored("confident", categories={HOUSING: 0.9})
    _complete_at(scene, "thorough", confidence=0.5)
    weights = RatingWeights.from_settings()
    confident = RatingInputs(
        has_category=True, has_edges=False, has_snapshot=False, has_screenshot=False, confidence=0.9
    )
    thorough = RatingInputs(has_category=True, has_edges=True, has_snapshot=True, has_screenshot=True, confidence=0.5)
    # Precondition from the formula: the rating ranks "thorough" first, while the score ranks "confident" first.
    assert rating_of(thorough, weights) > rating_of(confident, weights)

    keys = [item["key"] for item in client.get(URL).json()["items"]]

    assert keys[:2] == ["confident", "thorough"]


def _partly_complete(scene: Scene, key: str, confidence: float) -> DiscoveryDocumentCandidate:
    """Return a candidate with three of the four steps done: a category, an edge and a snapshot."""
    owner = scene.candidate(key)
    procedure = scene.procedure()
    scene.mention(owner, procedure, extractor="pvog", categories=[HOUSING], category_confidence=confidence)
    scene.artifact(procedure, DiscoveryArtifactKind.HTML_SNAPSHOT, content_type="text/html")
    scene.edge(owner, scene.candidate(f"{key}-needs"))
    return owner


def test_a_browse_card_rating_equals_the_formula_of_its_flags_and_confidence(
    client: TestClient[Litestar], scene: Scene
) -> None:
    """candidates API · a browse card rating equals the formula of its flags and confidence."""
    _partly_complete(scene, "partial", confidence=0.8)

    card = _cards(client.get(URL))["partial"]
    inputs = RatingInputs(
        has_category=True, has_edges=True, has_snapshot=True, has_screenshot=False, confidence=card["confidence"]
    )

    # Hand computed: completed = 3 / 4 = 0.75, evidence = 0.5 * 0.75 + 0.5 * 0.8 = 0.775.
    assert card["confidence"] == pytest.approx(0.8)
    assert card["rating"] == pytest.approx(0.775)
    assert card["rating"] == rating_of(inputs, RatingWeights.from_settings())


def test_a_hybrid_card_rating_includes_its_similarity(
    search_client: TestClient[Litestar], embedder: FakeQueryEmbedder, db_session: Session, search_scene: Scene
) -> None:
    """candidates API · a hybrid card rating includes its similarity."""
    indexed_scored(db_session, search_scene, "hybrid", "Kindergeld Antrag", {HOUSING: 0.8}, similarity=0.65)
    embedder.vectors = vector_for("kindergeld")

    card = _cards(search_client.get(URL, params={"q": "kindergeld"}))["hybrid"]
    inputs = RatingInputs(
        has_category=True,
        has_edges=False,
        has_snapshot=False,
        has_screenshot=False,
        confidence=card["confidence"],
        similarity=card["similarity"],
    )

    # Hand computed: evidence = 0.5 * 0.25 + 0.5 * 0.8 = 0.525; similarity = (0.65 - 0.3) / (1 - 0.3) = 0.5;
    # rating = (1 - 0.3) * 0.525 + 0.3 * 0.5 = 0.5175.
    assert card["similarity"] == pytest.approx(0.5, abs=5e-3)
    assert card["rating"] == pytest.approx(0.5175, abs=1e-4)
    assert card["rating"] == rating_of(inputs, RatingWeights.from_settings())


def test_a_keyword_card_has_no_similarity_and_its_rating_is_the_evidence_alone(
    keyword_client: TestClient[Litestar], db_session: Session, search_scene: Scene
) -> None:
    """candidates API · a keyword-mode card has no similarity and the rating is the evidence alone."""
    indexed_scored(db_session, search_scene, "keyword", "Kindergeld Antrag", {HOUSING: 0.8}, similarity=None)

    card = _cards(keyword_client.get(URL, params={"q": "kindergeld"}))["keyword"]

    # Hand computed: the evidence alone, 0.5 * 0.25 + 0.5 * 0.8 = 0.525. No similarity pulls it down.
    assert card["similarity"] is None
    assert card["rating"] == pytest.approx(0.525)


def test_the_detail_response_carries_the_same_rating_and_flags(client: TestClient[Litestar], scene: Scene) -> None:
    """candidates API · the detail response carries the same rating and flags."""
    owner = _partly_complete(scene, "detail", confidence=0.8)

    card = _cards(client.get(URL))["detail"]
    detail = client.get(f"{URL}/{owner.id}").json()

    assert (detail["rating"], detail["flags"]) == (card["rating"], card["flags"])
