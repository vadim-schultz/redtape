"""Dependency providers that resolve the user or machine principal of each request."""

from __future__ import annotations

import functools
import logging

from litestar import Request
from litestar.connection import ASGIConnection
from litestar.di import Provide
from litestar.exceptions import ClientException, NotAuthorizedException
from sqlalchemy.orm import Session

from app.config import settings
from app.features.auth.adapters.jwt import JwtVerifier, jwks_key_resolver
from app.features.auth.domain.claims import AuthError, JwtClaims
from app.features.auth.domain.principal import MachinePrincipal, Principal, UserPrincipal
from app.features.auth.repository import ApiKeyRepository, UserRepository
from app.features.auth.services.api_keys import ApiKeyError, ApiKeyService
from app.features.auth.services.principal import bearer_token, resolve_machine_principal, resolve_user
from app.features.auth.services.users import UserService
from app.models import AppUser

logger = logging.getLogger(__name__)


def provide_user_repository(session: Session) -> UserRepository:
    """Build the user repository on the request's database session."""
    return UserRepository(session)


def provide_user_service(user_repository: UserRepository) -> UserService:
    """Build the user service on the request's user repository."""
    return UserService(user_repository)


def provide_api_key_repository(session: Session) -> ApiKeyRepository:
    """Build the API-key repository on the request's database session."""
    return ApiKeyRepository(session)


def provide_api_key_service(api_key_repository: ApiKeyRepository) -> ApiKeyService:
    """Build the API-key service on the request's API-key repository."""
    return ApiKeyService(api_key_repository)


@functools.lru_cache(maxsize=1)
def default_jwt_verifier() -> JwtVerifier:
    """Build the production verifier from settings once; tests replace it through this name."""
    return JwtVerifier(
        key_resolver=jwks_key_resolver(settings.supabase_jwks_url or ""),
        issuer=settings.supabase_jwt_issuer or "",
        audience=settings.supabase_jwt_audience,
    )


def provide_jwt_verifier() -> JwtVerifier:
    """Return the process-wide JWT verifier, built once from settings."""
    return default_jwt_verifier()


def _refused(label: str, reason: str) -> NotAuthorizedException:
    """Log why a credential was refused and return the 401 the client receives."""
    logger.info("%s rejected: %s", label, reason)
    return NotAuthorizedException("Not authenticated")


def _verified_claims(connection: ASGIConnection, jwt_verifier: JwtVerifier) -> JwtClaims:
    """Verify the bearer token of a connection; every token is refused while auth is disabled."""
    if not settings.auth_enabled:
        raise AuthError("auth_disabled")
    return jwt_verifier.verify(bearer_token(connection.headers))


def user_from_connection(connection: ASGIConnection, jwt_verifier: JwtVerifier, user_service: UserService) -> AppUser:
    """Resolve the database-backed user for a connection; shared by the dependency and by guards.

    The first call on a request verifies the token and records the user id on the request; later calls on the
    same request load that row by primary key instead of verifying the token again.
    """
    try:
        return resolve_user(connection.state, lambda: _verified_claims(connection, jwt_verifier), user_service)
    except AuthError as exc:
        raise _refused("current_user", exc.reason) from exc


def provide_current_user(request: Request, jwt_verifier: JwtVerifier, user_service: UserService) -> AppUser:
    """Return the signed-in user for this request; refuse with 401 when the token is missing or invalid."""
    return user_from_connection(request, jwt_verifier, user_service)


def machine_principal_from_connection(connection: ASGIConnection, api_key_service: ApiKeyService) -> MachinePrincipal:
    """Resolve the machine principal for a connection; shared by the dependency and by guards.

    Verifies the key once per request, then reuses the recorded key id like `user_from_connection` does.
    """
    try:
        return resolve_machine_principal(connection.state, connection.headers, api_key_service)
    except (AuthError, ApiKeyError) as exc:
        raise _refused("machine principal", str(exc)) from exc


def provide_machine_principal(request: Request, api_key_service: ApiKeyService) -> MachinePrincipal:
    """Return the API-key principal for this request; refuse with 401 when the key is missing or invalid."""
    return machine_principal_from_connection(request, api_key_service)


def provide_optional_user(request: Request, jwt_verifier: JwtVerifier, user_service: UserService) -> AppUser | None:
    """Return the signed-in user when auth is enabled and a bearer token is sent, otherwise `None`."""
    if not settings.auth_enabled or request.headers.get("Authorization") is None:
        return None
    return user_from_connection(request, jwt_verifier, user_service)


def provide_principal(
    request: Request, jwt_verifier: JwtVerifier, user_service: UserService, api_key_service: ApiKeyService
) -> Principal:
    """Accept either a bearer user or an API key; refuse to guess when both are present (D8)."""
    has_bearer = request.headers.get("Authorization") is not None
    has_api_key = request.headers.get("X-API-Key") is not None
    if has_bearer and has_api_key:
        raise ClientException("Ambiguous credentials")
    if has_bearer:
        return UserPrincipal(user=user_from_connection(request, jwt_verifier, user_service))
    return machine_principal_from_connection(request, api_key_service)


router_dependencies = {
    "user_repository": Provide(provide_user_repository, sync_to_thread=False),
    "user_service": Provide(provide_user_service, sync_to_thread=False),
    "api_key_repository": Provide(provide_api_key_repository, sync_to_thread=False),
    "api_key_service": Provide(provide_api_key_service, sync_to_thread=False),
    "jwt_verifier": Provide(provide_jwt_verifier, sync_to_thread=False),
    "current_user": Provide(provide_current_user, sync_to_thread=False),
    "optional_user": Provide(provide_optional_user, sync_to_thread=False),
    "principal": Provide(provide_principal, sync_to_thread=False),
}
