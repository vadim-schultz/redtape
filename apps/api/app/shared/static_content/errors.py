"""Errors of the static content store."""

from __future__ import annotations


class StaticContentInvalidError(Exception):
    """The object stored at a pointer's key does not hash to the pointer's ``content_sha256``."""
