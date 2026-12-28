"""Layering and configuration guards for the snapshot enqueue (chapter 09)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from uuid import UUID, uuid4

from app.features.discovery.services.page_reads import ProcedurePageReads
from app.features.translation.domain.page_state import PageState
from app.features.translation.repositories.snapshot_enqueue import PageStateRepository
from app.features.translation.services.enqueue import TranslationEnqueuer
from app.features.translation.services.snapshot_enqueue import SnapshotEnqueuer
from app.models.snapshot_translation import SnapshotTranslationTask
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from discovery_support import _catalogue
from layout_ast import APP_ROOT, module_imports
from search_support import search_store
from snapshot_machine_support import SHA_A, add_snapshot


def _translation_repository_hits(path: Path, source: str | None = None) -> list[tuple[int, str]]:
    """Every import in ``path`` of a translation module whose name is a repository."""
    return [
        (lineno, dotted)
        for lineno, dotted in module_imports(path, source=source)
        if dotted.startswith("app.features.translation.") and ("repository" in dotted or "repositories" in dotted)
    ]


def _discovery_repository_hits(path: Path, source: str | None = None) -> list[tuple[int, str]]:
    """Every import in ``path`` of a discovery repository module."""
    return [
        (lineno, dotted)
        for lineno, dotted in module_imports(path, source=source)
        if dotted.startswith(("app.features.discovery.repository", "app.features.discovery.repositories"))
    ]


def test_no_discovery_module_imports_a_translation_repository() -> None:
    discovery = sorted((APP_ROOT / "features" / "discovery").rglob("*.py"))
    offenders = [
        (path.relative_to(APP_ROOT).as_posix(), lineno, dotted)
        for path in discovery
        for lineno, dotted in _translation_repository_hits(path)
    ]

    assert offenders == []


def test_the_import_check_flags_a_discovery_module_that_imports_a_translation_repository() -> None:
    path = APP_ROOT / "features" / "discovery" / "_synthetic.py"
    source = "from app.features.translation.repositories.snapshot import SnapshotRepository\n"

    assert _translation_repository_hits(path, source=source) == [
        (1, "app.features.translation.repositories.snapshot.SnapshotRepository")
    ]


def test_translation_check_matches_plural_package() -> None:
    """A translation import from a plural ``repositories`` package is a repository hit."""
    path = APP_ROOT / "features" / "discovery" / "_synthetic.py"
    source = "from app.features.translation.repositories.snapshot import SnapshotRepository\n"

    assert _translation_repository_hits(path, source=source) == [
        (1, "app.features.translation.repositories.snapshot.SnapshotRepository")
    ]


def test_discovery_check_matches_plural_package() -> None:
    """A discovery import from a plural ``repositories`` package is a repository hit."""
    path = APP_ROOT / "features" / "translation" / "services" / "snapshot_enqueue.py"
    source = "from app.features.discovery.repositories.tasks import TaskRepository\n"

    assert _discovery_repository_hits(path, source=source) == [
        (1, "app.features.discovery.repositories.tasks.TaskRepository")
    ]


def test_the_snapshot_enqueue_never_imports_a_discovery_repository() -> None:
    path = APP_ROOT / "features" / "translation" / "services" / "snapshot_enqueue.py"

    assert _discovery_repository_hits(path) == []


class _FakePageReads:
    """Candidate reads that hold one fixed candidate list per page and record each page list they are asked for."""

    def __init__(self, candidates: dict[UUID, tuple[UUID, ...]]) -> None:
        """Hold the candidates to return."""
        self._candidates = candidates
        self.asked: list[list[UUID]] = []

    def candidate_ids_by_page(self, catalogue_ids: Sequence[UUID]) -> dict[UUID, tuple[UUID, ...]]:
        """Record the pages asked for and return the candidates held for them."""
        self.asked.append(list(catalogue_ids))
        return {page: self._candidates[page] for page in catalogue_ids if page in self._candidates}


def test_page_state_repository_uses_the_reads_it_is_given(db_session: Session) -> None:
    page = _catalogue(db_session, external_id="svc-given-reads")
    add_snapshot(db_session, page, SHA_A)
    reads = _FakePageReads({page.id: (uuid4(),)})

    states = PageStateRepository(db_session, reads).load({page.id: SHA_A})

    assert reads.asked == [[page.id]]
    assert states == [PageState(page.id, SHA_A, {}, frozenset(), (0.0,), 1)]


def test_snapshot_enqueue_repository_imports_no_other_feature() -> None:
    path = APP_ROOT / "features" / "translation" / "repositories" / "snapshot_enqueue.py"
    offenders = [
        (lineno, dotted)
        for lineno, dotted in module_imports(path)
        if dotted.startswith("app.features.") and not dotted.startswith("app.features.translation.")
    ]

    assert offenders == []


def test_with_no_target_locales_nothing_is_enqueued(db_session: Session) -> None:
    page = _catalogue(db_session, external_id="svc-no-locales")
    add_snapshot(db_session, page, SHA_A)

    pages = ProcedurePageReads.for_session(db_session)
    SnapshotEnqueuer(db_session, (), pages=pages).enqueue_pages([page.id])
    TranslationEnqueuer(db_session, (), pages=pages, object_store=search_store()).enqueue_many([], [page.id])

    assert db_session.scalar(select(func.count()).select_from(SnapshotTranslationTask)) == 0
