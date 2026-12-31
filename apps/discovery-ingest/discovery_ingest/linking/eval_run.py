"""Run the gate: check the key, decide each entry with the pipeline, and count the figures (D2, step 8)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from discovery_ingest.linking.decide import LinkModels, decide_entry
from discovery_ingest.linking.eval_report import EvalReport, Mistake
from discovery_ingest.linking.gate import GateFigures, gate_passed
from discovery_ingest.linking.key_check import check_key
from discovery_ingest.linking.key_file import KeyRow
from discovery_ingest.linking.key_score import RowScore, score_row
from discovery_ingest.linking.ports import CandidateSource
from discovery_ingest.linking.retrieval import RegistryDocument
from discovery_ingest.linking.version import LinkerInputs, linker_version


@dataclass(frozen=True, slots=True)
class EvalPorts:
    """What one eval run uses: the registry documents, the candidate source, the two models and the linker inputs."""

    documents: Sequence[RegistryDocument]
    candidates: CandidateSource
    models: LinkModels
    inputs: LinkerInputs


@dataclass(frozen=True, slots=True)
class _Scored:
    """The key rows with the score of each one, in the same order."""

    rows: Sequence[KeyRow]
    scores: Sequence[RowScore]


def run_eval(rows: Sequence[KeyRow], ports: EvalPorts, *, key_sha256: str) -> EvalReport:
    """Return the report of ``rows``; a key that the check refuses raises :class:`KeyRefused` before any model call."""
    check_key(rows, {document.name for document in ports.documents})
    return _report(_score(rows, ports), ports, key_sha256)


def _score(rows: Sequence[KeyRow], ports: EvalPorts) -> _Scored:
    """Decide every entry with the pipeline, and score each row against its verdict."""
    candidate_lists = ports.candidates.candidates_for([row.entry for row in rows])
    scores = [
        score_row(row, decide_entry(row.entry, candidates, ports.models))
        for row, candidates in zip(rows, candidate_lists, strict=True)
    ]
    return _Scored(rows, scores)


def _report(scored: _Scored, ports: EvalPorts, key_sha256: str) -> EvalReport:
    """Return the report of the scored rows, with the versions that made them."""
    figures = _figures(scored)
    return EvalReport(
        linker_version=linker_version(ports.inputs),
        finder_model=ports.inputs.finder_model,
        confirm_model=ports.inputs.confirm_model,
        embedding_model=ports.inputs.embedding_model,
        key_sha256=key_sha256,
        entries=figures.entries,
        checked_by_owner=figures.checked_by_owner,
        wrong_links=figures.wrong_links,
        required_links=figures.required_links,
        found_links=figures.found_links,
        invalid_replies=sum(score.invalid for score in scored.scores),
        mistakes=_mistakes(scored),
        passed=gate_passed(figures),
    )


def _figures(scored: _Scored) -> GateFigures:
    """Return the counts that the gate reads, summed over the rows."""
    return GateFigures(
        entries=len(scored.rows),
        checked_by_owner=sum(row.checked_by_owner for row in scored.rows),
        wrong_links=sum(score.wrong for score in scored.scores),
        required_links=sum(score.required for score in scored.scores),
        found_links=sum(score.found for score in scored.scores),
    )


def _mistakes(scored: _Scored) -> list[Mistake]:
    """Return one mistake per row that adds a wrong link, misses a required one, or gets no usable reply."""
    return [
        _mistake(row, score)
        for row, score in zip(scored.rows, scored.scores, strict=True)
        if score.wrong or score.found < score.required or score.invalid
    ]


def _mistake(row: KeyRow, score: RowScore) -> Mistake:
    """Return the mistake of one row: its labels and the names the pipeline linked."""
    return Mistake(
        n=row.n,
        entry=row.entry,
        required=list(row.required or []),
        acceptable=list(row.acceptable),
        linked=list(score.linked),
        invalid=score.invalid,
    )
