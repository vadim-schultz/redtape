"""Policy rules that enqueue secondary discovery tasks after catalogue upsert."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cache

from app.features.discovery.domain.steckbrief_key import steckbrief_key
from app.features.discovery.repositories import DiscoveryRepository, TaskTarget
from app.features.discovery.services.task_enqueue import enqueue_task_with_outcome
from app.models.discovery import (
    CatalogueService,
    DiscoverySource,
    DiscoveryTask,
    DiscoveryTaskKind,
)

FIM_PORTAL_BASE_URL = "https://fimportal.de"
ENRICH_METADATA_PRIORITY = 200
HARVEST_PAYLOAD_PRIORITY = 50
FIM_ENRICH_SOURCES = frozenset({DiscoverySource.GOVDATA, DiscoverySource.PVOG})
# Keep equal to EXTRACTOR_VERSION in apps/discovery-ingest/discovery_ingest/harvest/pvog.py; a bump re-harvests.
PVOG_HARVESTER_VERSION = "1"
# pvog/targets.py writes state rows as pvog:{state}:lb:{id}; a state row gets no FIM task.
PVOG_STATE_EXTERNAL_ID = re.compile(r"^pvog:\d{2}:lb:")
SourceRecord = Callable[[CatalogueService], Mapping[str, object]]
"""Read the source record of a catalogue row through its pointer; a row without one has ``{}``."""
RecordRead = Callable[[], Mapping[str, object]]
"""The record of one row for one fanout call; the store is read at most once per call (D-44)."""


@dataclass(frozen=True, slots=True)
class FanoutTaskSpec:
    """One task to enqueue when fanout policy matches a catalogue row."""

    kind: DiscoveryTaskKind
    target_url: str
    priority: int
    input_key: str | None = None


def _is_pvog_state_row(service: CatalogueService) -> bool:
    return service.source == DiscoverySource.PVOG and PVOG_STATE_EXTERNAL_ID.match(service.external_id) is not None


def _enrich_key(service: CatalogueService, record: RecordRead) -> str | None:
    """Return the stored steckbrief key, or the key in the source record when the stored key is NULL (D-45)."""
    if service.source not in FIM_ENRICH_SOURCES or _is_pvog_state_row(service):
        return None
    return service.steckbrief_key or steckbrief_key(record())


def _fim_enrich_spec(service: CatalogueService, record: RecordRead) -> FanoutTaskSpec | None:
    key = _enrich_key(service, record)
    if key is None:
        return None
    return FanoutTaskSpec(
        kind=DiscoveryTaskKind.ENRICH_METADATA,
        target_url=f"{FIM_PORTAL_BASE_URL}/api/v1/leistung-steckbriefe/{key}",
        priority=ENRICH_METADATA_PRIORITY,
    )


def _has_details(record: Mapping[str, object]) -> bool:
    details = record.get("details")
    return isinstance(details, list) and len(details) > 0


def _harvest_spec(service: CatalogueService, record: RecordRead) -> FanoutTaskSpec | None:
    if service.source != DiscoverySource.PVOG or not _has_details(record()):
        return None
    return FanoutTaskSpec(
        kind=DiscoveryTaskKind.HARVEST_PAYLOAD,
        target_url=service.portal_url or f"pvog-payload:{service.external_id}",
        priority=HARVEST_PAYLOAD_PRIORITY,
        input_key=f"pvog-payload@{PVOG_HARVESTER_VERSION}",
    )


FanoutRule = Callable[[CatalogueService, RecordRead], FanoutTaskSpec | None]

FANOUT_RULES: tuple[FanoutRule, ...] = (_fim_enrich_spec, _harvest_spec)


def fanout_specs_for_service(service: CatalogueService, source_record: SourceRecord) -> list[FanoutTaskSpec]:
    """Return task specs implied by fanout policy for ``service``; its record is read at most once (D-44)."""
    record = cache(lambda: source_record(service))
    specs: list[FanoutTaskSpec] = []
    for rule in FANOUT_RULES:
        spec = rule(service, record)
        if spec is not None:
            specs.append(spec)
    return specs


def apply_fanout_for_service(
    repo: DiscoveryRepository, service: CatalogueService, source_record: SourceRecord
) -> list[DiscoveryTask]:
    """Insert pending fanout tasks and record ``task_enqueued`` events (idempotent)."""
    outcomes = [
        enqueue_task_with_outcome(repo, _target(service, spec), priority=spec.priority)
        for spec in fanout_specs_for_service(service, source_record)
    ]
    return [outcome.task for outcome in outcomes if outcome.created]


def _target(service: CatalogueService, spec: FanoutTaskSpec) -> TaskTarget:
    return TaskTarget(
        catalogue_service_id=service.id, kind=spec.kind, target_url=spec.target_url, input_key=spec.input_key
    )
