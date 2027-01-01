"""Split and retrieve: each alternative of an entry brings its nearest document names (D2, step 4)."""

from __future__ import annotations

import math
import uuid
from collections.abc import Sequence

from discovery_ingest.linking.retrieval import RegistryDocument, Retriever
from discovery_ingest.linking.split import split_alternatives


class FakeEmbedder:
    """Answer each text with the vector scripted for it; a text without one fails the test."""

    def __init__(self, vectors: dict[str, list[float]]) -> None:
        self._vectors = vectors
        self.calls: list[list[str]] = []

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Return the scripted vector of each text and record the call."""
        self.calls.append(list(texts))
        return [self._vectors[text] for text in texts]


def _angle(degrees: float) -> list[float]:
    """Return the unit vector at ``degrees`` in the plane, so that cosine similarity follows the angle."""
    radians = math.radians(degrees)
    return [math.cos(radians), math.sin(radians)]


def test_each_alternative_brings_its_nearest_names() -> None:
    """Happy path: each alternative of "A oder B" brings its ten nearest names; the merge keeps each name once."""
    documents = [RegistryDocument(id=uuid.uuid4(), name=f"Dokument {index}") for index in range(14)]
    vectors = {document.name: _angle(12 * index) for index, document in enumerate(documents)}
    vectors["Personalausweis"] = _angle(2)
    vectors["Reisepass"] = _angle(155)
    embedder = FakeEmbedder(vectors)

    (candidates,) = Retriever(embedder, documents).candidates_for(["Personalausweis oder Reisepass"])

    names = [candidate.name for candidate in candidates]
    assert sorted(names) == sorted(document.name for document in documents)
    assert len(set(names)) == len(names)
    scores = [candidate.score for candidate in candidates]
    assert scores == sorted(scores, reverse=True)
    embedded = {text for call in embedder.calls for text in call}
    assert {"Personalausweis", "Reisepass"} <= embedded


def test_hyphenated_oder_is_not_split_and_an_empty_registry_stops_before_a_call() -> None:
    """Negative path: "Bundes- oder" is one part, and an empty registry answers no candidate with no embedding call."""
    entry = "Bundes- oder Landesfinanzbehörden"
    embedder = FakeEmbedder({})

    parts = split_alternatives(entry)
    (candidates,) = Retriever(embedder, []).candidates_for([entry])

    assert parts == [entry]
    assert candidates == []
    assert embedder.calls == []
