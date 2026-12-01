"""Translate a page's blocks: each non-empty text is one unit, and the engine's answers are put back into the blocks.

A block whose text the answer lacks is left out, so the page has fewer blocks than its source and the validation refuses
it as a structural mismatch.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence

from discovery_ingest.schemas import SnapshotRowBlock, SnapshotTextBlock, SnapshotWireBlock
from discovery_ingest.snapshot_translation import Block, SourcePage
from discovery_ingest.translation.errors import UnusableOutputError
from discovery_ingest.translation.glossary import Glossary
from discovery_ingest.translation.repair import Translator
from discovery_ingest.translation.units import TranslationBatch, TranslationOutcome, TranslationUnit
from discovery_ingest.worker.translate_group import SOURCE_LOCALE

Slot = tuple[int, int]
"""The place of one text: its block's index and its index within the block (a row has one text per cell)."""


def wire_blocks(blocks: Sequence[Block], untranslated: Collection[int]) -> list[SnapshotWireBlock]:
    """Return ``blocks`` in the API's shape: a row carries its cells, every other kind its text.

    A block whose index is in ``untranslated`` carries ``untranslated`` true. The others leave the flag unset, so they
    are sent as they always were and the API's default applies.
    """
    return [_wire(index, block, untranslated) for index, block in enumerate(blocks)]


def _wire(index: int, block: Block, untranslated: Collection[int]) -> SnapshotWireBlock:
    marked: dict[str, bool] = {"untranslated": True} if index in untranslated else {}
    if block.kind == "row":
        return SnapshotRowBlock(kind="row", cells=list(block.texts), **marked)
    return SnapshotTextBlock(kind=block.kind, text=block.texts[0], **marked)


def _key(slot: Slot) -> str:
    return f"{slot[0]}.{slot[1]}"


def _units(blocks: Sequence[Block]) -> tuple[TranslationUnit, ...]:
    return tuple(
        TranslationUnit(_key((index, cell)), text, "")
        for index, block in enumerate(blocks)
        for cell, text in enumerate(block.texts)
        if text
    )


PROMPT_UNITS = 25
"""The most units one prompt carries. A 116-unit page came back with no units at all."""
ANSWER_TRIES = 3
"""Prompts per chunk while the answer is unusable: the model sometimes answers with an empty list."""


def translate_page(translator: Translator, locale: str, source: SourcePage) -> TranslationOutcome:
    """Send the non-empty texts of ``source`` for ``locale`` in prompts of at most :data:`PROMPT_UNITS` units."""
    units = _units(source.blocks)
    prompts = [units[start : start + PROMPT_UNITS] for start in range(0, len(units), PROMPT_UNITS)] or [()]
    return _combine([_translate_prompt(translator, locale, prompt) for prompt in prompts])


def _translate_prompt(translator: Translator, locale: str, units: tuple[TranslationUnit, ...]) -> TranslationOutcome:
    """Ask for one prompt, retrying an unusable answer; the last try lets the error through."""
    for _ in range(ANSWER_TRIES - 1):
        try:
            return _ask(translator, locale, units)
        except UnusableOutputError:
            continue
    return _ask(translator, locale, units)


def _ask(translator: Translator, locale: str, units: tuple[TranslationUnit, ...]) -> TranslationOutcome:
    """Send one prompt of ``units`` for ``locale``; the glossary is empty."""
    return translator.translate(TranslationBatch(SOURCE_LOCALE, locale, units, Glossary()))


def _combine(outcomes: Sequence[TranslationOutcome]) -> TranslationOutcome:
    """Join the results of the prompts in order and sum their usage; the first prompt names the model and the login."""
    usage = outcomes[0].usage
    for outcome in outcomes[1:]:
        usage = usage.plus(outcome.usage)
    results = tuple(result for outcome in outcomes for result in outcome.results)
    return TranslationOutcome(results, usage, outcomes[0].model, outcomes[0].auth)


def _text(slot: Slot, text: str, found: Mapping[str, str]) -> str | None:
    return "" if not text else found.get(_key(slot))


def _rebuild(index: int, block: Block, found: Mapping[str, str]) -> Block | None:
    texts = [_text((index, cell), text, found) for cell, text in enumerate(block.texts)]
    kept = tuple(text for text in texts if text is not None)
    return Block(block.kind, kept) if len(kept) == len(texts) else None


def translated_blocks(source: SourcePage, outcome: TranslationOutcome) -> tuple[Block, ...]:
    """Return the blocks of ``source`` with each text replaced by its translation, in document order."""
    found = {unit.key: unit.title for unit in outcome.results}
    rebuilt = (_rebuild(index, block, found) for index, block in enumerate(source.blocks))
    return tuple(block for block in rebuilt if block is not None)
