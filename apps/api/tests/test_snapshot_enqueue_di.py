"""Translation enqueue takes the snapshot page reads as arguments, and Litestar DI wires them (chapter F10c)."""

from __future__ import annotations

import ast
from collections.abc import Sequence
from pathlib import Path
from uuid import UUID

from app.config import settings
from app.features.translation.services.enqueue import TranslationEnqueuer
from app.models.search import WorkTaskStatus
from sqlalchemy.orm import Session

from discovery_support import _catalogue
from layout_ast import APP_ROOT, module_imports
from search_support import search_store
from snapshot_machine_support import SHA_A, task_rows

_DISCOVERY = "app.features.discovery"
_DISCOVERY_DOMAIN = "app.features.discovery.domain"
_TRANSLATION_SNAPSHOT_MODULES = (
    "features/translation/services/snapshot_enqueue.py",
    "features/translation/services/enqueue.py",
    "features/translation/services/translation.py",
    "features/translation/repositories/snapshot_enqueue.py",
)


class _Snapshot:
    """A page snapshot that carries only the sha the enqueue reads."""

    def __init__(self, sha256: str) -> None:
        """Hold ``sha256``."""
        self.sha256 = sha256


class _FakePageReads:
    """Procedure page reads that hold one page with one snapshot and no candidates."""

    def __init__(self, page: UUID, sha256: str) -> None:
        """Hold the one ``page`` and the ``sha256`` of its snapshot."""
        self._page = page
        self._sha256 = sha256

    def latest_snapshots(self, catalogue_ids: Sequence[UUID]) -> dict[UUID, _Snapshot]:
        """Return the held snapshot when ``catalogue_ids`` names the page."""
        return {self._page: _Snapshot(self._sha256)} if self._page in catalogue_ids else {}

    def latest_snapshots_after(self, after: UUID | None, limit: int) -> dict[UUID, _Snapshot]:
        """Return the held snapshot as the only page after ``after``."""
        return {self._page: _Snapshot(self._sha256)}

    def candidate_ids_by_page(self, catalogue_ids: Sequence[UUID]) -> dict[UUID, tuple[UUID, ...]]:
        """Return no candidates: the page is queued by its snapshot alone."""
        return {}


def test_translation_enqueuer_queues_snapshot_pages_from_the_reads_it_is_given(db_session: Session) -> None:
    page = _catalogue(db_session, external_id="svc-injected-reads")
    reads = _FakePageReads(page.id, SHA_A)

    TranslationEnqueuer(db_session, ("en", "de"), pages=reads, object_store=search_store()).enqueue_many([], [page.id])

    for locale in ("en", "de"):
        (task,) = task_rows(db_session, page.id, locale)
        assert task.status is WorkTaskStatus.PENDING
        assert task.source_hash == SHA_A


def _is_discovery_domain(dotted: str) -> bool:
    return dotted == _DISCOVERY_DOMAIN or dotted.startswith(_DISCOVERY_DOMAIN + ".")


def test_translation_services_import_no_discovery_module() -> None:
    offenders = [
        (module, lineno, dotted)
        for module in _TRANSLATION_SNAPSHOT_MODULES
        for lineno, dotted in module_imports(APP_ROOT / module)
        if (dotted == _DISCOVERY or dotted.startswith(_DISCOVERY + ".")) and not _is_discovery_domain(dotted)
    ]

    assert offenders == []


def test_provide_translation_enqueuer_uses_the_procedure_reads_it_is_given(db_session: Session) -> None:
    from app.features.translation.dependencies import provide_translation_enqueuer

    page = _catalogue(db_session, external_id="svc-provided-reads")
    reads = _FakePageReads(page.id, SHA_A)

    provide_translation_enqueuer(db_session, reads, search_store()).enqueue_many([], [page.id])

    for locale in settings.translation_target_locale_codes:
        (task,) = task_rows(db_session, page.id, locale)
        assert task.status is WorkTaskStatus.PENDING
        assert task.source_hash == SHA_A


_ENQUEUER_NAMES = frozenset({"SnapshotEnqueuer", "TranslationEnqueuer"})
_TRANSLATION_SERVICES = APP_ROOT / "features" / "translation" / "services"
_TRANSLATION_PROVIDERS = APP_ROOT / "features" / "translation" / "dependencies.py"


def _callee_name(call: ast.Call) -> str | None:
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return None


def _constructs_an_enqueuer(path: Path) -> list[int]:
    tree = ast.parse(path.read_text(encoding="utf8"), filename=str(path))
    return [
        node.lineno for node in ast.walk(tree) if isinstance(node, ast.Call) and _callee_name(node) in _ENQUEUER_NAMES
    ]


def test_only_the_translation_providers_construct_enqueuers() -> None:
    offenders = [
        (path.relative_to(APP_ROOT).as_posix(), lineno)
        for path in sorted(APP_ROOT.rglob("*.py"))
        if path != _TRANSLATION_PROVIDERS and not path.is_relative_to(_TRANSLATION_SERVICES)
        for lineno in _constructs_an_enqueuer(path)
    ]

    assert offenders == []
