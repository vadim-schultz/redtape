"""The flow topology has no extract_page stage: it is dead, and no drain runs it (discovery stabilisation C1)."""

from app.features.discovery.flow.domain.topology import EDGES, STAGES


def test_flow_topology_omits_extract_page() -> None:
    """topology · the stage list holds the seven live stages, in order, and no extract_page."""
    assert [stage.id for stage in STAGES] == [
        "seed",
        "render",
        "llm",
        "capture",
        "embed",
        "card_translation",
        "page_translation",
    ]


def test_flow_topology_has_no_edge_to_extract_page() -> None:
    """topology · no edge names extract_page as its source or its target."""
    assert all("extract_page" not in (edge.source, edge.target) for edge in EDGES)
