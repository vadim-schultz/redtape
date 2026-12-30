"""``items link``: the approval is read before any model call, and the run prints one JSON report (D2, step 9)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence

import pytest
from discovery_ingest.cli.items import items_app, link_commands
from discovery_ingest.extract.llm.errors import LlmQuotaExceeded
from discovery_ingest.items.models import EntriesPage, EntryDecisionPut, EntryDecisionRead, EntryRead
from discovery_ingest.linking.decide import LinkModels
from discovery_ingest.linking.link_run import LinkPorts
from discovery_ingest.linking.version import linker_version
from typer.testing import CliRunner

from linking_fakes import INPUTS, FakeChooser, FakeRetrieval

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_FAILED = 1
VERSION = linker_version(INPUTS)
OTHER_VERSION = "link-ffffffffffff"


def _sha(text: str) -> str:
    """Return the SHA-256 of an entry text, as the API keys an entry."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class FakeItems:
    """Serve one page of entries with the approved version, and store each decision it is sent."""

    def __init__(self, texts: Sequence[str], approved: str | None) -> None:
        self._texts = list(texts)
        self._approved = approved
        self.puts: list[str] = []

    def entries_page(self, *, cursor: str | None, limit: int) -> EntriesPage:
        """Return every entry on one page, with the approved version."""
        entries = [EntryRead(text_sha256=_sha(text), text=text, service_count=1, decision=None) for text in self._texts]
        return EntriesPage(entries=entries, approved_linker_version=self._approved, next_cursor=None)

    def put_decision(self, text_sha256: str, body: EntryDecisionPut) -> EntryDecisionRead:
        """Record the text that was written and echo the decision."""
        self.puts.append(text_sha256)
        return EntryDecisionRead(
            linker_version=body.linker_version,
            candidates_sha256=body.candidates_sha256,
            outcome=body.outcome,
            attempts=body.attempts,
            link_count=len(body.links),
        )


class QuotaChooser:
    """Raise the quota error on every call, as a Workers AI quota does."""

    def __init__(self, model: str) -> None:
        self.model = model
        self.calls: list[str] = []

    def choose(self, entry: str, names: Sequence[str]) -> tuple[int, ...] | None:
        """Record the call and raise the quota error."""
        self.calls.append(entry)
        raise LlmQuotaExceeded("quota")


def _setup(
    monkeypatch: pytest.MonkeyPatch,
    items: FakeItems,
    *,
    finder: FakeChooser | QuotaChooser,
    confirmer: FakeChooser,
    retrieval: FakeRetrieval,
) -> None:
    """Replace the builder that reads the API and the credentials with the fakes."""
    ports = LinkPorts(
        sink=items,
        candidates=retrieval,
        models=LinkModels(finder=finder, confirmer=confirmer),
        linker_version=VERSION,
    )
    setup = link_commands.LinkSetup(items=items, ports=ports, concurrency=2)
    monkeypatch.setattr(link_commands, "build_link_setup", lambda ctx: setup)


def test_link_with_no_approved_version_says_so_and_exits_0(monkeypatch: pytest.MonkeyPatch) -> None:
    """Happy path: with no approved version the command says so, exits 0, and calls no model and writes nothing."""
    items = FakeItems(["e0"], approved=None)
    retrieval = FakeRetrieval({"e0": ["Alpha"]})
    finder = FakeChooser(INPUTS.finder_model, {"e0": (1,)})
    _setup(monkeypatch, items, finder=finder, confirmer=FakeChooser(INPUTS.confirm_model, {}), retrieval=retrieval)

    result = CliRunner().invoke(items_app, ["link"])

    assert result.exit_code == EXIT_OK, result.output
    assert "skipped: no approved linker version" in result.output
    assert (retrieval.calls, finder.calls, items.puts) == ([], [], [])


