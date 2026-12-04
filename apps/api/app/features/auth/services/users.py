"""User service: resolve verified token claims to users and manage their roles."""

from __future__ import annotations

import uuid

from app.features.auth.domain.claims import JwtClaims
from app.features.auth.repository import UserRepository
from app.models import AppUser
from app.models.user import UserRole


class UnknownRoleError(ValueError):
    """Raised when a role name is not one of the defined user roles."""

    def __init__(self, role: str) -> None:
        """Build the message from the rejected role and the list of valid roles."""
        valid = ", ".join(member.value for member in UserRole)
        super().__init__(f"unknown role {role!r}; valid roles: {valid}")


class UnknownUserError(ValueError):
    """Raised when no user has the given email."""

    def __init__(self, email: str) -> None:
        """Build the message from the email that matched no user."""
        super().__init__(f"no user with email {email!r}")


class UserService:
    """Resolve verified claims to users and manage user roles."""

    def __init__(self, repository: UserRepository) -> None:
        """Bind the service to its user repository."""
        self._repo = repository

    def resolve(self, claims: JwtClaims) -> AppUser:
        """Create or refresh the user named by verified token claims; the email is stored lowercase."""
        return self._repo.upsert(
            id=uuid.UUID(claims.sub),
            email=claims.email.lower(),
            display_name=claims.display_name,
        )

    def get(self, user_id: uuid.UUID) -> AppUser | None:
        """Return the user with this id, or `None` when none exists."""
        return self._repo.get(user_id)

    def set_role(self, email: str, role: str) -> AppUser:
        """Assign a role to the user with this email; raise if the role or the user is unknown."""
        try:
            parsed_role = UserRole(role)
        except ValueError:
            raise UnknownRoleError(role) from None
        user = self._repo.get_by_email(email)
        if user is None:
            raise UnknownUserError(email)
        user.role = parsed_role
        return user
