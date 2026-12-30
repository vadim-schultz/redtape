"""PVOG walk · every bootstrap path of a record is kept, and the payload keeps the first one."""

from __future__ import annotations

import uuid

import httpx
from discovery_ingest.catalogue_scope import FEDERAL_ARS
from discovery_ingest.pvog.client import PvogClient, _build_v7_url
from discovery_ingest.pvog.mapping import PvogStash, map_pvog_record
from discovery_ingest.pvog.models import PvogRecord
from discovery_ingest.pvog.targets import FederalTarget

from pvog_pacing import NO_PAUSE

BASE = "https://pvog.fitko.net/suchdienst/api"
JURISDICTION = uuid.UUID("11111111-1111-1111-1111-111111111101")
FACADES = {
    "facades": {
        "personalMatters": [
            {
                "code": "ROOT",
                "label": "Root",
                "children": [
                    {"code": "PARENT_A", "label": "Parent A", "children": [{"code": "LEAF_A", "label": "Leaf A"}]},
                    {"code": "PARENT_B", "label": "Parent B", "children": [{"code": "LEAF_B", "label": "Leaf B"}]},
                ],
            }
        ]
    }
}
SHARED_PAGE = {"serviceDescriptions": {"content": [{"id": "SHARED-1", "title": "Shared"}], "last": True}}


def _url(personal_matter: str, *, facades: bool) -> str:
    """Return the v7 URL of one bootstrap or first-page search request for the federal scope."""
    return _build_v7_url(
        BASE, FEDERAL_ARS, personal_matter=personal_matter, facades=facades, page=None if facades else 0
    )


def _client() -> PvogClient:
    """Return a client whose transport serves the facades tree and the same shared row under both leaves."""
    pages = {
        _url("Geburt", facades=True): FACADES,
        _url("LEAF_A", facades=False): SHARED_PAGE,
        _url("LEAF_B", facades=False): SHARED_PAGE,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=pages[str(request.url)])

    return PvogClient(BASE, pacing=NO_PAUSE, http_client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_pvog_walk_keeps_every_path_of_a_record_under_two_codes() -> None:
    """PVOG walk · happy: a record under two leaf codes is yielded once, holds both paths, and its payload keeps the first."""
    rows = list(_client().iter_records(ars=FEDERAL_ARS))

    assert len(rows) == 1
    code, record = rows[0]
    assert code == "LEAF_A"
    assert [path.leaf_code for path in record.source_paths] == ["LEAF_A", "LEAF_B"]
    assert record.source_path == record.source_paths[0]

    item = map_pvog_record(record, target=FederalTarget(JURISDICTION), stash=PvogStash("category-contract-v1", code))
    assert item.raw_payload["_pvog_source_path"] == record.source_paths[0].as_raw()


def test_a_record_has_one_path_for_one_code_and_none_without_a_bootstrap_path() -> None:
    """PVOG walk · negative: a record under one code holds one path, and a row that no walk has touched holds none."""
    pages = {
        _url("Geburt", facades=True): {
            "facades": {"personalMatters": [{"code": "ROOT", "children": [{"code": "LEAF_A", "label": "Leaf A"}]}]}
        },
        _url("LEAF_A", facades=False): SHARED_PAGE,
    }
    client = PvogClient(
        BASE,
        pacing=NO_PAUSE,
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=pages[str(request.url)]))
        ),
    )

    [(_code, record)] = list(client.iter_records(ars=FEDERAL_ARS))
    untouched = PvogRecord.model_validate({"id": "ALONE", "title": "Alone"})

    assert len(record.source_paths) == 1
    assert untouched.source_paths == []
    assert untouched.source_path is None
