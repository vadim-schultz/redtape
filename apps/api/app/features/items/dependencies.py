"""Dependency providers of the item registry: the repositories and the services over the request session."""

from __future__ import annotations

from typing import Annotated

from litestar.di import Provide
from litestar.params import Dependency
from sqlalchemy.orm import Session

from app.config import settings
from app.features.items.domain.categories import build_crosswalk
from app.features.items.domain.description import DESCRIPTION_ORIGIN
from app.features.items.repositories.categories import CategoryRepository
from app.features.items.repositories.category_paths import CategoryPathRepository
from app.features.items.repositories.decisions import DecisionRepository
from app.features.items.repositories.description import DescriptionRepository
from app.features.items.repositories.entries import EntryRepository
from app.features.items.repositories.entry_list import EntryListRepository
from app.features.items.repositories.item_page import ItemPageRepository
from app.features.items.repositories.item_page_uses import ItemUseRepository
from app.features.items.repositories.keys import ServiceKeyRepository
from app.features.items.repositories.registry import RegistryRepository
from app.features.items.services.decisions import DecisionService
from app.features.items.services.description import DescriptionService, DescriptionWriter
from app.features.items.services.entries import EntryService
from app.features.items.services.entry_list import EntryListService
from app.features.items.services.item_page import ItemPageService
from app.features.items.services.refresh import RefreshService
from app.features.items.services.refresh_steps import CategoryStep
from app.features.items.services.registry import RegistryService
from app.features.resolution.services.documents import SummaryWrite, write_summary
from app.models.document import Document
from app.shared.object_store import ObjectStore
from app.shared.object_store.http import InjectedObjectStore
from app.shared.taxonomy.contract_loader import load_contract
from app.shared.taxonomy.pvog_path import PvogCrosswalk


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


InjectedDescriptionWriter = Annotated[DescriptionWriter, Dependency(skip_validation=True)]
"""The description writer as a provider parameter; Litestar cannot validate a plain Protocol."""


def provide_description_repository(session: Session) -> DescriptionRepository:
    """Bind the description input repository to the request session."""
    return DescriptionRepository(session)


class _SummaryWriter:
    """Store item descriptions through the resolver's summary writer, which holds the origin and input-hash rule."""

    def __init__(self, object_store: ObjectStore | None) -> None:
        """Bind the writer to the object store that holds the description texts."""
        self._store = object_store

    def write(self, document: Document, *, text: str, input_hash: str) -> bool:
        """Store ``text`` as the description of ``document`` and return whether the row changed; the caller holds the lock."""
        summary = SummaryWrite(text=text, origin=DESCRIPTION_ORIGIN, input_hash=input_hash)
        return write_summary(self._store, document, summary)


def provide_description_writer(object_store: InjectedObjectStore) -> DescriptionWriter:
    """Build the description writer on the object store, through the resolver's summary writer."""
    return _SummaryWriter(object_store)


def provide_item_page_service(session: Session) -> ItemPageService:
    """Build the item page service on the request session: the page repository and the use repository."""
    return ItemPageService(ItemPageRepository(session), ItemUseRepository(session))


def provide_description_service(
    description_repository: DescriptionRepository,
    object_store: InjectedObjectStore,
    description_writer: InjectedDescriptionWriter,
) -> DescriptionService:
    """Build the description service over the repository, the object store and the writer of the texts."""
    return DescriptionService(description_repository, object_store, description_writer)


def provide_pvog_crosswalk() -> PvogCrosswalk:
    """Build the PVOG crosswalk of the category contract, the source of the registry category links."""
    contract = load_contract()
    return build_crosswalk(contract.pvog_leaf_mappings, {c.code: c.source_parent_codes for c in contract.categories})


def provide_refresh_service(
    session: Session, description_repository: DescriptionRepository, pvog_crosswalk: PvogCrosswalk
) -> RefreshService:
    """Build the refresh service: the page reads of the registry and the category step over the request session."""
    steps = [CategoryStep(CategoryPathRepository(session), CategoryRepository(session), pvog_crosswalk)]
    return RefreshService(description_repository, steps)


items_dependencies = {
    "pvog_crosswalk": Provide(provide_pvog_crosswalk, sync_to_thread=False),
    "refresh_service": Provide(provide_refresh_service, sync_to_thread=False),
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
    "description_writer": Provide(provide_description_writer, sync_to_thread=False),
    "description_service": Provide(provide_description_service, sync_to_thread=False),
}
