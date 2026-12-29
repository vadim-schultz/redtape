"""Shared fakes of the translation tests: canned batches and their glossary."""

from __future__ import annotations

from discovery_ingest.translation.glossary import Glossary, GlossaryEntry
from discovery_ingest.translation.units import TranslationBatch, TranslationUnit

GLOSSARY = Glossary(terms=(GlossaryEntry("Antrag", "application"),), keep=("SGB II",))


def unit(key: str, title: str, description: str = "") -> TranslationUnit:
    """One unit with a key, a title and a description."""
    return TranslationUnit(key=key, title=title, description=description)


def batch(*units: TranslationUnit, target: str = "en") -> TranslationBatch:
    """A German-to-``target`` batch of ``units`` with the test glossary."""
    return TranslationBatch(source_locale="de", target_locale=target, units=units, glossary=GLOSSARY)
