"""Machine-route helpers of the item tests: register an item, store a service through the batch route, refresh and list (D4a)."""

from __future__ import annotations

from app.models.document import Document
from app.models.jurisdiction import Jurisdiction
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from features.items.support import assign_key, item

BATCH_URL = "/api/v1/discovery/machine/catalogue/batch"
REFRESH_URL = "/api/v1/discovery/machine/items/refresh"
LIST_URL = "/api/v1/documents"
SERVICE_TITLE = "Leistung"
"""The German title of every service that :func:`upsert_service` stores."""


def register(session: Session, country: Jurisdiction, name: str, leika_key: str) -> Document:
    """Return a registry item named ``name`` that names the service key ``leika_key``."""
    owner = item(session, country, name)
    assign_key(session, leika_key, owner)
    return owner


def upsert_service(
    client: TestClient[Litestar],
    key: str,
    country: Jurisdiction,
    leika_key: str,
    *,
    paths: list[dict[str, str]] | None = None,
    entries: list[dict[str, object]] | None = None,
) -> None:
    """Store the PVOG service of ``leika_key`` through the catalogue batch upsert; ``None`` leaves a stored list alone."""
    body: dict[str, object] = {
        "source": "pvog",
        "external_id": f"pvog:leika:{leika_key}",
        "jurisdiction_id": str(country.id),
        "title_i18n": {"de": SERVICE_TITLE},
        "raw_payload": {"leika_key": leika_key},
        "source_paths": paths,
        "entries": entries,
    }
    response = client.post(BATCH_URL, json={"items": [body]}, headers={"X-API-Key": key})
    assert response.status_code == 201, response.text


def refresh(client: TestClient[Litestar], key: str) -> dict[str, object]:
    """Run one refresh over the first page of registry items and return its body."""
    response = client.post(REFRESH_URL, json={"cursor": None, "limit": 50}, headers={"X-API-Key": key})
    assert response.status_code == 200, response.text
    return response.json()


def listed_ids(client: TestClient[Litestar], code: str, *, filter_form: bool = False) -> set[str]:
    """Return the ids of the documents that the public list shows under the category ``code``."""
    query = {"filter[category]": code} if filter_form else {"category": code}
    response = client.get(LIST_URL, params=query)
    assert response.status_code == 200, response.text
    return {card["id"] for card in response.json()["items"]}
