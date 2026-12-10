"""Page-level categories: a procedure page keeps its codes even when no document is grounded from it."""

from __future__ import annotations

from typing import Any

import pytest
from discovery_ingest.extract.llm.ground import ground
from discovery_ingest.extract.llm.schema import PageExtraction

from llm_fakes import page, taxonomy

TEXT = (
    "Bitte bringen Sie Ihren Personalausweis und die Meldebescheinigung zum Termin mit. "
    "Die Anmeldung erfolgt online oder im Bürgerbüro."
)
CODES = ["home-and-housing", "moving-house"]
DOCUMENT: dict[str, Any] = {"name": "Personalausweis", "role": "required", "quote": "Personalausweis"}


def _extraction(page_kind: str, documents: list[dict[str, Any]] | None = None) -> PageExtraction:
    payload = {
        "page_kind": page_kind,
        "category_codes": CODES,
        "documents": documents or [],
        "dependencies": [],
    }
    return PageExtraction.model_validate(payload)


def test_page_without_documents_keeps_its_categories() -> None:
    """Loop 1 happy · a service page with codes and no surviving document keeps the codes for its procedure."""
    grounded = ground(_extraction("service"), page(TEXT), taxonomy())

    assert grounded.documents == ()
    assert grounded.page_category_codes == ("home-and-housing", "moving-house")
    assert grounded.category_codes == ()


@pytest.mark.parametrize(
    ("kind", "documents"),
    [("list", []), ("list", [DOCUMENT]), ("login_or_error", [DOCUMENT]), ("other", [DOCUMENT])],
)
def test_non_procedure_page_kind_carries_no_codes(kind: str, documents: list[dict[str, Any]]) -> None:
    """Loop 1 negative · a list, a login or an other page keeps no codes, with or without a grounded document."""
    grounded = ground(_extraction(kind, documents), page(TEXT), taxonomy())

    assert (grounded.page_category_codes, grounded.category_codes) == ((), ())
