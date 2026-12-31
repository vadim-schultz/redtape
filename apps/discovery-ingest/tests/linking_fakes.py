"""Fakes and rows shared by the ``items eval`` tests: the retrieval, the two models and the gate rows (D2, step 8)."""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence

from discovery_ingest.linking.decide import LinkModels
from discovery_ingest.linking.eval_run import EvalPorts
from discovery_ingest.linking.key_file import KeyRow
from discovery_ingest.linking.retrieval import Candidate, RegistryDocument
from discovery_ingest.linking.version import LinkerInputs

SHA = "c" * 64
INPUTS = LinkerInputs(
    finder_model="finder-model",
    confirm_model="confirm-model",
    embedding_model="embedding-model",
    top_k=10,
    split_pattern=r"(?<!-)\s+oder\s+",
    system="system",
    user_template="user",
    first_tokens=4096,
    repair_tokens=16000,
)


def doc_id(name: str) -> uuid.UUID:
    """Return the document id of a registry name, the same for every call."""
    return uuid.uuid5(uuid.NAMESPACE_URL, name)


class FakeRetrieval:
    """Offer the names listed for each entry, in order, and record each call."""

    def __init__(self, names_by_entry: Mapping[str, Sequence[str]]) -> None:
        self._names = names_by_entry
        self.calls: list[list[str]] = []

    def candidates_for(self, entries: Sequence[str]) -> list[list[Candidate]]:
        """Return the candidates of each entry and record the call."""
        self.calls.append(list(entries))
        return [[Candidate(doc_id(name), name, 0.5) for name in self._names[entry]] for entry in entries]


class FakeChooser:
    """Name the 1-based numbers listed for each entry; ``None`` answers an invalid reply."""

    def __init__(self, model: str, picks: Mapping[str, tuple[int, ...] | None]) -> None:
        self.model = model
        self._picks = dict(picks)
        self.calls: list[str] = []

    def choose(self, entry: str, names: Sequence[str]) -> tuple[int, ...] | None:
        """Return the numbers picked for ``entry``, or nothing when it has none."""
        self.calls.append(entry)
        return self._picks.get(entry, ())


def make_ports(
    names_by_entry: Mapping[str, Sequence[str]],
    picks: Mapping[str, tuple[int, ...] | None],
    registry: Sequence[str],
) -> tuple[EvalPorts, FakeRetrieval, FakeChooser, FakeChooser]:
    """Return the ports with fakes for the retrieval and both models, and the fakes themselves."""
    retrieval = FakeRetrieval(names_by_entry)
    finder = FakeChooser(INPUTS.finder_model, picks)
    confirmer = FakeChooser(INPUTS.confirm_model, picks)
    documents = [RegistryDocument(doc_id(name), name) for name in registry]
    ports = EvalPorts(
        documents=documents,
        candidates=retrieval,
        models=LinkModels(finder=finder, confirmer=confirmer),
        inputs=INPUTS,
    )
    return ports, retrieval, finder, confirmer


def row(
    number: int,
    entry: str,
    required: Sequence[str] | None,
    *,
    acceptable: Sequence[str] = (),
    checked: bool = False,
) -> KeyRow:
    """Return one key row with its labels; ``required=None`` leaves the row unlabelled."""
    return KeyRow(
        n=number,
        entry=entry,
        offered=[],
        required=None if required is None else list(required),
        acceptable=list(acceptable),
        checked_by_owner=checked,
    )


def gate_rows(wrong: int) -> tuple[EvalPorts, list[KeyRow]]:
    """Return 400 labelled rows, 100 of them checked; each is linked correctly, and ``wrong`` also link a second name."""
    names: dict[str, list[str]] = {}
    picks: dict[str, tuple[int, ...]] = {}
    rows: list[KeyRow] = []
    registry: list[str] = []
    for number in range(400):
        entry, required, extra = f"e{number}", f"Dokument {number}", f"Zusatz {number}"
        names[entry] = [required, extra]
        picks[entry] = (1, 2) if number < wrong else (1,)
        registry += [required, extra]
        rows.append(row(number, entry, [required], checked=number < 100))
    ports, _, _, _ = make_ports(names, picks, registry)
    return ports, rows
