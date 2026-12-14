"""Calibrated per-code confidence: the vote parse, the calibrated value and the threshold of a page's codes (K4)."""

from __future__ import annotations

from typing import Any

import pytest
from discovery_ingest.extract.llm.schema import PageExtraction, build_json_schema
from pydantic import ValidationError

from llm_fakes import taxonomy

TEXT = (
    "Bitte bringen Sie Ihren Personalausweis und die Meldebescheinigung zum Termin mit. "
    "Die Anmeldung erfolgt online oder im Bürgerbüro."
)
CODE = "home-and-housing"


def _extraction(votes: list[dict[str, Any]]) -> PageExtraction:
    return PageExtraction.model_validate(
        {"page_kind": "service", "category_codes": votes, "documents": [], "dependencies": []}
    )


# Loop 0: the model answers each code with its confidence.


def test_a_category_vote_keeps_its_code_and_confidence() -> None:
    """Loop 0 happy · the answer parses into each code with the confidence the model gave it."""
    parsed = _extraction([{"code": CODE, "confidence": 0.92}])
    assert parsed.category_codes[0].code == CODE
    assert parsed.category_codes[0].confidence == pytest.approx(0.92)


@pytest.mark.parametrize(
    "vote",
    [{"code": CODE}, {"code": CODE, "confidence": 1.5}, {"code": CODE, "confidence": -0.1}],
)
def test_a_category_vote_without_a_confidence_in_zero_to_one_is_rejected(vote: dict[str, Any]) -> None:
    """Loop 0 negative · a vote with no confidence, or one outside 0 to 1, fails at the confidence field."""
    with pytest.raises(ValidationError, match=r"category_codes\.0\.confidence"):
        _extraction([vote])


def test_the_schema_offers_the_vocabulary_as_the_code_of_each_vote() -> None:
    """Loop 0 happy · the code of each vote is an enum of the vocabulary; the confidence is a number."""
    vote = build_json_schema(taxonomy())["$defs"]["CategoryVote"]
    assert vote["properties"]["code"]["enum"] == list(taxonomy().category_codes)
    assert vote["properties"]["confidence"]["type"] == "number"
