"""Wire shapes of the item refresh: one page of registry items in, the counts of its changes out (D4a)."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

MAX_REFRESH_PAGE = 50
"""The registry items one refresh request covers at most."""


class RefreshRequest(BaseModel):
    """One page of the refresh: the last item id of the previous page, and the page size."""

    cursor: UUID | None = None
    limit: int = Field(default=MAX_REFRESH_PAGE, ge=1, le=MAX_REFRESH_PAGE)


class RefreshResponse(BaseModel):
    """The counts of what the refresh changed, and the cursor of the next page."""

    categories: int = Field(ge=0)
    translation_tasks: int = Field(ge=0)
    search_texts: int = Field(ge=0)
    next_cursor: UUID | None = None
