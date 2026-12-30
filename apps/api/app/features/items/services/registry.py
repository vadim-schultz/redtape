"""Registry use cases: write a request of items and keys, and read the registry and the undecided keys."""

from __future__ import annotations

from uuid import UUID

from app.features.discovery.domain.errors import DiscoveryNotFoundError
from app.features.items.domain.keys import pick_key_title
from app.features.items.domain.registry_plan import ItemSpec, RegistryPlan, plan_registry_put
from app.features.items.repositories.keys import ServiceKeyRepository
from app.features.items.repositories.registry import RegistryRepository
from app.schema.items.machine import (
    RegistryKeyRead,
    RegistryKeysResponse,
    RegistryListResponse,
    RegistryPutRequest,
    RegistryPutResponse,
)


def _specs(body: RegistryPutRequest) -> list[ItemSpec]:
    """Return the request's items as the plan reads them."""
    return [ItemSpec(name=item.name, item_kind=item.item_kind, keys=tuple(item.keys)) for item in body.items]


class RegistryService:
    """Write registry items and their keys, and read the registry and the keys that still need a name."""

    def __init__(self, items: RegistryRepository, keys: ServiceKeyRepository) -> None:
        """Bind the service to the item repository and the key repository."""
        self._items = items
        self._keys = keys

    def put_items(self, body: RegistryPutRequest) -> RegistryPutResponse:
        """Store the items and keys of one request; a repeat changes nothing, and a key keeps its first row."""
        country = self._items.country_id()
        if country is None:
            raise DiscoveryNotFoundError("the country jurisdiction DE is not seeded")
        plan = plan_registry_put(_specs(body), body.unnamed_keys)
        created = self._items.insert_items(country, plan.items)
        ids = self._items.item_ids(country, [item.slug for item in plan.items])
        assigned = self._keys.insert_keys({key: ids[slug] for key, slug in plan.assigned.items()})
        unnamed = self._keys.insert_keys(dict.fromkeys(plan.unnamed))
        return RegistryPutResponse(
            created=created,
            existing=len(plan.items) - created,
            keys_assigned=assigned,
            keys_unnamed=unnamed,
            refused=list(plan.refused),
            conflicts=self._conflicts(plan, ids),
        )

    def _conflicts(self, plan: RegistryPlan, ids: dict[str, UUID]) -> list[str]:
        """Return the keys that another item holds, in the store or earlier in this request, sorted."""
        expected = {key: ids[slug] for key, slug in plan.assigned.items()}
        held = self._keys.keys_held_by_other_items(expected)
        return sorted({*held, *plan.in_request_conflicts})

    def list_registry(self) -> RegistryListResponse:
        """Return every registry item with its German name and its kind, validated at this boundary."""
        rows = [
            {"id": item_id, "name": name, "item_kind": kind} for item_id, name, kind in self._items.registry_items()
        ]
        return RegistryListResponse.model_validate({"items": rows})

    def list_keys(self, *, cursor: str | None, limit: int) -> RegistryKeysResponse:
        """Return one page of keys with no row, each with its title; a key with no German title is skipped."""
        keys = self._keys.undecided_keys(after=cursor, limit=limit)
        titles = self._keys.key_title_rows(keys)
        items = [
            RegistryKeyRead(key=key, title=title)
            for key in keys
            if (title := pick_key_title(titles.get(key, []))) is not None
        ]
        next_cursor = keys[-1] if len(keys) == limit else None
        return RegistryKeysResponse(items=items, next_cursor=next_cursor)
