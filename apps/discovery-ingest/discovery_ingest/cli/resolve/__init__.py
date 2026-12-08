"""The ``resolve`` command group: ``drain`` posts verdicts for the resolution queue, ``summary`` counts it."""

from discovery_ingest.cli.resolve.commands import resolve_app

__all__ = ["resolve_app"]
