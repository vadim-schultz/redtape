"""The linker's prompts: the probe's SYSTEM prompt, copied without change, and the user message of one entry (D2, step 5)."""

from __future__ import annotations

from collections.abc import Sequence

SYSTEM = (
    "You get one entry from the list of required documents of a German public service, and a numbered list of "
    "documents that public authorities issue. Choose the listed documents that the entry asks the applicant to "
    "provide. Choose a document only when the entry names it or a synonym of it. An application form, a general "
    "word, a related topic or a document of the same family is not a match. Most entries match nothing. "
    'Answer with JSON only: {"ids": [numbers]} and use {"ids": []} when nothing matches.'
)
"""The instruction of the finder and the confirmer; the linker version hashes it (N-10, probe of 2026-12-28)."""
USER_TEMPLATE = "Entry: {entry}\n\nDocuments:\n{listing}"
"""The user message: the whole entry, then one numbered line per candidate name."""


def user_message(entry: str, names: Sequence[str]) -> str:
    """Return the user message for ``entry`` and its candidate ``names``, numbered from 1."""
    listing = "\n".join(f"{position}. {name}" for position, name in enumerate(names, 1))
    return USER_TEMPLATE.format(entry=entry, listing=listing)
