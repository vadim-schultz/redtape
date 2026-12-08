"""The closed-set prompt: the candidate's title and the packet's documents, answered as one JSON object at temperature 0."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from discovery_ingest.extract.llm.client import ChatMessage
from discovery_ingest.json_types import JsonSchema, JsonValue
from discovery_ingest.resolution.models import ClaimedPacket
from discovery_ingest.resolution.verdict import NONE_REPLY

PROMPT_VERSION: Final = "resolve-v1"
"""The wording version; a change to the prompt changes it, so a stored verdict names the prompt that produced it."""
MAX_TOKENS: Final = 64
"""The output limit of one verdict: a document id and a few characters of JSON."""
TEMPERATURE: Final = 0.0
"""The sampling temperature of every verdict call; the answer must not vary between runs of the same packet."""

SYSTEM: Final = (
    f"Prompt {PROMPT_VERSION}. Decide whether a candidate document name denotes the same document as one of the "
    'listed documents. Answer with one JSON object {"document_id": "<id>"}: the id of the listed document that is '
    'the same, or "none" when none is. Use only the listed ids.'
)


@dataclass(frozen=True, slots=True)
class ResolveRequest:
    """One model call: the chat messages, the JSON schema of the answer, the temperature and the output limit."""

    messages: list[ChatMessage]
    json_schema: JsonSchema
    temperature: float
    max_tokens: int

    @property
    def input_chars(self) -> int:
        """Return the characters the messages send, which the neuron reservation prices."""
        return sum(len(message["content"]) for message in self.messages)


def build_request(packet: ClaimedPacket) -> ResolveRequest:
    """Return the request that asks the model to choose among the documents of ``packet``, and only among them."""
    listed = "\n".join(f"- {doc.document_id} | {doc.title_i18n.get('de', '')}" for doc in packet.documents)
    user = f"Candidate: {packet.title}\nDocuments:\n{listed}"
    ids = [str(doc.document_id) for doc in packet.documents]
    return ResolveRequest(
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
        json_schema=_reply_schema([*ids, NONE_REPLY]),
        temperature=TEMPERATURE,
        max_tokens=MAX_TOKENS,
    )


def _reply_schema(choices: list[str]) -> JsonSchema:
    """Return the JSON schema that admits exactly one object whose ``document_id`` is one of ``choices``."""
    allowed: list[JsonValue] = [*choices]
    return {
        "type": "object",
        "properties": {"document_id": {"type": "string", "enum": allowed}},
        "required": ["document_id"],
        "additionalProperties": False,
    }
