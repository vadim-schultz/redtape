"""Dependency providers of the item registry: the repositories and the services over the request session."""

from __future__ import annotations

from litestar.di import Provide
from sqlalchemy.orm import Session

from app.config import settings
from app.features.items.repositories.decisions import DecisionRepository
from app.features.items.repositories.description import DescriptionRepository
from app.features.items.repositories.entries import EntryRepository
from app.features.items.repositories.entry_list import EntryListRepository
from app.features.items.repositories.keys import ServiceKeyRepository
from app.features.items.repositories.registry import RegistryRepository
from app.features.items.services.decisions import DecisionService
from app.features.items.services.description import DescriptionService
from app.features.items.services.entries import EntryService
from app.features.items.services.entry_list import EntryListService
from app.features.items.services.registry import RegistryService
from app.shared.object_store.http import InjectedObjectStore


def provide_registry_repository(session: Session) -> RegistryRepository:
    """Bind a registry repository to the request session."""
    return RegistryRepository(session)


def provide_service_key_repository(session: Session) -> ServiceKeyRepository:
    """Bind a service key repository to the request session."""
    return ServiceKeyRepository(session)


def provide_entry_repository(session: Session) -> EntryRepository:
    """Bind an entry repository to the request session."""
    return EntryRepository(session)


def provide_entry_list_repository(session: Session) -> EntryListRepository:
    """Bind the entry list repository to the request session."""
    return EntryListRepository(session)


def provide_entry_list_service(entry_list_repository: EntryListRepository) -> EntryListService:
    """Build the entry list service, with the linker version the API approves at this request."""
    return EntryListService(entry_list_repository, approved_linker_version=settings.approved_linker_version)


def provide_decision_repository(session: Session) -> DecisionRepository:
    """Bind the decision repository to the request session."""
    return DecisionRepository(session)


def provide_decision_service(decision_repository: DecisionRepository) -> DecisionService:
    """Build the decision service, with the linker version the API approves at this request."""
    return DecisionService(decision_repository, approved_linker_version=settings.approved_linker_version)


def provide_registry_service(
    registry_repository: RegistryRepository, service_key_repository: ServiceKeyRepository
) -> RegistryService:
    """Build the registry service over the item and key repositories."""
    return RegistryService(registry_repository, service_key_repository)


def provide_entry_service(entry_repository: EntryRepository) -> EntryService:
    """Build the entry writer that the catalogue upsert uses, over the entry repository."""
    return EntryService(entry_repository)


def provide_description_repository(session: Session) -> DescriptionRepository:
    """Bind the description input repository to the request session."""
    return DescriptionRepository(session)


def provide_description_service(
    description_repository: DescriptionRepository, object_store: InjectedObjectStore
) -> DescriptionService:
    """Build the description service over the repository and the object store that holds the description texts."""
    return DescriptionService(description_repository, object_store)


items_dependencies = {
    "registry_repository": Provide(provide_registry_repository, sync_to_thread=False),
    "service_key_repository": Provide(provide_service_key_repository, sync_to_thread=False),
    "entry_repository": Provide(provide_entry_repository, sync_to_thread=False),
    "registry_service": Provide(provide_registry_service, sync_to_thread=False),
    "entry_service": Provide(provide_entry_service, sync_to_thread=False),
    "entry_list_repository": Provide(provide_entry_list_repository, sync_to_thread=False),
    "entry_list_service": Provide(provide_entry_list_service, sync_to_thread=False),
    "decision_repository": Provide(provide_decision_repository, sync_to_thread=False),
    "decision_service": Provide(provide_decision_service, sync_to_thread=False),
    "description_repository": Provide(provide_description_repository, sync_to_thread=False),
    "description_service": Provide(provide_description_service, sync_to_thread=False),
}
