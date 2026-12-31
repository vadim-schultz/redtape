"""Page texts: the German texts of an item page, each once, from the needs, the services and every used-for line (D4a, step 3)."""

from __future__ import annotations

from uuid import uuid4

from app.features.items.domain.page_texts import page_texts
from app.schema.items.page import ItemEvidence, ItemLine, ItemPage, ItemService


def _evidence(text: str, *, condition: str | None = None, service_title: str = "Leistung") -> ItemEvidence:
    """Return the evidence of one German text, with an optional condition, from the service ``service_title``."""
    return ItemEvidence(text=text, condition=condition, level="DE", service_title=service_title)


def _plain(title: str, evidence: ItemEvidence) -> ItemLine:
    """Return a line of a plain entry, which has no linked item."""
    return ItemLine(title=title, entry_kind="requirement", levels=["DE"], evidence=[evidence], service_count=1)


def _linked(title: str, evidence: ItemEvidence) -> ItemLine:
    """Return a line that links the registry item named ``title``."""
    return ItemLine(
        title=title, item_id=uuid4(), entry_kind="requirement", levels=["DE"], evidence=[evidence], service_count=1
    )


def test_page_texts_lists_each_german_text_once_with_every_used_for_line() -> None:
    """Happy path: the needs, the services and the used-for lines give their texts once each, in sorted order."""
    page = ItemPage(
        kind="document",
        needs=[
            _plain("Personalausweis vorlegen", _evidence("Personalausweis vorlegen", condition="Bei Geburt im Inland"))
        ],
        used_for=[],
        used_for_total=1,
        services=[ItemService(title="Leistung", level="DE")],
    )
    uses = [_linked("Nutzer 50", _evidence("Nachweis 50 vorlegen", service_title="Dienst 50"))]

    assert page_texts(page, uses) == sorted(
        {"Personalausweis vorlegen", "Bei Geburt im Inland", "Leistung", "Nachweis 50 vorlegen", "Dienst 50"}
    )


def test_page_texts_leaves_out_the_name_of_a_linked_line() -> None:
    """Negative path: a linked line shows the name of another registry item, which is that item's own unit, not a text here."""
    page = ItemPage(
        kind="document",
        needs=[_linked("Geburtsurkunde", _evidence("Geburtsurkunde vorlegen"))],
        used_for=[],
        used_for_total=0,
        services=[],
    )

    texts = page_texts(page, [])
    assert "Geburtsurkunde" not in texts
    assert "Geburtsurkunde vorlegen" in texts
