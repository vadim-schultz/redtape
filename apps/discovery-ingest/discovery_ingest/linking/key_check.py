"""Check a key before any model call: every row labelled, and every name a registry document (D2, step 8)."""

from __future__ import annotations

from collections.abc import Collection, Sequence

from discovery_ingest.linking.key_file import KeyRow


class KeyRefused(Exception):
    """A key that the gate cannot score; ``problems`` lists each reason, one per row."""

    def __init__(self, problems: Sequence[str]) -> None:
        """Keep the problems and name them in the message."""
        super().__init__("; ".join(problems))
        self.problems = list(problems)


def check_key(rows: Sequence[KeyRow], document_names: Collection[str]) -> None:
    """Raise :class:`KeyRefused` with every problem of ``rows``; a key with none passes."""
    problems = [*_unlabelled(rows), *_unknown(rows, document_names)]
    if problems:
        raise KeyRefused(problems)


def _unlabelled(rows: Sequence[KeyRow]) -> list[str]:
    """Return one problem per row that no person labelled."""
    return [f"row {row.n} is unlabelled" for row in rows if row.required is None]


def _unknown(rows: Sequence[KeyRow], document_names: Collection[str]) -> list[str]:
    """Return one problem per required or acceptable name that is no registry document."""
    return [
        f"row {row.n} names an unknown document: {name}"
        for row in rows
        for name in [*(row.required or []), *row.acceptable]
        if name not in document_names
    ]
