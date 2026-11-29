"""Admin candidate list contract (chapter 4): a sort key and filter per table column, plus the completeness flags."""

from __future__ import annotations

import pytest
from app.config import settings
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from test_discovery_machine_api import _issue_key

MACHINE_URL = "/api/v1/discovery/machine/candidates"
Client = TestClient[Litestar]


@pytest.fixture
def scene(db_session: Session) -> Scene:
    return Scene(db_session)


def test_machine_candidate_list_is_unchanged(
    client: Client, scene: Scene, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "discovery_machine_opt_in", True)
    procedure = scene.procedure()
    busy, quiet = scene.candidate("busy"), scene.candidate("quiet")
    for owner in (busy, busy, quiet):
        scene.mention(owner, procedure)
    headers = {"X-API-Key": _issue_key(db_session)}

    both = client.get(MACHINE_URL, headers=headers).json()
    narrowed = client.get(MACHINE_URL, params={"status": "staged", "min_mentions": 2}, headers=headers).json()
    widened = client.get(MACHINE_URL, params={"filter[complete]": "yes", "sort_by": "roles"}, headers=headers)

    assert [item["key"] for item in narrowed["items"]] == ["busy"] and narrowed["total"] == 1
    assert widened.status_code == 200 and widened.json()["total"] == both["total"] == 2
    assert {"id", "key", "title_i18n", "status", "mention_count", "roles", "jurisdiction_name_i18n"} <= set(
        both["items"][0]
    )
