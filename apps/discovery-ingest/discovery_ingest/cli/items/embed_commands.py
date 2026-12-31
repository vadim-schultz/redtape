"""``items embed``: embed the due registry item texts and post their vectors, then print the run's totals as JSON (D4b)."""

from __future__ import annotations

import typer

from discovery_ingest.cli.context import api_client
from discovery_ingest.cli.errors import fail, handles_api_errors
from discovery_ingest.cli.items.commands import EXIT_MISSING_SETTINGS, items_app
from discovery_ingest.extract.embedding.client import CloudflareEmbeddingClient
from discovery_ingest.items.embed import ItemEmbedder
from discovery_ingest.llm_settings import LlmSettings


@items_app.command("embed")
@handles_api_errors("items")
def items_embed(ctx: typer.Context) -> None:
    """Embed the registry item texts that are due with the configured model, and print the run's totals as JSON."""
    settings = LlmSettings()
    missing = settings.missing_ai_credentials()
    if missing:
        fail(f"items embed needs these environment variables: {', '.join(missing)}", EXIT_MISSING_SETTINGS)
    embedder = CloudflareEmbeddingClient(settings, model=settings.embedding_model)
    report = ItemEmbedder(api_client(ctx).items, embedder, settings.embedding_model).run()
    typer.echo(report.model_dump_json())