def test_link_with_an_unapproved_version_calls_no_model_and_writes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative path: an approved version that differs exits 1 before any embedding or model call, and writes nothing."""
    items = FakeItems(["e0"], approved=OTHER_VERSION)
    retrieval = FakeRetrieval({"e0": ["Alpha"]})
    finder = FakeChooser(INPUTS.finder_model, {"e0": (1,)})
    confirmer = FakeChooser(INPUTS.confirm_model, {"e0": (1,)})
    _setup(monkeypatch, items, finder=finder, confirmer=confirmer, retrieval=retrieval)

    result = CliRunner().invoke(items_app, ["link"])

    assert result.exit_code == EXIT_FAILED, result.output
    assert "approved linker version" in result.output
    assert (retrieval.calls, finder.calls, confirmer.calls, items.puts) == ([], [], [], [])


def test_link_prints_one_json_report_on_completion(monkeypatch: pytest.MonkeyPatch) -> None:
    """Happy path: a run that completes exits 0 and prints its report as one JSON line."""
    items = FakeItems(["e0"], approved=VERSION)
    retrieval = FakeRetrieval({"e0": ["Alpha"]})
    finder = FakeChooser(INPUTS.finder_model, {"e0": (1,)})
    confirmer = FakeChooser(INPUTS.confirm_model, {"e0": (1,)})
    _setup(monkeypatch, items, finder=finder, confirmer=confirmer, retrieval=retrieval)

    result = CliRunner().invoke(items_app, ["link"])

    assert result.exit_code == EXIT_OK, result.output
    report = json.loads(result.stdout.splitlines()[-1])
    assert (report["entries"], report["due"], report["decided"], report["links"]) == (1, 1, 1, 1)
    assert report["stop_reason"] == "completed"


def test_link_exits_1_and_reports_the_quota_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative path: a quota stop exits 1, and the report names the stop reason."""
    items = FakeItems(["e0"], approved=VERSION)
    retrieval = FakeRetrieval({"e0": ["Alpha"]})
    _setup(
        monkeypatch,
        items,
        finder=QuotaChooser(INPUTS.finder_model),
        confirmer=FakeChooser(INPUTS.confirm_model, {}),
        retrieval=retrieval,
    )

    result = CliRunner().invoke(items_app, ["link"])

    assert result.exit_code == EXIT_FAILED, result.output
    report = json.loads(result.stdout.splitlines()[-1])
    assert (report["stop_reason"], report["decided"], items.puts) == ("quota exceeded", 0, [])


def test_zero_concurrency_exits_2_before_a_call_and_a_quota_error_starts_no_new_entry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Negative path, two parts: zero workers exit 2 before the setup is built, and one worker stops at the quota
    error without starting the entries after it."""
    built: list[object] = []
    items = FakeItems(["e0", "e1", "e2"], approved=VERSION)
    retrieval = FakeRetrieval({"e0": ["Alpha"], "e1": ["Beta"], "e2": ["Gamma"]})
    quota = QuotaChooser(INPUTS.finder_model)
    ports = LinkPorts(
        sink=items,
        candidates=retrieval,
        models=LinkModels(finder=quota, confirmer=FakeChooser(INPUTS.confirm_model, {})),
        linker_version=VERSION,
    )
    setup = link_commands.LinkSetup(items=items, ports=ports, concurrency=2)

    def count_build(ctx: object) -> link_commands.LinkSetup:
        """Record that the setup was built, and return it."""
        built.append(ctx)
        return setup

    monkeypatch.setattr(link_commands, "build_link_setup", count_build)

    zero = CliRunner().invoke(items_app, ["link", "--concurrency", "0"])
    assert zero.exit_code == EXIT_USAGE, zero.output
    assert built == []

    one = CliRunner().invoke(items_app, ["link", "--concurrency", "1"])
    report = json.loads(one.stdout.splitlines()[-1])
    assert report["stop_reason"] == "quota exceeded"
    assert quota.calls == ["e0"]
