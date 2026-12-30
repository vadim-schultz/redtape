"""Read the reviewed proposal file: its header and the four columns of each row, before any row is checked (D2, step 12)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

HEADER = ("approved", "name", "mentions", "examples")
"""The columns that ``items propose-private`` writes, in order."""
TAB = "\t"
"""The column separator of the proposal file."""


class ProposalError(ValueError):
    """A proposal file that cannot be applied; ``problems`` lists each reason, one per row."""

    def __init__(self, problems: list[str]) -> None:
        """Keep the problems and name them in the message."""
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True, slots=True)
class ProposalRow:
    """One row of the reviewed file: its data row number (from 1), the owner's answer, and the name."""

    row: int
    approved: str
    name: str


def read_proposals(path: Path) -> list[ProposalRow]:
    """Return the data rows of the file at ``path``; a header that differs or a row with other than four columns raises."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or tuple(lines[0].split(TAB)) != HEADER:
        raise ProposalError([f"the header must be {TAB.join(HEADER)}"])
    return [_parse(number, line) for number, line in enumerate(lines[1:], start=1) if line.strip()]


def _parse(number: int, line: str) -> ProposalRow:
    """Return the row of one data line, or raise :class:`ProposalError` when it has other than four columns."""
    columns = line.split(TAB)
    if len(columns) != len(HEADER):
        raise ProposalError([f"row {number} has {len(columns)} columns, not {len(HEADER)}"])
    return ProposalRow(row=number, approved=columns[0].strip(), name=columns[1].strip())
