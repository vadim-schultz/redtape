"""Fetch and validate OpenPLZ pages.

`OpenPLZClient` wraps the public OpenPLZ API: plain sync `urllib` HTTP (no new
dependency), a fixed-interval rate limiter, and one Pydantic model per
endpoint so callers never see raw JSON.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator, Mapping
from typing import TypeVar

from pydantic import BaseModel, JsonValue, ValidationError

from app.features.locations.adapters.openplz.errors import OpenPLZHTTPError, OpenPLZPayloadError
from app.features.locations.adapters.openplz.models import (
    OpenPLZDistrict,
    OpenPLZFederalState,
    OpenPLZLocality,
    OpenPLZMunicipality,
)
from app.features.locations.adapters.openplz.rate_limit import RateLimiter

ModelT = TypeVar("ModelT", bound=BaseModel)

_QueryParams = Mapping[str, str | int]


_PAGE_ITEM_KEYS = ("items", "data")


def _items_under_keys(payload: dict[str, JsonValue], *, endpoint: str, page: int) -> list[JsonValue]:
    """Return the first list held under a known page key, or raise when no key holds one."""
    for key in _PAGE_ITEM_KEYS:
        items = payload.get(key)
        if isinstance(items, list):
            return items
    raise OpenPLZPayloadError(endpoint, page, f"unexpected paged payload shape: keys={list(payload.keys())}")


def _read_error_body(error: urllib.error.HTTPError) -> str:
    """Return the decoded body of a failed response, or the error text when the body cannot be read."""
    try:
        return error.read().decode("utf-8")
    except Exception:
        return str(error)


class OpenPLZClient:
    """Minimal OpenPLZ client for import jobs.

    Uses sync urllib so we don't add new HTTP dependencies.
    """

    def __init__(
        self,
        *,
        base_url: str = "https://openplzapi.org",
        language: str = "de",
        rate_limit_rps: float = 10.0,
        timeout_s: float = 30.0,
        user_agent: str = "redtape-openplz-import/1.0",
    ) -> None:
        """Configure the upstream host, language and rate limit."""
        self._base_url = base_url.rstrip("/")
        self._language = language.strip("/")
        self._timeout_s = timeout_s
        self._headers = {
            "Accept": "application/json",
            "User-Agent": user_agent,
        }
        self._limiter = RateLimiter(rate_limit_rps)

    def federal_states(self) -> list[OpenPLZFederalState]:
        """Fetch every OpenPLZ federal state."""
        payload = self._get_json("FederalStates")
        items = self._extract_items(payload, endpoint="FederalStates", page=1)
        return self._validate_items(items, OpenPLZFederalState, endpoint="FederalStates", page=1)

    def districts(self, state_code: str) -> Iterator[OpenPLZDistrict]:
        """Iterate every district of a federal state."""
        return self._paged(f"FederalStates/{state_code}/Districts", OpenPLZDistrict)

    def municipalities(self, district_code: str) -> Iterator[OpenPLZMunicipality]:
        """Iterate every municipality of a district."""
        return self._paged(f"Districts/{district_code}/Municipalities", OpenPLZMunicipality)

    def localities(self, district_code: str) -> Iterator[OpenPLZLocality]:
        """Iterate every postal-code locality of a district."""
        return self._paged(f"Districts/{district_code}/Localities", OpenPLZLocality)

    def _paged(
        self,
        endpoint: str,
        model: type[ModelT],
        *,
        page_size: int = 50,
        max_pages: int | None = 10_000,
    ) -> Iterator[ModelT]:
        """Iterate every item of a paged OpenPLZ endpoint, validated against `model`.

        Paging query params are `page` and `pageSize` (per OpenPLZ docs). An
        empty page ends iteration; `max_pages` is a hard stop regardless.
        """
        page = 1
        while True:
            payload = self._get_json(endpoint, {"page": page, "pageSize": page_size})
            items = self._extract_items(payload, endpoint=endpoint, page=page)
            if not items:
                return
            yield from self._validate_items(items, model, endpoint=endpoint, page=page)

            page += 1
            if max_pages is not None and page > max_pages:
                return

    def _extract_items(self, payload: JsonValue, *, endpoint: str, page: int) -> list[JsonValue]:
        """Extract the list of raw items from a paged response payload.

        A list is the page itself; an object uses its `items` key, else
        `data`; anything else is a malformed page.
        """
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            return _items_under_keys(payload, endpoint=endpoint, page=page)
        raise OpenPLZPayloadError(endpoint, page, f"unexpected paged payload type: {type(payload).__name__}")

    def _validate_items(self, items: list[JsonValue], model: type[ModelT], *, endpoint: str, page: int) -> list[ModelT]:
        """Validate raw items against `model`, wrapping failures in `OpenPLZPayloadError`."""
        try:
            return [model.model_validate(item) for item in items]
        except ValidationError as exc:
            raise OpenPLZPayloadError(endpoint, page, str(exc)) from exc

    def _get_json(self, endpoint: str, params: _QueryParams | None = None) -> JsonValue:
        """Fetch one endpoint and parse its JSON body."""
        url = self._make_url(endpoint, params)
        body_text = self._fetch_text(url=url)
        parsed: JsonValue = json.loads(body_text)
        return parsed

    def _make_url(self, endpoint: str, params: _QueryParams | None) -> str:
        endpoint = endpoint.lstrip("/")
        path = f"/{self._language}/{endpoint}"
        url = f"{self._base_url}{path}"
        if params:
            # urlencode keeps page/pageSize param names as per OpenPLZ docs.
            url = f"{url}?{urllib.parse.urlencode(params)}"
        return url

    def _fetch_text(self, *, url: str) -> str:
        self._limiter.wait()
        req = urllib.request.Request(url, headers=self._headers)
        try:
            with urllib.request.urlopen(req, timeout=self._timeout_s) as resp:
                status: int = resp.status
                body_text: str = resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            raise OpenPLZHTTPError(e.code or 0, _read_error_body(e), url) from e
        if status < 200 or status >= 300:
            raise OpenPLZHTTPError(status, body_text, url)
        return body_text
