"""The ``items`` command group."""

from discovery_ingest.cli.items import key_commands, link_commands, propose_commands
from discovery_ingest.cli.items.commands import items_app

__all__ = ["items_app", "key_commands", "link_commands", "propose_commands"]
