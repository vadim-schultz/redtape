"""The gate of the linker and the linker version: pure rules over the figures of one eval run (D2, step 7)."""

from __future__ import annotations

import re
from dataclasses import replace

import pytest
from discovery_ingest.linking.gate import GateFigures, gate_passed
from discovery_ingest.linking.version import LinkerInputs, linker_version


def _figures(**changes: int) -> GateFigures:
    """Return figures that pass the gate, with the given figures replaced."""
    base = {"entries": 400, "checked_by_owner": 100, "wrong_links": 12, "required_links": 100, "found_links": 80}
    return GateFigures(**(base | changes))


def _inputs() -> LinkerInputs:
    return LinkerInputs(
        finder_model="@cf/deepseek-ai/deepseek-v4.1-flash-1214",
        confirm_model="@cf/zai-org/glm-5.3",
        embedding_model="@cf/baai/bge-m3",
        top_k=10,
        split_pattern=r"(?<!-)\s+oder\s+",
        system="You get one entry",
        user_template="Entry: {entry}\n\nDocuments:\n{listing}",
        first_tokens=4096,
        repair_tokens=16000,
    )


def test_gate_passes_at_exactly_both_bounds() -> None:
    """Happy path: 12 wrong links on 400 entries (3 percent) and 80 of 100 required links (80 percent) pass."""
    assert gate_passed(_figures()) is True


@pytest.mark.parametrize(
    "figures",
    [
        pytest.param(_figures(wrong_links=13), id="13-wrong"),
        pytest.param(_figures(found_links=79), id="79-percent"),
        pytest.param(_figures(checked_by_owner=99), id="99-checked"),
        pytest.param(_figures(required_links=0, found_links=0), id="no-required-link"),
        pytest.param(_figures(entries=399, wrong_links=0), id="399-entries"),
    ],
)
def test_gate_fails_on_13_wrong_79_percent_99_checked_or_no_required_link(figures: GateFigures) -> None:
    """Negative path: one figure beyond a bound, or a key with no required link, fails the gate."""
    assert gate_passed(figures) is False


def test_linker_version_is_a_prefix_and_twelve_hex_digits_and_is_stable() -> None:
    """Happy path: the version is ``link-`` and twelve hex digits, and the same inputs name the same version."""
    version = linker_version(_inputs())

    assert re.fullmatch(r"link-[0-9a-f]{12}", version)
    assert linker_version(_inputs()) == version


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"finder_model": "@cf/other/finder"}, id="finder"),
        pytest.param({"confirm_model": "@cf/other/confirmer"}, id="confirmer"),
        pytest.param({"embedding_model": "@cf/other/embedding"}, id="embedding"),
        pytest.param({"top_k": 11}, id="top-k"),
        pytest.param({"split_pattern": r"\s+und\s+"}, id="split"),
        pytest.param({"system": "You get another entry"}, id="system"),
        pytest.param({"user_template": "Entry: {entry}"}, id="user-template"),
        pytest.param({"first_tokens": 4095}, id="first-tokens"),
        pytest.param({"repair_tokens": 15999}, id="repair-tokens"),
    ],
)
def test_linker_version_changes_with_each_input(change: dict[str, object]) -> None:
    """Negative path: any change to one input of the linker gives a new version, so a new eval is needed."""
    assert linker_version(replace(_inputs(), **change)) != linker_version(_inputs())
