"""Decide the language of the response of a document card, from the texts that the response shows (L2f)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from pydantic import JsonValue

from app.features.documents.domain.card import members_complete, response_locale, text_in
from app.features.documents.services.document_page import DocumentPage
from app.features.documents.services.static_text import StaticTextReader
from app.models.document import Document
from app.models.resolution import DocumentOrigin
from app.schema.candidate import CandidateCard
from app.shared.locale import DEFAULT_LOCALE


def language_of(
    document: Document, page: DocumentPage, members: Sequence[CandidateCard], texts: StaticTextReader
) -> str:
    """Return the language of the response of ``document``, decided once from its own texts, its companions and its members.

    A memberless document decides on its own description too, because its card shows that text, unless it is a registry
    item without a German description: its card shows the name alone. A document with members shows its representative's
    text, so only its own title counts. The list and the detail call this one decision (L2f).
    """
    code = page.locale.code
    own: list[str | None] = [text_in(document.title_i18n, code)]
    if not members and _card_shows_description(document, texts):
        own.append(text_in(texts.description_of(document), code))
    return response_locale(
        code,
        texts=[*own, *_companions_of(document, page, code)],
        members_are_complete=members_complete([card.id for card in members], page.translations.get(document.id, ())),
    )


def _card_shows_description(document: Document, texts: StaticTextReader) -> bool:
    """Return whether the card of ``document`` shows its description: a registry item only when it has a German one."""
    return document.origin is not DocumentOrigin.REGISTRY or DEFAULT_LOCALE in texts.description_of(document)


def _companions_of(document: Document, page: DocumentPage, code: str) -> list[str | None]:
    """Return the texts in ``code`` that the response of ``document`` shows beside its own text: the group label and each note."""
    group = page.group_of(document)
    labels: list[Mapping[str, JsonValue]] = [] if group is None else [group.label_i18n]
    labels.extend(page.notes.get(document.id, ()))
    return [text_in(values, code) for values in labels]
