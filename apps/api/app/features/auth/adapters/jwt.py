"""Verify Supabase access tokens against the project's JWKS, without touching the database."""

from __future__ import annotations

from collections.abc import Callable

import jwt
from jwt import PyJWKClient
from jwt.algorithms import AllowedPublicKeys

from app.features.auth.domain.claims import AuthError, JwtClaims, claims_from_payload

ALGORITHMS = ("RS256", "ES256")
REQUIRED_CLAIMS = ("exp", "iat", "sub", "iss", "aud")
CLOCK_LEEWAY_SECONDS = 10

KeyResolver = Callable[[str], AllowedPublicKeys | str | bytes]

_REASON_BY_EXCEPTION: dict[type[Exception], str] = {
    jwt.ExpiredSignatureError: "expired",
    jwt.InvalidSignatureError: "bad_signature",
    jwt.InvalidAudienceError: "bad_audience",
    jwt.InvalidIssuerError: "bad_issuer",
    jwt.InvalidAlgorithmError: "unsupported_alg",
    jwt.MissingRequiredClaimError: "missing_claim",
    jwt.DecodeError: "malformed",
}


def _translate(exc: Exception) -> AuthError:
    return AuthError(_REASON_BY_EXCEPTION.get(type(exc), "malformed"))


class JwtVerifier:
    """Database-free verification of a Supabase access token against its JWKS."""

    def __init__(self, key_resolver: KeyResolver, issuer: str, audience: str) -> None:
        """Bind the key resolver and the expected issuer and audience of the tokens."""
        self._key_resolver = key_resolver
        self._issuer = issuer
        self._audience = audience

    def verify(self, token: str) -> JwtClaims:
        """Return the claims of a valid token, or raise `AuthError` with the reason it was refused."""
        try:
            key = self._key_resolver(token)
            payload = jwt.decode(
                token,
                key,
                algorithms=list(ALGORITHMS),
                audience=self._audience,
                issuer=self._issuer,
                leeway=CLOCK_LEEWAY_SECONDS,
                options={"require": list(REQUIRED_CLAIMS)},
            )
        except jwt.PyJWTError as exc:
            raise _translate(exc) from exc
        return claims_from_payload(payload)


def jwks_key_resolver(url: str) -> KeyResolver:
    """Production key resolver: fetches and caches the project's JWKS over HTTP."""
    client = PyJWKClient(url, cache_keys=True)
    return lambda token: client.get_signing_key_from_jwt(token).key
