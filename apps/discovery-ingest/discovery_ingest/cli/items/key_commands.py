"""``items sample-key`` and ``items eval``: draw the key of the gate, then score the pipeline on it (D2, step 8)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from discovery_ingest.cli.context import api_client
from discovery_ingest.cli.errors import EXIT_FAILED, EXIT_USAGE, fail, handles_api_errors
from discovery_ingest.cli.items.commands import items_app
from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.linking.chat import CloudflareChat
from discovery_ingest.linking.chooser import CloudflareChooser
from discovery_ingest.linking.decide import LinkModels
from discovery_ingest.linking.embedding import link_text_embedder
from discovery_ingest.linking.eval_report import EvalReport, write_report
from discovery_ingest.linking.eval_run import EvalPorts, run_eval
from discovery_ingest.linking.key_check import KeyRefused
from discovery_ingest.linking.key_file import KeyFileError, KeyRow, key_sha256, read_key
from discovery_ingest.linking.key_sample import KeySampleError, SamplePorts, SampleSpec, collect_entries, sample_key
from discovery_ingest.linking.retrieval import RegistryDocument, Retriever
from discovery_ingest.linking.settings import LinkSettings
from discovery_ingest.linking.version import current_inputs

DEFAULT_REPORT = "~/redtape-probes/regional-coverage/linking/gate-report.json"
"""Where the gate report goes by default: outside the repository, with the key and the TSV."""


@items_app.command("sample-key")
@handles_api_errors("items")
def items_sample_key(
    ctx: typer.Context,
    out: Annotated[Path, typer.Option("--out", help="The new key file. An existing file is never overwritten.")],
    size: Annotated[int, typer.Option("--size", min=1, help="Entries to draw.")] = 400,
    seed: Annotated[int, typer.Option("--seed", help="Seed of the draw.")] = 7,
) -> None:
    """Draw unlabelled key rows, weighted by service count, with the names that retrieval offers for each."""
    ports = build_sample_ports(ctx)
    try:
        written = sample_key(SampleSpec(out=out, size=size, seed=seed), ports.entries, ports.candidates)
    except (FileExistsError, KeySampleError) as err:
        fail(f"items sample-key refused: {err}", EXIT_USAGE)
    typer.echo(json.dumps({"rows": written, "out": str(out)}))


@items_app.command("eval")
@handles_api_errors("items")
def items_eval(
    ctx: typer.Context,
    key: Annotated[Path, typer.Option("--key", help="The labelled key file.")],
    report: Annotated[Path, typer.Option("--report", help="Where the gate report is written.")] = Path(DEFAULT_REPORT),
) -> None:
    """Score the pipeline on the labelled key, write the gate report, and exit 1 when the gate fails."""
    rows = _read_rows(key)
    result = _evaluate(ctx, rows, key)
    write_report(report.expanduser(), result)
    typer.echo(result.model_dump_json(exclude={"mistakes"}))
    if not result.passed:
        raise typer.Exit(EXIT_FAILED)


def build_sample_ports(ctx: typer.Context) -> SamplePorts:
    """Return the ports of the draw: every entry text of the registry, and the retrieval of the names of each row."""
    settings = _link_settings()
    client = api_client(ctx)
    documents = registry_documents(client)
    return SamplePorts(
        entries=collect_entries(client.items),
        candidates=Retriever(link_text_embedder(settings), documents),
    )


def build_eval_ports(ctx: typer.Context) -> EvalPorts:
    """Return the ports of the gate: the registry documents, the retrieval, both models and the linker inputs."""
    settings = _link_settings()
    documents = registry_documents(api_client(ctx))
    return EvalPorts(
        documents=documents,
        candidates=Retriever(link_text_embedder(settings), documents),
        models=_link_models(settings),
        inputs=current_inputs(settings),
    )


def _link_models(settings: LinkSettings) -> LinkModels:
    """Return the finder and the confirmer, which share one chat client and differ only in their model names."""
    chat = CloudflareChat(settings)
    return LinkModels(
        finder=CloudflareChooser(chat, model=settings.link_finder_model),
        confirmer=CloudflareChooser(chat, model=settings.link_confirm_model),
    )


def registry_documents(client: DiscoveryIngestClient) -> list[RegistryDocument]:
    """Return the registry's document items, the only items that an entry can link to."""
    listed = client.items.registry().items
    return [RegistryDocument(item.id, item.name) for item in listed if item.item_kind == "document"]


def _link_settings() -> LinkSettings:
    """Return the linker settings, or exit 2 when a Workers AI variable is missing; values are never printed."""
    settings = LinkSettings()
    missing = settings.missing_ai_credentials()
    if missing:
        fail(f"items needs these environment variables: {', '.join(missing)}", EXIT_USAGE)
    return settings


def _read_rows(key: Path) -> list[KeyRow]:
    """Return the rows of the key file, or exit 2 when it cannot be read."""
    try:
        return read_key(key)
    except (KeyFileError, OSError) as err:
        fail(f"items eval cannot read the key: {err}", EXIT_USAGE)


def _evaluate(ctx: typer.Context, rows: list[KeyRow], key: Path) -> EvalReport:
    """Return the gate report of ``rows``, or exit 2 when the check refuses the key before any model call."""
    ports = build_eval_ports(ctx)
    try:
        return run_eval(rows, ports, key_sha256=key_sha256(key))
    except KeyRefused as refused:
        fail(f"items eval refused the key: {refused}", EXIT_USAGE)
