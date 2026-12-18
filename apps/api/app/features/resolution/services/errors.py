"""Errors of the resolver: rejected candidates, refused merges and runs of another algorithm version."""

from __future__ import annotations


class CandidateRejected(ValueError):
    """A candidate that the resolver cannot name, such as a title with no usable text."""


class MergeRefused(ValueError):
    """A merge that would name a tombstoned document, a document that is gone, or the same document twice."""


class RunVersionMismatch(ValueError):
    """A resolution run created under another algorithm version than the resolver applies."""


class ResolutionBlobMissingError(Exception):
    """A decision whose evidence blob is absent from the store, or does not match what was written."""
