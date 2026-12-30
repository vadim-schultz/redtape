"""The key file of the gate: one JSON row per entry, kept outside the repository (D2, step 8)."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class KeyFileError(ValueError):
    """A key row that does not parse; the message names its line."""


class KeyFileExistsError(FileExistsError):
    """A key file that already exists; the key is never overwritten."""


class KeyRow(BaseModel):
    """One entry of the key: its text, the names its retrieval offered, and the names that a person labelled."""

    model_config = ConfigDict(extra="forbid")

    n: int = Field(ge=0)
    entry: str = Field(min_length=1)
    offered: list[str] = Field(default_factory=list)
    required: list[str] | None = None
    acceptable: list[str] = Field(default_factory=list)
    checked_by_owner: bool = False


def read_key(path: Path) -> list[KeyRow]:
    """Return the rows of the key file at ``path``, in file order; a row that does not parse raises :class:`KeyFileError`."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [_parse_line(number, line) for number, line in enumerate(lines, start=1) if line.strip()]


def write_key(path: Path, rows: Sequence[KeyRow]) -> None:
    """Create the key file with one JSON row per line; an existing file raises :class:`KeyFileExistsError`."""
    refuse_existing(path)
    with path.open("x", encoding="utf-8") as handle:
        handle.writelines(f"{row.model_dump_json()}\n" for row in rows)


def refuse_existing(path: Path) -> None:
    """Raise :class:`KeyFileExistsError` when ``path`` exists, so that no call is made for a key that cannot be written."""
    if path.exists():
        raise KeyFileExistsError(f"{path} exists; the key file is never overwritten")


def key_sha256(path: Path) -> str:
    """Return the SHA-256 of the key file's bytes, which the gate report names."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _parse_line(number: int, line: str) -> KeyRow:
    """Return the row of one line, or raise :class:`KeyFileError` with the line number."""
    try:
        return KeyRow.model_validate_json(line)
    except ValidationError as err:
        raise KeyFileError(f"line {number} does not parse: {err.error_count()} error(s)") from err
