"""translate_page sends a page in prompts of at most 25 units and sums the usage of the prompts."""

from __future__ import annotations

from discovery_ingest.snapshot_translation import Block, SourcePage
from discovery_ingest.translation.units import TranslationBatch, TranslationOutcome, TranslationUnit, Usage
from discovery_ingest.worker.snapshot_translate import translate_page


class _PromptLog:
    """A translator that records the size of each prompt and translates every unit."""

    def __init__(self) -> None:
        self.sizes: list[int] = []

    def translate(self, batch: TranslationBatch) -> TranslationOutcome:
        """Return a translation of each unit of the prompt."""
        self.sizes.append(len(batch.units))
        results = tuple(TranslationUnit(unit.key, f"t-{unit.key}", "") for unit in batch.units)
        return TranslationOutcome(results, Usage("neurons", float(len(batch.units))), "fake-model")


def _page(count: int) -> SourcePage:
    """Return a page of ``count`` paragraphs, one text each."""
    blocks = tuple(Block("p", (f"Absatz {number}.",)) for number in range(count))
    return SourcePage("https://www.example.de/seite", "0" * 64, False, blocks, ())


def test_a_long_page_is_sent_in_prompts_of_at_most_25_units() -> None:
    """Happy: 60 units go out as prompts of 25, 25 and 10, and the results keep the document order."""
    translator = _PromptLog()
    outcome = translate_page(translator, "tr", _page(60))
    assert translator.sizes == [25, 25, 10]
    assert [unit.key for unit in outcome.results] == [f"{number}.0" for number in range(60)]


def test_usage_and_model_add_up_over_the_prompts() -> None:
    """Guard: the neurons of every prompt are summed, and the model is the one that answered."""
    outcome = translate_page(_PromptLog(), "tr", _page(60))
    assert outcome.usage == Usage("neurons", 60.0)
    assert outcome.model == "fake-model"
