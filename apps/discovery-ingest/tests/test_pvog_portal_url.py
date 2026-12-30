"""PVOG portal URL · the first usable link of a row: at most 500 characters, a web scheme and a public host."""

from __future__ import annotations

import uuid

from discovery_ingest.pvog.mapping import PvogStash, map_pvog_record
from discovery_ingest.pvog.models import PvogRecord
from discovery_ingest.pvog.targets import FederalTarget

JURISDICTION = uuid.UUID("11111111-1111-1111-1111-111111111101")
GOOD_URL = "https://service.example.de/online"
TOO_LONG_URL = "https://service.example.de/" + "x" * 490


def _row(*uris: str) -> dict[str, object]:
    """Return a PVOG row whose online service links are ``uris``, in order."""
    return {"id": "LB-URL-1", "title": "Titel", "onlineServiceLinks": [{"uri": uri} for uri in uris]}


def test_portal_url_takes_the_next_link_when_the_first_exceeds_500_characters() -> None:
    """PVOG portal URL · happy: a first link of 518 characters is skipped, and the next link is the portal URL."""
    assert len(TOO_LONG_URL) > 500

    record = PvogRecord.model_validate(_row(TOO_LONG_URL, GOOD_URL))

    assert record.portal_url == GOOD_URL


def test_map_pvog_record_omits_a_portal_url_when_every_link_is_too_long() -> None:
    """PVOG portal URL · negative: when every link is too long the item has no portal URL, and the raw payload keeps the links."""
    row = _row(TOO_LONG_URL)

    item = map_pvog_record(
        PvogRecord.model_validate(row),
        target=FederalTarget(JURISDICTION),
        stash=PvogStash("category-contract-v1"),
    )

    assert item.portal_url is None
    assert item.raw_payload["onlineServiceLinks"] == row["onlineServiceLinks"]


def test_portal_url_skips_a_placeholder_host_and_takes_the_next_link() -> None:
    """PVOG portal URL · happy: a placeholder link whose host has no dot is skipped, and the next link is the portal URL."""
    record = PvogRecord.model_validate(_row("http://portal/deeplink", GOOD_URL))

    assert record.portal_url == GOOD_URL


def test_portal_url_is_none_when_every_link_is_a_placeholder() -> None:
    """PVOG portal URL · negative: a dotless host, a scheme other than http or https and a private address give no portal URL."""
    record = PvogRecord.model_validate(_row("http://Nein", "ftp://files.example.de", "http://10.0.0.1"))

    assert record.portal_url is None
