"""Fragments: the pure classifier that tells a document name from a sentence fragment."""

from __future__ import annotations


def is_document_name(title: str) -> bool:
    """Return whether ``title`` names a document type, so that it may resolve to a document."""
    raise NotImplementedError
