"""The wiring that the key commands and ``items link`` share: the linker settings, the registry documents and the models (D2, steps 8 and 9)."""

from __future__ import annotations

from discovery_ingest.cli.errors import EXIT_USAGE, fail
from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.linking.chat import CloudflareChat
from discovery_ingest.linking.chooser import CloudflareChooser
from discovery_ingest.linking.decide import LinkModels
from discovery_ingest.linking.retrieval import RegistryDocument
from discovery_ingest.linking.settings import LinkSettings


def link_settings() -> LinkSettings:
    """Return the linker settings, or exit 2 when a Workers AI variable is missing; values are never printed."""
    settings = LinkSettings()
    missing = settings.missing_ai_credentials()
    if missing:
        fail(f"items needs these environment variables: {', '.join(missing)}", EXIT_USAGE)
    return settings


def registry_documents(client: DiscoveryIngestClient) -> list[RegistryDocument]:
    """Return the registry's document items, the only items that an entry can link to."""
    listed = client.items.registry().items
    return [RegistryDocument(item.id, item.name) for item in listed if item.item_kind == "document"]


def link_models(settings: LinkSettings, chat: CloudflareChat) -> LinkModels:
    """Return the finder and the confirmer, which share one chat client and differ only in their model names."""
    return LinkModels(
        finder=CloudflareChooser(chat, model=settings.link_finder_model),
        confirmer=CloudflareChooser(chat, model=settings.link_confirm_model),
    )
