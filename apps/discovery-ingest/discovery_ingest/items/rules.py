"""Which item kind a service key names, and the prompt that names its items (D1, step 8)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ItemKind = Literal["document", "task"]
ACTION_CODE = slice(8, 11)
"""The three digits of a service key, at positions 8 to 11, that name its action."""

DOCUMENT_SYSTEM = (
    "You get German titles of public-administration services. Each service issues a document or permit, or not. "
    "For each, give the short official German name of the paper the applicant receives (for example "
    "'Personalausweis', 'Baugenehmigung', 'Gaststättenerlaubnis'). No verbs such as beantragen. "
    'Use null when the service gives no document. Answer with JSON only: {"<number>": "<name or null>", ...}'
)
TASK_SYSTEM = (
    "You get German titles of public-administration services. Each service asks the applicant to do a task, or not. "
    "For each, give a short German task name: the object, then the infinitive, such as 'Wohnsitz anmelden' or "
    "'Geburt melden'. Use null when the service asks for no task. Answer with JSON only: "
    '{"<number>": "<task name or null>", ...}'
)


@dataclass(frozen=True, slots=True)
class KindSpec:
    """The action codes that name one kind, and the system prompt that asks for its names."""

    kind: ItemKind
    codes: frozenset[str]
    system: str


KIND_SPECS: tuple[KindSpec, ...] = (
    KindSpec("document", frozenset({"001", "005", "006", "007", "012", "016"}), DOCUMENT_SYSTEM),
    KindSpec("task", frozenset({"014", "104", "070", "071", "169", "261"}), TASK_SYSTEM),
)
"""Document keys come first, so the run names them first; a code in neither table names no item."""


def item_kind(key: str) -> ItemKind | None:
    """Return the kind that the action code of ``key`` names, or ``None`` when no table lists the code."""
    code = key[ACTION_CODE]
    return next((spec.kind for spec in KIND_SPECS if code in spec.codes), None)
