"""The ``items describe`` run: each due item is described from its excerpts, guarded, and posted (D3a, step 4)."""

from __future__ import annotations

from uuid import UUID

import pytest
from discovery_ingest.extract.llm.errors import LlmQuotaExceeded, LlmRequestError
from discovery_ingest.items.describe import Describer, DescribeStopped
from discovery_ingest.items.models import (
    DescriptionDueRead,
    DescriptionPut,
    DescriptionPutResponse,
    DescriptionsDuePage,
)

MODEL_NAME = "@cf/openai/gpt-oss-120b"
EXCERPT = "Der Personalausweis ist ein Ausweis und wird für Identität und Wohnsitz benötigt."
GOOD = '{"description": "Der Personalausweis ist ein Ausweis und wird für Identität und Wohnsitz benötigt."}'
INVENTED = '{"description": "Der Personalausweis kostet 37 Euro und wird für Identität und Wohnsitz benötigt."}'
FIRST = UUID("00000000-0000-0000-0000-000000000001")
SECOND = UUID("00000000-0000-0000-0000-000000000002")
THIRD = UUID("00000000-0000-0000-0000-000000000003")


def _due(document_id: UUID) -> DescriptionDueRead:
    """Return one due item whose excerpt is :data:`EXCERPT`."""
    return DescriptionDueRead(document_id=document_id, name="Personalausweis", input_hash="a" * 64, excerpts=[EXCERPT])


class FakeItemsAPI:
    """Serve the given pages in order and record each cursor and each ``PUT``."""

    def __init__(self, pages: list[DescriptionsDuePage]) -> None:
        """Keep the pages still to serve, and start with no record."""
        self._pages = list(pages)
        self.cursors: list[str | None] = []
        self.puts: list[tuple[UUID, DescriptionPut]] = []

    def due_descriptions(self, *, cursor: str | None, limit: int) -> DescriptionsDuePage:
        """Return the next page and record the cursor that asked for it."""
        self.cursors.append(cursor)
        return self._pages.pop(0)

    def put_description(self, document_id: UUID, body: DescriptionPut) -> DescriptionPutResponse:
        """Record the ``PUT`` and answer that the text was stored."""
        self.puts.append((document_id, body))
        return DescriptionPutResponse(status="stored")


class ScriptedModel:
    """Answer each call with the next scripted reply, or raise the scripted error."""

    def __init__(self, replies: list[str | Exception]) -> None:
        """Keep the replies still to give."""
        self._replies = list(replies)

    def answer(self, system: str, user: str) -> str:
        """Return the next reply, or raise it when it is an error."""
        reply = self._replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def test_describe_posts_a_guarded_description_for_each_due_item() -> None:
    """Every due item of every page is described and posted, and the run follows the cursor to the last page."""
    api = FakeItemsAPI(
        [
            DescriptionsDuePage(items=[_due(FIRST), _due(SECOND)], next_cursor=str(SECOND)),
            DescriptionsDuePage(items=[_due(THIRD)], next_cursor=None),
        ]
    )
    model = ScriptedModel([GOOD, GOOD, GOOD])

    report = Describer(api, model, model_name=MODEL_NAME).run()

    assert api.cursors == [None, str(SECOND)]
    assert [document_id for document_id, _ in api.puts] == [FIRST, SECOND, THIRD]
    assert all(body.model == MODEL_NAME for _, body in api.puts)
    assert (
        api.puts[0][1].description
        == "Der Personalausweis ist ein Ausweis und wird für Identität und Wohnsitz benötigt."
    )
    assert report.items_seen == 3
    assert report.stored == 3


def test_describe_posts_nothing_when_the_guard_rejects_the_reply() -> None:
    """A reply with a number that the excerpts do not state is rejected, and the next item still runs."""
    api = FakeItemsAPI([DescriptionsDuePage(items=[_due(FIRST), _due(SECOND)], next_cursor=None)])
    model = ScriptedModel([INVENTED, GOOD])

    report = Describer(api, model, model_name=MODEL_NAME).run()

    assert [document_id for document_id, _ in api.puts] == [SECOND]
    assert report.items_seen == 2
    assert report.rejected == 1
    assert report.stored == 1


def test_describe_stops_on_a_quota_error_before_it_posts() -> None:
    """A quota error stops the run with the report so far, and no description of the stopped item is posted."""
    api = FakeItemsAPI([DescriptionsDuePage(items=[_due(FIRST)], next_cursor=None)])
    model = ScriptedModel([LlmQuotaExceeded("quota used up")])

    with pytest.raises(DescribeStopped, match="quota used up"):
        Describer(api, model, model_name=MODEL_NAME).run()
    assert api.puts == []


def test_a_model_error_fails_one_item_only() -> None:
    """A failed call counts as one failed item, and the next item is still described and posted."""
    api = FakeItemsAPI([DescriptionsDuePage(items=[_due(FIRST), _due(SECOND)], next_cursor=None)])
    model = ScriptedModel([LlmRequestError("server error", retryable=False), GOOD])

    report = Describer(api, model, model_name=MODEL_NAME).run()

    assert [document_id for document_id, _ in api.puts] == [SECOND]
    assert report.failed == 1
    assert report.stored == 1


def test_describe_stops_when_the_cursor_does_not_advance() -> None:
    """A page that answers the cursor it was asked for stops the run, so the pages cannot loop forever."""
    api = FakeItemsAPI(
        [
            DescriptionsDuePage(items=[_due(FIRST)], next_cursor=str(FIRST)),
            DescriptionsDuePage(items=[_due(FIRST)], next_cursor=str(FIRST)),
        ]
    )
    model = ScriptedModel([GOOD, GOOD])

    with pytest.raises(DescribeStopped, match="cursor"):
        Describer(api, model, model_name=MODEL_NAME).run()

    assert api.cursors == [None, str(FIRST)]
