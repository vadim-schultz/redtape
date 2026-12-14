"""K5: candidate model selection on the gold pages, and the reasoning answer read from message.content."""

from __future__ import annotations

from discovery_ingest.extract.llm.model_choice import GoldResult, ModelComparison, select_model

CURRENT = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
CANDIDATE_GPT = "@cf/openai/gpt-oss-20b"
CANDIDATE_GEMMA = "@cf/google/gemma-4-26b-a4b-it"


def _gold(model: str, grounded: float, tags: float) -> GoldResult:
    """Return a gold result with the two gated numbers set and the reported ones fixed."""
    return GoldResult(
        model=model,
        grounded_rate=grounded,
        category_tag_agreement=tags,
        document_precision=0.64,
        document_recall=0.30,
    )


BASELINE = _gold(CURRENT, grounded=0.85, tags=0.51)


def test_selected_model_meets_the_category_gate_on_gold() -> None:
    """select_model · returns the candidate whose grounded rate and tag agreement do not drop below the current model."""
    passing = _gold(CANDIDATE_GPT, grounded=0.90, tags=0.60)
    failing = _gold(CANDIDATE_GEMMA, grounded=0.80, tags=0.70)

    assert select_model(ModelComparison(BASELINE, (failing, passing))) == passing


def test_model_below_gate_is_not_selected() -> None:
    """select_model · returns None and leaves the comparison unchanged when no candidate meets the gate."""
    grounding_drop = _gold(CANDIDATE_GEMMA, grounded=0.80, tags=0.70)
    tag_drop = _gold(CANDIDATE_GPT, grounded=0.99, tags=0.50)
    comparison = ModelComparison(BASELINE, (grounding_drop, tag_drop))

    assert select_model(comparison) is None
    assert comparison == ModelComparison(BASELINE, (grounding_drop, tag_drop))
