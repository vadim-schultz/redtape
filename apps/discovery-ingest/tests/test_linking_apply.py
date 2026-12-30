"""``items apply-private``: the approved rows become document items, the whole file is checked first, and nothing is linked (D2, step 12)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest
from discovery_ingest.cli.items import apply_commands, items_app
from discovery_ingest.items.models import RegistryPutRequest, RegistryPutResponse
from discovery_ingest.linking.apply_private import ApplyReport, apply_private
from discovery_ingest.linking.apply_read import ProposalError
from typer.testing import CliRunner

HEADER = "approved\tname\tmentions\texamples"


def _write(path: Path, rows: Sequence[str]) -> Path:
    """Write the proposal file with its header and ``rows``; each row is four tab-separated columns."""
    path.write_text("\n".join([HEADER, *rows]) + "\n", encoding="utf-8")
    return path


class FakeRegistry:
    """Record each ``PUT`` body, and answer every item as created."""

    def __init__(self, refused: Sequence[str] = ()) -> None:
        self._refused = list(refused)
        self.bodies: list[RegistryPutRequest] = []

    def put(self, body: RegistryPutRequest) -> RegistryPutResponse:
        """Record the body and answer its items as created, except the names that are refused."""
        self.bodies.append(body)
        created = [item.name for item in body.items if item.name not in self._refused]
        return RegistryPutResponse(
            created=len(created),
            existing=0,
            keys_assigned=0,
            keys_unnamed=0,
            refused=[item.name for item in body.items if item.name in self._refused],
            conflicts=[],
        )


def test_apply_private_adds_only_the_approved_items(tmp_path: Path) -> None:
    """Happy path: only the rows marked yes are posted, as documents with no keys; the rest are left alone."""
    path = _write(
        tmp_path / "private.tsv",
        [
            "yes\tVollmacht\t7\tVollmacht für Bekannte",
            "no\tAntragsformular\t9\tAntragsformular",
            "\tMeldebescheinigung\t4\tMeldebescheinigung",
        ],
    )
    registry = FakeRegistry()

    report = apply_private(path, registry)

    assert [body.model_dump() for body in registry.bodies] == [
        {"items": [{"name": "Vollmacht", "item_kind": "document", "keys": []}], "unnamed_keys": []}
    ]
    assert report == ApplyReport(approved=1, created=1, existing=0, refused=[])


def test_apply_private_rejects_a_bad_row_before_any_write(tmp_path: Path) -> None:
    """Negative path: one row with an unknown answer in ``approved`` refuses the whole file, and no PUT is sent."""
    path = _write(
        tmp_path / "private.tsv",
        [
            "yes\tVollmacht\t7\tVollmacht für Bekannte",
            "maybe\tWohnungsgeberbestätigung\t3\tWohnungsgeberbestätigung",
        ],
    )
    registry = FakeRegistry()

    with pytest.raises(ProposalError, match="row 2"):
        apply_private(path, registry)

    assert registry.bodies == []


def test_apply_private_rejects_an_empty_name_before_any_write(tmp_path: Path) -> None:
    """Negative path: a yes row with no name refuses the file, and the valid rows above it are not sent either."""
    path = _write(
        tmp_path / "private.tsv",
        [
            "yes\tVollmacht\t7\tVollmacht für Bekannte",
            "yes\t\t3\tohne Name",
        ],
    )
    registry = FakeRegistry()

    with pytest.raises(ProposalError, match="row 2"):
        apply_private(path, registry)

    assert registry.bodies == []


def test_apply_private_cli_exits_2_and_writes_nothing_on_a_bad_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative path at the command: a bad row exits 2 and the registry receives no request."""
    path = _write(tmp_path / "private.tsv", ["vielleicht\tVollmacht\t7\tVollmacht"])
    registry = FakeRegistry()
    monkeypatch.setattr(apply_commands, "build_registry_writer", lambda ctx: registry)

    result = CliRunner().invoke(items_app, ["apply-private", "--file", str(path)])

    assert result.exit_code == 2, result.output
    assert registry.bodies == []


def test_apply_private_cli_prints_the_refused_names(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Happy path at the command: the report prints the counts and the names the registry refused."""
    path = _write(tmp_path / "private.tsv", ["yes\tVollmacht\t7\tVollmacht", "yes\tSteuerbescheid\t2\tSteuerbescheid"])
    registry = FakeRegistry(refused=["Steuerbescheid"])
    monkeypatch.setattr(apply_commands, "build_registry_writer", lambda ctx: registry)

    result = CliRunner().invoke(items_app, ["apply-private", "--file", str(path)])

    assert result.exit_code == 0, result.output
    assert "Steuerbescheid" in result.stdout
    assert ApplyReport.model_validate_json(result.stdout.splitlines()[-1]).refused == ["Steuerbescheid"]
