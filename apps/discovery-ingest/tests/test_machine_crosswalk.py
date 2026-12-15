"""Machine crosswalk · parsed from the served vocabulary, fetched once through the client, refused when unusable."""

from __future__ import annotations

import copy
from collections.abc import Callable

import httpx
import pytest
from discovery_ingest.client.candidates_api import CandidatesAPI
from discovery_ingest.client.http_client import MachineHttpClient
from discovery_ingest.extract.llm.taxonomy import Taxonomy
from discovery_ingest.json_types import JsonObject
from discovery_ingest.pvog.category_mapping import CrosswalkError, LeafEntry, MachineCrosswalk
from discovery_ingest.pvog.crosswalk_check import parse_crosswalk
from discovery_ingest.pvog.models import PvogSourcePath
from pydantic import SecretStr, ValidationError

from crosswalk_fakes import CROSSWALK, VOCABULARY

API_BASE = "https://redtape.test"
RETIREMENT_PATH = PvogSourcePath(
    root_code="1",
    root_label="Lebenslagen für Bürgerinnen und Bürger",
    parent_code="118",
    parent_label="Altersvorsorge und Ruhestand",
    leaf_code="1180100",
    leaf_label="Altersvorsorge",
    source_version="v7",
)
IDENTITY_LEAF = "1070100"


def _identity_crosswalk() -> MachineCrosswalk:
    """Return a crosswalk whose identity leaf maps under source parent 107, with a taxes category under 106."""
    return MachineCrosswalk(
        artifact_version="category-contract-v1",
        pvog_source_version="v7",
        source_parents={"identity-documents": ("107",), "taxes-and-finance": ("106",)},
        leaves={IDENTITY_LEAF: LeafEntry(("identity-documents",), 0.9, "mapped", "Ausweisdokumente")},
    )


def _changed(change: Callable[[JsonObject], None]) -> JsonObject:
    """Return a copy of the served vocabulary after ``change`` has edited it."""
    body = copy.deepcopy(VOCABULARY)
    change(body)
    return body


def _leaf(body: JsonObject, leaf_code: str) -> JsonObject:
    """Return the served PVOG leaf mapping of ``leaf_code`` in ``body``."""
    crosswalk = body["crosswalk"]
    assert isinstance(crosswalk, dict)
    leaves = crosswalk["pvog_leaf_mappings"]
    assert isinstance(leaves, list)
    return next(item for item in leaves if isinstance(item, dict) and item["leaf_code"] == leaf_code)


def _taxonomy_client(handler: httpx.MockTransport) -> CandidatesAPI:
    return CandidatesAPI(MachineHttpClient(API_BASE, SecretStr("test-machine-key"), transport=handler))


def test_parsed_crosswalk_maps_a_complete_pvog_path_to_its_categories_and_versions() -> None:
    """machine crosswalk · a complete PVOG path maps to the served category with the served versions."""
    evidence = CROSSWALK.evidence_for_path(RETIREMENT_PATH)

    assert evidence is not None
    assert evidence.category_codes == ("retirement",)
    assert evidence.confidence == 0.95
    assert evidence.mapping_version == "category-contract-v1"
    assert CROSSWALK.pvog_source_version == "v7"


def test_parsed_crosswalk_refuses_a_leaf_that_names_an_unserved_category() -> None:
    """machine crosswalk · a leaf whose target is not in the served vocabulary is refused, naming the target."""
    body = _changed(lambda data: _leaf(data, "1180100").update(category_codes=["not-served"]))

    with pytest.raises(CrosswalkError, match="not-served"):
        parse_crosswalk(body)


def test_parsed_crosswalk_refuses_a_vocabulary_without_its_crosswalk() -> None:
    """machine crosswalk · a vocabulary that omits the crosswalk is malformed and refused."""
    body: JsonObject = {"categories": VOCABULARY["categories"]}

    with pytest.raises(CrosswalkError, match="malformed"):
        parse_crosswalk(body)


def test_client_fetches_the_crosswalk_from_the_machine_taxonomy_route() -> None:
    """candidates client · one GET of the machine taxonomy yields the validated crosswalk."""
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(request.url.path)
        return httpx.Response(200, json=VOCABULARY)

    crosswalk = _taxonomy_client(httpx.MockTransport(handler)).crosswalk()

    assert requested == ["/api/v1/discovery/machine/taxonomy"]
    assert crosswalk.artifact_version == CROSSWALK.artifact_version


def test_client_refuses_an_unreachable_taxonomy_with_a_crosswalk_error() -> None:
    """candidates client · a transport failure is a crosswalk error, not a partial result."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(CrosswalkError, match="unavailable"):
        _taxonomy_client(httpx.MockTransport(handler)).crosswalk()


def test_client_refuses_a_failed_taxonomy_status_with_a_crosswalk_error() -> None:
    """candidates client · an error status from the taxonomy route is a crosswalk error."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    with pytest.raises(CrosswalkError, match="unavailable"):
        _taxonomy_client(httpx.MockTransport(handler)).crosswalk()


def test_legacy_vocabulary_without_categories_is_refused_not_translated() -> None:
    """legacy vocabulary · a taxonomy that names only the retired domains is refused; nothing is translated."""
    legacy = {"domains": [{"code": "housing", "name_i18n": {"de": "Wohnen"}, "description_i18n": {}}]}

    with pytest.raises(ValidationError, match="categories"):
        Taxonomy.model_validate(legacy)


def test_served_crosswalk_without_a_legacy_section_parses_and_maps_leaves() -> None:
    """machine crosswalk · the served crosswalk needs only the PVOG leaves; the retired legacy section is not read."""
    body = copy.deepcopy(VOCABULARY)
    crosswalk = body["crosswalk"]
    assert isinstance(crosswalk, dict)
    crosswalk.pop("legacy_crosswalk", None)

    evidence = parse_crosswalk(body).evidence_for_path(RETIREMENT_PATH)

    assert evidence is not None
    assert evidence.category_codes == ("retirement",)


# Loop 2: the harvest gate compares the first three digits of a seven-digit stored parent, as the API gate does.


def test_seven_digit_parent_maps_by_its_contract_prefix() -> None:
    """machine crosswalk · a seven-digit parent maps its leaf when its first three digits are a source parent of the category."""
    path = PvogSourcePath(root_code="1", parent_code="1070000", leaf_code=IDENTITY_LEAF)

    evidence = _identity_crosswalk().evidence_for_path(path)

    assert evidence is not None
    assert evidence.category_codes == ("identity-documents",)


def test_prefix_of_another_category_does_not_map_the_leaf() -> None:
    """machine crosswalk · a seven-digit parent whose prefix is another category's source parent maps no evidence."""
    crosswalk = _identity_crosswalk()
    own_prefix = PvogSourcePath(root_code="1", parent_code="1070000", leaf_code=IDENTITY_LEAF)
    assert crosswalk.evidence_for_path(own_prefix) is not None

    other_prefix = PvogSourcePath(root_code="1", parent_code="1060000", leaf_code=IDENTITY_LEAF)

    assert crosswalk.evidence_for_path(other_prefix) is None
