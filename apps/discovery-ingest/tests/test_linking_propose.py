"""``items propose-private``: the private candidates are grouped by name and written once, never over a file (D2, step 11)."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from uuid import UUID

import pytest
from discovery_ingest.cli.items import items_app, propose_commands
from discovery_ingest.items.models import EntryDecisionRead, EntryRead
from discovery_ingest.linking.due import candidates_sha256
from discovery_ingest.linking.propose import ProposeRequest, propose_private
from discovery_ingest.linking.propose_name import PRIVATE_NAMING_SYSTEM
from typer.testing import CliRunner

APPROVED = "link-0123456789ab"
CANDIDATES = candidates_sha256([UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")])
EXPECTED_SYSTEM = (
    "You get numbered entries from lists of required documents of German public services. For each entry, give "
    "the short German name of the document the applicant must bring, when a private person or body can issue or write "
    "it (for example 'Wohnungsgeberbestätigung', 'Vollmacht', 'Arbeitgeberbescheinigung'). Use null for an application "
    'form, a general word, a fragment or anything else. Answer with JSON only: {"<number>": "<name or null>"}.'
)
HEADER = ["approved", "name", "mentions", "examples"]


def _sha(text: str) -> str:
    """Return the SHA-256 of an entry text, as the API keys an entry."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _entry(text: str, count: int, decision: EntryDecisionRead | None) -> EntryRead:
    """Return one entry as the API serves it, with its decision."""
    return EntryRead(text_sha256=_sha(text), text=text, service_count=count, decision=decision)


def _decided(link_count: int = 0, version: str = APPROVED) -> EntryDecisionRead:
    """Return a decided decision of ``version`` with ``link_count`` links."""
    return EntryDecisionRead(
        linker_version=version,
        candidates_sha256=CANDIDATES,
        outcome="decided",
        attempts=1,
        link_count=link_count,
    )


class FakeNaming:
    """Name the numbered entries of each user message from a fixed text-to-name map, and record every call."""

    def __init__(self, names_by_text: Mapping[str, str | None], *, answer: str | None = None) -> None:
        self._names = dict(names_by_text)
        self._answer = answer
        self.systems: list[str] = []
        self.users: list[str] = []

    def answer(self, system: str, user: str) -> str:
        """Return the JSON object of the names, or ``answer`` verbatim when a fixed answer is set."""
        self.systems.append(system)
        self.users.append(user)
        if self._answer is not None:
            return self._answer
        numbered = re.findall(r"^(\d+)\. (.*)$", user, re.MULTILINE)
        return json.dumps({number: self._names.get(text) for number, text in numbered}, ensure_ascii=False)


def _entries() -> list[EntryRead]:
    """Return the fixture entries: four private candidates, and one each that must not be proposed."""
    return [
        _entry("Vollmacht für Bekannte", 5, _decided()),
        _entry("Vollmacht zur Abholung", 2, _decided()),
        _entry("Wohnungsgeberbestätigung", 3, _decided()),
        _entry("Antragsformular", 9, _decided()),
        _entry("Personalausweis", 1, None),
        _entry("Meldebescheinigung", 4, _decided(link_count=1)),
        _entry("Geburtsurkunde", 6, _decided(version="link-ffffffffffff")),
    ]


NAMES = {
    "Vollmacht für Bekannte": "Vollmacht",
    "Vollmacht zur Abholung": "Vollmacht",
    "Wohnungsgeberbestätigung": "Wohnungsgeberbestätigung",
    "Antragsformular": None,
}


def _read_tsv(path: Path) -> list[list[str]]:
    """Return the rows of a TSV file, header first."""
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle, delimiter="\t"))


def test_propose_private_writes_grouped_names_by_mentions(tmp_path: Path) -> None:
    """Happy path: only decided, approved, unlinked entries are named; names are grouped and sorted by mentions."""
    out = tmp_path / "private.tsv"
    naming = FakeNaming(NAMES)

    report = propose_private(
        ProposeRequest(out=out, top=10, approved=APPROVED, existing_names=frozenset()),
        _entries(),
        naming,
    )

    assert _read_tsv(out) == [
        HEADER,
        ["", "Vollmacht", "7", "Vollmacht für Bekannte | Vollmacht zur Abholung"],
        ["", "Wohnungsgeberbestätigung", "3", "Wohnungsgeberbestätigung"],
    ]
    assert (report.selected, report.groups) == (4, 2)
    assert naming.systems == [EXPECTED_SYSTEM]
    assert PRIVATE_NAMING_SYSTEM == EXPECTED_SYSTEM


def test_propose_private_drops_existing_names_and_keeps_an_existing_file(tmp_path: Path) -> None:
    """Negative path: a name that the registry holds (in any case) is dropped; an existing file is kept and no call is made."""
    out = tmp_path / "private.tsv"
    naming = FakeNaming(NAMES)

    propose_private(
        ProposeRequest(out=out, top=10, approved=APPROVED, existing_names=frozenset({"vollmacht"})),
        _entries(),
        naming,
    )

    assert _read_tsv(out) == [HEADER, ["", "Wohnungsgeberbestätigung", "3", "Wohnungsgeberbestätigung"]]
    before = out.read_bytes()
    calls = len(naming.users)

    with pytest.raises(FileExistsError):
        propose_private(
            ProposeRequest(out=out, top=10, approved=APPROVED, existing_names=frozenset()),
            _entries(),
            naming,
        )

    assert out.read_bytes() == before
    assert len(naming.users) == calls


def test_propose_private_asks_forty_texts_per_call(tmp_path: Path) -> None:
    """Happy path: forty texts go in one naming call, and the forty-first starts a second call."""
    entries = [_entry(f"Dokument {number:02d}", 1, _decided()) for number in range(41)]
    naming = FakeNaming({})

    propose_private(
        ProposeRequest(out=tmp_path / "private.tsv", top=41, approved=APPROVED, existing_names=frozenset()),
        entries,
        naming,
    )

    assert [user.count("\n") + 1 for user in naming.users] == [40, 1]


def test_propose_private_names_nothing_from_an_unreadable_answer(tmp_path: Path) -> None:
    """Negative path: an answer that holds no JSON object names none of its texts, and the run writes an empty list."""
    out = tmp_path / "private.tsv"

    report = propose_private(
        ProposeRequest(out=out, top=10, approved=APPROVED, existing_names=frozenset()),
        _entries(),
        FakeNaming({}, answer="I cannot help with that."),
    )

    assert _read_tsv(out) == [HEADER]
    assert (report.selected, report.groups) == (4, 0)


def test_propose_private_refuses_an_existing_file_from_the_command_before_any_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative path: the command exits 2 for an existing file and builds no naming model."""
    out = tmp_path / "private.tsv"
    out.write_text("kept\n", encoding="utf-8")
    built: list[object] = []

    def refuse_build(ctx: object) -> propose_commands.ProposeSetup:
        """Record the build; the test fails if the command reaches it."""
        built.append(ctx)
        raise AssertionError("the naming model must not be built")

    monkeypatch.setattr(propose_commands, "build_propose_setup", refuse_build)

    result = CliRunner().invoke(items_app, ["propose-private", "--out", str(out)])

    assert result.exit_code == 2, result.output
    assert built == []
    assert out.read_text(encoding="utf-8") == "kept\n"
