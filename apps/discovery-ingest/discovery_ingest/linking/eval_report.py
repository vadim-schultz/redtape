"""The gate report of ``items eval``: the figures, the versions that made them, and every mistake (D2, step 8)."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel


class Mistake(BaseModel):
    """One row that counts against the gate: its text, its labels, and what the pipeline linked."""

    n: int
    entry: str
    required: list[str]
    acceptable: list[str]
    linked: list[str]
    invalid: bool


class EvalReport(BaseModel):
    """The figures of one eval run, the models and key that made them, and the verdict of the gate."""

    linker_version: str
    finder_model: str
    confirm_model: str
    embedding_model: str
    key_sha256: str
    entries: int
    checked_by_owner: int
    wrong_links: int
    required_links: int
    found_links: int
    invalid_replies: int
    mistakes: list[Mistake]
    passed: bool


def write_report(path: Path, report: EvalReport) -> None:
    """Write ``report`` as JSON to ``path``, creating its folder first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{report.model_dump_json(indent=2)}\n", encoding="utf-8")
