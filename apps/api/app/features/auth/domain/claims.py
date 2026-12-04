"""Verified Supabase token claims and the refusal error; pure value types and validation with no I/O."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError, field_validator


def _string_or_none(value: object) -> object:
    """Treat any non-string value as absent: a display name is optional and never trusted by type."""
    return value if isinstance(value, str) else None


class UserMetadata(BaseModel):
    """The `user_metadata` object of a Supabase access token; only the display name is read."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    full_name: Annotated[str | None, BeforeValidator(_string_or_none)] = None


class JwtClaims(BaseModel):
    """The verified claims the application reads from a Supabase access token."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    sub: str
    email: str = Field(min_length=1)
    user_metadata: UserMetadata | None = None

    @field_validator("email")
    @classmethod
    def _email_has_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("email must not be blank")
        return value

    @property
    def display_name(self) -> str | None:
        """Return the token's full name, or ``None`` when the token carries none."""
        return self.user_metadata.full_name if self.user_metadata is not None else None


class AuthError(Exception):
    """Raised when a credential is refused; `reason` is a stable code for logs, never a client message."""

    def __init__(self, reason: str) -> None:
        """Bind the stable reason code that explains the refusal."""
        super().__init__(reason)
        self.reason = reason


def claims_from_payload(payload: dict[str, object]) -> JwtClaims:
    """Validate the decoded payload once; a missing or blank email is `missing_claim`, any other defect `malformed`."""
    email = payload.get("email")
    if email is None or (isinstance(email, str) and not email.strip()):
        raise AuthError("missing_claim")
    try:
        return JwtClaims.model_validate(payload)
    except ValidationError as exc:
        raise AuthError("malformed") from exc
