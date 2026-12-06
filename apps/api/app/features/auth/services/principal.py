"""Resolve the caller of one request from its credentials and per-request state, without litestar or settings."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping, MutableMapping
from typing import TypeVar

from app.features.auth.domain.claims import AuthError, JwtClaims
from app.features.auth.domain.principal import MachinePrincipal
from app.features.auth.services.api_keys import ApiKeyService
from app.features.auth.services.users import UserService
from app.models import AppUser

_RESOLVED_USER_ID = "auth_user_id"
_RESOLVED_API_KEY_ID = "auth_api_key_id"

T = TypeVar("T")


def bearer_token(headers: Mapping[str, str]) -> str:
    """Return the bearer token of a request, or raise `AuthError` when it is missing or malformed."""
    header = headers.get("Authorization")
    if header is None:
        raise AuthError("missing")
    scheme, _, token = header.partition(" ")
    if scheme != "Bearer" or not token or " " in token:
        raise AuthError("malformed")
    return token


def api_key_value(headers: Mapping[str, str]) -> str:
    """Return the API key a request presents, or raise `AuthError` when the header is missing."""
    header = headers.get("X-API-Key")
    if header is None:
        raise AuthError("missing")
    return header


def _recalled_row(state: Mapping[str, object], key: str, load: Callable[[uuid.UUID], T | None]) -> T | None:
    """Load the row that a guard recorded on this request under ``key``; `None` when no id was recorded."""
    value = state.get(key)
    return load(value) if isinstance(value, uuid.UUID) else None


def resolve_user(
    state: MutableMapping[str, object], load_claims: Callable[[], JwtClaims], user_service: UserService
) -> AppUser:
    """Return the user of this request; verify the token on the first call and reuse the recorded id after that."""
    if (user := _recalled_row(state, _RESOLVED_USER_ID, user_service.get)) is not None:
        return user
    user = user_service.resolve(load_claims())
    state[_RESOLVED_USER_ID] = user.id
    return user


def resolve_machine_principal(
    state: MutableMapping[str, object], headers: Mapping[str, str], api_key_service: ApiKeyService
) -> MachinePrincipal:
    """Return the API-key principal of this request; verify the key on the first call and reuse the recorded id."""
    if (record := _recalled_row(state, _RESOLVED_API_KEY_ID, api_key_service.get)) is not None:
        return MachinePrincipal(api_key=record)
    record = api_key_service.verify(api_key_value(headers))
    state[_RESOLVED_API_KEY_ID] = record.id
    return MachinePrincipal(api_key=record)
