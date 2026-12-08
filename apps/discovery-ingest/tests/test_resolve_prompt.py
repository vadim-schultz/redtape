"""resolve prompt: a versioned, closed-set request at temperature 0 whose only document ids are the packet's."""

from __future__ import annotations

import re

from discovery_ingest.resolution.models import ClaimedPacket
from discovery_ingest.resolution.prompt import PROMPT_VERSION, build_request

from resolve_fakes import candidate_uuid, document_id, packet

UUID_TEXT = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def test_prompt_is_closed_set_and_versioned() -> None:
    """resolve prompt · names only the packet's ids, carries the version, sets temperature 0 and a JSON schema over them."""
    request = build_request(ClaimedPacket.model_validate(packet(0, [0, 1], title="Führungszeugnis")))

    prompt = "\n".join(message["content"] for message in request.messages)
    closed_set = {str(document_id(0)), str(document_id(1))}
    assert PROMPT_VERSION in request.messages[0]["content"]
    assert set(UUID_TEXT.findall(prompt)) == closed_set
    assert str(candidate_uuid(0)) not in prompt
    assert request.temperature == 0
    schema = request.json_schema
    assert schema["required"] == ["document_id"] and schema["additionalProperties"] is False
    assert set(schema["properties"]["document_id"]["enum"]) == {*closed_set, "none"}
