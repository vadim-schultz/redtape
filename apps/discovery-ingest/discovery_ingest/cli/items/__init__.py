"""The ``items`` command group."""

from discovery_ingest.cli.items import (
    apply_commands,
    describe_commands,
    embed_commands,
    key_commands,
    link_commands,
    propose_commands,
    refresh_commands,
)
from discovery_ingest.cli.items.commands import items_app

__all__ = [
    "apply_commands",
    "describe_commands",
    "embed_commands",
    "items_app",
    "key_commands",
    "link_commands",
    "propose_commands",
    "refresh_commands",
]
