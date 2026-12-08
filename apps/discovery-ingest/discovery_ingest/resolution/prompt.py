"""The closed-set prompt: the candidate's title and the packet's documents, answered as one JSON object."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from discovery_ingest.extract.llm.client import ChatMessage
from discovery_ingest.resolution.models import ClaimedPacket

MAX_TOKENS: Final = 64
"""The output limit of one verdict: a document id and a few characters of JSON."""

SYSTEM: Final = (
    "Decide whether a candidate document name denotes the same document as one of the listed documents. "
    'Answer with one JSON object {"document_id": "<id>"}: the id of the listed document that is the same, '
    'or "none" when none is. Use only the listed ids.'
)


@dataclass(frozen=True, slots=True)
class ResolveRequest:
    """One model call: the chat messages and the output limit."""

    messages: list[ChatMessage]
    max_tokens: int

    @property
    def input_chars(self) -> int:
        """Return the characters the messages send, which the neuron reservation prices."""
        return sum(len(message["content"]) for message in self.messages)


def build_request(packet: ClaimedPacket) -> ResolveRequest:
    """Return the request that asks the model to choose among the documents of ``packet``."""
    listed = "\n".join(f"- {doc.document_id} | {doc.title_i18n.get('de', '')}" for doc in packet.documents)
    user = f"Candidate: {packet.title}\nDocuments:\n{listed}"
    return ResolveRequest(
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
        max_tokens=MAX_TOKENS,
    )
