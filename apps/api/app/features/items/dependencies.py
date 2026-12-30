"""Dependency providers of the item registry: the repositories and the service over the request session."""

from __future__ import annotations

from litestar.di import Provide
from sqlalchemy.orm import Session

from app.features.items.repositories.keys import ServiceKeyRepository
from app.features.items.repositories.registry import RegistryRepository
from app.features.items.services.registry import RegistryService


def provide_registry_repository(session: Session) -> RegistryRepository:
    """Bind a registry repository to the request session."""
    return RegistryRepository(session)


def provide_service_key_repository(session: Session) -> ServiceKeyRepository:
    """Bind a service key repository to the request session."""
    return ServiceKeyRepository(session)


def provide_registry_service(
    registry_repository: RegistryRepository, service_key_repository: ServiceKeyRepository
) -> RegistryService:
    """Build the registry service over the item and key repositories."""
    return RegistryService(registry_repository, service_key_repository)


items_dependencies = {
    "registry_repository": Provide(provide_registry_repository, sync_to_thread=False),
    "service_key_repository": Provide(provide_service_key_repository, sync_to_thread=False),
    "registry_service": Provide(provide_registry_service, sync_to_thread=False),
}
