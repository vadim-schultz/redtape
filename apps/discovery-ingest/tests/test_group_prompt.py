"""group prompt: a versioned, closed-set label request; the answer must name one offered title, else the worker abstains."""

from __future__ import annotations

from discovery_ingest.resolution.group_prompt import GROUP_PROMPT_VERSION, build_group_request, parse_group_label

OFFERED: list[str] = ["Personalausweis", "Reisepass"]


def test_group_label_naming_an_offered_title_is_kept() -> None:
    """Valid input: a reply that names one offered title is the group's label."""
    assert parse_group_label('{"label": "Reisepass"}', OFFERED) == "Reisepass"


def test_group_label_outside_the_closed_set_abstains() -> None:
    """Invalid input: a label no offered title names, or a reply that is not the JSON object, gives no label."""
    assert parse_group_label('{"label": "Ausweisdokument"}', OFFERED) is None
    assert parse_group_label("Reisepass", OFFERED) is None
    assert parse_group_label('{"label": "none"}', OFFERED) is None


def test_group_request_is_closed_set_and_versioned() -> None:
    """The request names the prompt version, sets temperature 0 and a schema whose enum is the offered titles and none."""
    request = build_group_request(OFFERED)

    assert GROUP_PROMPT_VERSION in request.messages[0]["content"]
    assert request.temperature == 0
    schema = request.json_schema
    assert schema["required"] == ["label"] and schema["additionalProperties"] is False
    assert set(schema["properties"]["label"]["enum"]) == {*OFFERED, "none"}
