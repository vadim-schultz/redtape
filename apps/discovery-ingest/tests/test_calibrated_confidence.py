"""Calibrated per-code confidence: the vote parse, the calibrated value and the threshold of a page's codes (K4)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from discovery_ingest.extract.llm.calibration import (
    UncalibratedExtractorError,
    calibrated_precision,
    load_calibration,
    shipped_calibration,
)
from discovery_ingest.extract.llm.calibration_table import CalibrationTable, choose_threshold
from discovery_ingest.extract.llm.ground import ground
from discovery_ingest.extract.llm.prompt import PROMPT_VERSION
from discovery_ingest.extract.llm.schema import PageExtraction, build_json_schema
from pydantic import ValidationError

from llm_fakes import page, taxonomy

TOP_FAKE = "home-and-housing"

TEXT = (
    "Bitte bringen Sie Ihren Personalausweis und die Meldebescheinigung zum Termin mit. "
    "Die Anmeldung erfolgt online oder im Bürgerbüro."
)
CODE = "home-and-housing"
LEAF = "taxes-and-duties"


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


# Loop 1: the calibrated value, and the version that has no table.


def test_calibrated_confidence_equals_the_table_value() -> None:
    """Loop 1 happy · a raw confidence maps to the measured precision of its bin, at the top and the leaf level."""
    table = load_calibration(PROMPT_VERSION)
    for code, level in ((CODE, table.levels.top), (LEAF, table.levels.leaf)):
        for measured in level.bins:
            raw = (measured.lower + measured.upper) / 2
            assert calibrated_precision(code, raw) == pytest.approx(measured.precision)


def test_uncalibrated_extractor_version_is_rejected() -> None:
    """Loop 1 negative · an extractor version with no calibration table fails at load, naming the version."""
    with pytest.raises(UncalibratedExtractorError, match="no calibration table for extractor version ext-6"):
        load_calibration("ext-6")


# Loop 2: a code is kept at or above the shipped threshold, and a code below it is counted as lost.

FAKE_LEAF = "moving-house"


def test_a_leaf_code_at_the_threshold_is_kept_by_grounding() -> None:
    """Loop 2 happy partner · a leaf code at the shipped leaf threshold stays on the procedure page."""
    threshold = shipped_calibration().levels.leaf.threshold
    assert threshold is not None
    grounded = ground(_extraction([{"code": FAKE_LEAF, "confidence": threshold}]), page(TEXT), taxonomy())
    assert grounded.page_category_codes == (FAKE_LEAF,)


def test_a_top_level_code_at_the_top_threshold_is_kept_by_grounding() -> None:
    """Loop 4 happy · a top-level code at the shipped top threshold stays on the procedure page."""
    threshold = shipped_calibration().levels.top.threshold
    assert threshold is not None
    grounded = ground(_extraction([{"code": TOP_FAKE, "confidence": threshold}]), page(TEXT), taxonomy())
    assert grounded.page_category_codes == (TOP_FAKE,)


def test_a_top_level_code_below_the_top_threshold_is_not_kept_by_grounding() -> None:
    """Loop 4 negative · a top-level code below the top threshold is not kept and counts as below_threshold."""
    threshold = shipped_calibration().levels.top.threshold
    assert threshold is not None
    grounded = ground(_extraction([{"code": TOP_FAKE, "confidence": threshold - 0.1}]), page(TEXT), taxonomy())
    assert grounded.page_category_codes == ()
    assert grounded.diagnostics.below_threshold == 1


# Loop 3: the shipped table must be consistent, so a threshold that drifts from its bins fails at load.


def test_a_consistent_table_is_accepted_at_load() -> None:
    """Loop 3 happy · the shipped table, as a plain mapping, validates with its threshold and monotone precision."""
    payload = shipped_calibration().model_dump(mode="json")
    assert CalibrationTable.model_validate(payload).extractor_version == PROMPT_VERSION


def test_a_precision_that_falls_as_confidence_rises_is_rejected() -> None:
    """Loop 3 negative · a table whose precision falls as the confidence rises fails at load."""
    payload = shipped_calibration().model_dump(mode="json")
    bins = payload["levels"]["leaf"]["bins"]
    bins[8]["precision"], bins[9]["precision"] = 0.95, 0.5
    with pytest.raises(ValidationError, match="falls as the confidence rises"):
        CalibrationTable.model_validate(payload)


def test_a_threshold_that_is_not_the_pass_through_choice_is_rejected() -> None:
    """Loop 4 negative · a threshold other than the candidate whose pass-through is closest to the target fails at load."""
    payload = shipped_calibration().model_dump(mode="json")
    payload["levels"]["leaf"]["threshold"] = 0.9
    with pytest.raises(ValidationError, match="not the candidate whose pass-through is closest to the target"):
        CalibrationTable.model_validate(payload)


# Loop 4: the threshold of each level is the candidate whose page pass-through is closest to the target (0.80).


def test_the_chosen_threshold_has_the_pass_through_closest_to_the_target() -> None:
    """Loop 4 happy · of the candidates, the threshold whose pass-through is closest to the target is chosen."""
    assert choose_threshold({0.0: 0.30, 0.3: 0.55, 0.5: 0.79, 0.7: 0.85}, 0.8) == 0.5


def test_a_tie_on_the_target_goes_to_the_higher_threshold() -> None:
    """Loop 4 negative · two candidates equally close to the target: the higher threshold is chosen."""
    assert choose_threshold({0.2: 0.25, 0.4: 0.75}, 0.5) == 0.4


def test_the_shipped_table_is_rebuilt_from_the_committed_votes_and_labels() -> None:
    """Loop 4 happy · the shipped levels are what the builder gives on the committed votes and the current labels."""
    from discovery_ingest.extract.llm.calibrate import build_calibration

    root = Path(__file__).resolve().parents[3]
    rebuilt = build_calibration(
        root / "apps/discovery-ingest/calibration/census-votes-ext-7.json",
        root / ".plans/document-view/probes/category-gold-v1.json",
        root / "apps/api/app/shared/taxonomy/category_contract_v1.json",
    )
    assert rebuilt["levels"] == shipped_calibration().model_dump(mode="json")["levels"]
